"""Day 14 management boundary and untrusted document regression cases."""

import json
import threading
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from http_fixture import Fixture, Server

from app import onboarding as setup
from app.benchmarks import Benchmarks
from app.config import ExternalDatabaseProfile
from app.database_integration import DatabaseProfileManager, ProfileError
from app.import_document import parse


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("QF_API_TARGETS", raising=False)
    monkeypatch.delenv("QF_COMPOSE_NETWORK", raising=False)
    app = FastAPI()
    app.include_router(setup.router)
    s = app.state
    s.sandbox_manager = SimpleNamespace(lifecycle=threading.BoundedSemaphore(1))
    s.benchmarks = Benchmarks(s.sandbox_manager)
    s.setup = setup.Setup(DatabaseProfileManager(ExternalDatabaseProfile()))
    with TestClient(
        app,
        base_url="http://localhost/api/setup/",
        headers={"X-QueryFlight": "1", "Origin": "http://localhost"},
    ) as c:
        yield c
    s.setup.close()


@pytest.mark.parametrize("version", ["2.0", "3.0.3", "3.1.0"])
def test_local_reference(version):
    v = "swagger" if version == "2.0" else "openapi"
    data = {
        v: version,
        "info": {"title": "Tiny"},
        "paths": {
            "/thing/{id}": {"post": {"parameters": [{"$ref": "#/param"}], "responses": {"201": {}}}}
        },
        "param": {"name": "view", "in": "query"},
    }
    item = parse(json.dumps(data).encode())["items"][0]
    assert (
        item["expected"] == "201"
        and item["params"] == {"id": "{{id}}"}
        and item["query"] == {"view": "{{view}}"}
    )


def test_yaml_and_body():
    item = parse(b"""openapi: 3.1.0
info: {title: Tiny}
paths:
  /post:
    post:
      requestBody:
        content:
          application/json:
            example: {value: private-example}
      responses: {201: {}}
""")["items"][0]
    assert item["body"] == '{"value": "{{value}}"}' and item["expected"] == "201"


@pytest.mark.parametrize(
    "raw",
    [
        '{"a":1,"a":2}',
        "x: 1\nx: 2",
        "x: !!python/object:object {}",
        "x: &a [*a]",
        "a: &b 1\nc: [*b,*b]",
        '{"$ref":"#/cycle","cycle":{}}',
        '{"cycle":{"$ref":"#/cycle"}}',
        '{"$ref":"https://example.invalid"}',
        '{"$ref":"file:///etc/passwd"}',
        '{"openapi":"4.0.0"}',
        '{"item":[1]}',
        "[",
        "<html>Swagger UI</html>",
        "[" * 40 + "0" + "]" * 40,
    ],
)
def test_reject_document(client, raw):
    r = client.post("import", json={"text": raw})
    assert r.status_code == 409
    if raw.startswith("<"):
        assert "direct" in r.text


def test_limits(client):
    assert client.post("import", json={"text": "z" * 262145}).status_code == 422
    assert client.post("import", json={"text": "z" * 330000}).status_code == 413
    with pytest.raises(ValueError):
        parse(
            json.dumps(
                {
                    "openapi": "3.0.1",
                    "info": {"title": "T"},
                    "paths": {f"/{i}": {"get": {"responses": {}}} for i in range(101)},
                }
            ).encode()
        )


@pytest.mark.parametrize("mode", ["raw", "urlencoded", "file"])
def test_postman(mode):
    r = {
        "method": "POST",
        "url": "{{host}}/items/:id?page=private-example",
        "header": [{"key": "Case", "value": "private-example"}],
        "body": {
            "mode": mode,
            "raw": "private-example",
            "urlencoded": [{"key": "x", "value": "private-example"}],
        },
    }
    d = {
        "info": {
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
            "name": "Demo",
        },
        "auth": {"type": "bearer", "bearer": [{"value": "private-example"}]},
        "item": [
            {
                "name": "Folder",
                "item": [
                    {"name": "Create", "request": r},
                    {"name": "Script", "event": [{}], "request": r},
                ],
            }
        ],
    }
    a, b = parse(json.dumps(d).encode())["items"]
    assert "private-example" not in str([a, b]) and "unsupported" in b
    if mode == "file":
        assert "unsupported" in a
    else:
        assert (
            a["kind"] == "bearer"
            and a["folder"] == "Folder / "
            and a["path"] == "/items/{id}"
            and "{{" in a["body"]
        )


@pytest.mark.parametrize(
    "origin",
    [
        "file:///etc/passwd",
        "http://u:p@localhost",
        "http://localhost:8000",
        "http://db:5432",
        "http://sandbox-db:9090",
        "http://169.254.169.254",
        "http://127.0.0.2",
        "http://localhost/path",
        "http://localhost:2375",
    ],
)
def test_protected(client, origin):
    assert client.post("targets/inspect", json={"origin": origin}).status_code == 409


def test_authorization(client, monkeypatch):
    address = "10.2.3.4"

    async def resolve(host, port):
        return {address}

    monkeypatch.setattr(setup.policy, "resolve", resolve)
    o = "http://dev:9000"
    b = dict(origin=o, ip=address, confirm=True)
    for headers in [
        {"Origin": "http://foreign"},
        {"X-QueryFlight": ""},
        {"Sec-Fetch-Site": "cross-site"},
    ]:
        assert client.post("targets/register", headers=headers, json=b).status_code == 403
    assert client.post("targets/register", json={**b, "confirm": False}).status_code == 409
    assert client.post("targets/register", json=b).is_success
    address = "10.2.3.5"
    assert client.post("import", json={"url": o + "/doc"}).status_code == 409
    assert client.post("targets/revoke", json=b).json() == {"targets": {}}
    monkeypatch.setenv("QF_COMPOSE_NETWORK", "1")
    assert client.post("targets/inspect", json=b).status_code == 409


def test_real_url(client, monkeypatch):
    with Server(("127.0.0.1", 0), Fixture) as srv:
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            o = f"http://127.0.0.1:{srv.server_port}"
            b = dict(origin=o, ip="127.0.0.1", confirm=True)
            spec = (
                b'{"openapi":"3.0.0","info":{"title":"Demo"},'
                b'"paths":{"/ok":{"get":{"responses":{"200":{}}}}}}'
            )
            monkeypatch.setattr(Fixture, "do_GET", lambda self: self.reply(200, spec))

            def fetch():
                return client.post("import", json={"url": o + "/doc"})

            assert fetch().status_code == 409
            assert client.post("targets/register", json=b).is_success
            assert fetch().json()["title"] == "Demo"
            monkeypatch.setattr(
                Fixture, "do_GET", lambda self: self.reply(302, headers={"Location": "/ok"})
            )
            assert fetch().status_code == 409
            assert client.post("targets/revoke", json=b).is_success
            assert fetch().status_code == 409
        finally:
            srv.shutdown()
            t.join(3)


def test_profile(client, monkeypatch):
    state = client.app.state
    b = dict(
        name="Demo",
        host="10.1.2.3",
        ip="10.1.2.3",
        port=5432,
        username="reader",
        password="private-example",
        database="example",
        schemas="app",
        generation=0,
        confirm=True,
    )

    def save(**kw):
        r = client.post("connections", json={**b, **kw})
        assert "private-example" not in r.text
        return r

    for params in [
        dict(host="/tmp/socket"),
        dict(port=0),
        dict(host="sandbox-db"),
        dict(ip="127.0.0.1"),
        dict(sslmode="disable"),
        dict(options="unsafe"),
        dict(connect_timeout=100),
        dict(confirm=False),
    ]:
        assert save(**params).is_error
    lock = state.sandbox_manager.lifecycle
    with lock:
        assert save().status_code == 409

    def timeout(self):
        raise ProfileError("connection_timeout", "Timed out.", 504)

    monkeypatch.setattr(DatabaseProfileManager, "verify", timeout)
    assert save().status_code == 409 and not state.setup.profiles
    monkeypatch.setattr(DatabaseProfileManager, "verify", lambda self: None)
    a = save().json()
    assert a["generation"] == 1 and state.setup.manager.profile._pin == b["ip"]
    assert save(replace=a["active"]).status_code == 409
    c = save(replace=a["active"], generation=1).json()
    assert c["active"] != a["active"] and len(c["items"]) == 1
    assert (
        client.post(
            "connections/select", json=dict(key="operator", generation=2, confirm=True)
        ).json()["active"]
        == "operator"
    )
    assert (
        client.post(
            "connections/remove", json=dict(key=c["active"], generation=3, confirm=True)
        ).json()["items"]
        == []
    )
    assert "private-example" not in client.get("connections").text


@pytest.mark.parametrize(
    "answers",
    [
        set(),
        {"not-an-ip"},
        {"::1"},
        {"10.42.0.2", "169.254.169.254"},
        {"10.42.0.2", "127.0.0.1"},
        {"10.42.0.2", "10.42.0.7"},
        {"10.42.0.2", "224.0.0.1"},
    ],
)
def test_reject_unsafe_dns_set(client, monkeypatch, answers):
    monkeypatch.setenv("QF_COMPOSE_NETWORK", "1")

    async def resolve(host, port):
        return answers if host == "api.test" else {"10.42.0.7"}

    monkeypatch.setattr(setup.policy, "resolve", resolve)
    body = dict(origin="https://api.test", ip="10.42.0.2", confirm=True)
    for action in ("inspect", "register"):
        assert client.post("targets/" + action, json=body).status_code == 409
    assert client.get("targets").json() == {"targets": {}}


def test_inspection_pin_change(client, monkeypatch):
    answers = {"10.42.0.2"}

    async def resolve(host, port):
        return answers

    monkeypatch.setattr(setup.policy, "resolve", resolve)
    body = dict(origin="https://api.test")
    inspected = client.post("targets/inspect", json=body).json()
    assert inspected["ip"] == "10.42.0.2"
    answers = {"10.42.0.3"}
    body.update(ip=inspected["ip"], confirm=True)
    assert client.post("targets/register", json=body).status_code == 409
    assert client.get("targets").json() == {"targets": {}}


def test_multi_address_browser_authorization(client, monkeypatch):
    answers = {"10.42.0.10", "10.42.0.2"}

    async def resolve(host, port):
        return answers

    monkeypatch.setattr(setup.policy, "resolve", resolve)
    origin = "https://api.test"
    body = dict(origin=origin, ip="10.42.0.2", confirm=True)
    assert client.post("resolve", json={"host": "db.test", "port": 5432}).status_code == 409
    assert client.post("targets/register", json=body).status_code == 409
    assert client.post("targets/inspect", json=body).json() == dict(
        origin=origin, ip=body["ip"], configured=False
    )
    wrong = body | {"ip": "10.42.0.10"}
    assert client.post("targets/register", json=wrong).status_code == 409
    answers = {"10.42.0.2"}
    assert client.post("targets/register", json=body).status_code == 409
    answers = {"10.42.0.2", "10.42.0.11"}
    assert client.post("targets/register", json=body).status_code == 409
    assert client.post("targets/inspect", json=body).is_success
    assert client.post("targets/register", json=body).json() == {"targets": {origin: body["ip"]}}
    answers = {"10.42.0.2", "10.42.0.12"}
    r = client.post("import", json={"url": origin + "/openapi.json"})
    assert r.status_code == 409 and "Revoke" in r.text
    assert client.post("targets/revoke", json=body).json() == {"targets": {}}


@pytest.mark.parametrize("failure", [TimeoutError, OSError])
def test_dns_failure_is_private(client, monkeypatch, failure):
    async def resolve(host, port):
        raise failure("private detail")

    monkeypatch.setattr(setup.policy, "resolve", resolve)
    r = client.post("targets/inspect", json={"origin": "https://api.test"})
    assert r.status_code == 409 and "private detail" not in r.text


def test_inspection_preserves_operator_pin(client, monkeypatch):
    async def resolve(host, port):
        return {"10.42.0.2", "10.42.0.10"}

    monkeypatch.setattr(setup.policy, "resolve", resolve)
    origin = "https://api.test"
    monkeypatch.setenv("QF_API_TARGETS", origin + "=10.42.0.10")
    body = dict(origin=origin, ip="10.42.0.10", confirm=True)
    assert client.post("targets/inspect", json=body).json() == dict(
        origin=origin, ip=body["ip"], configured=True
    )
    assert client.post("targets/register", json=body).status_code == 409
    monkeypatch.setenv("QF_API_TARGETS", origin + "=10.42.0.3")
    assert client.post("targets/inspect", json=body).status_code == 409


def test_grant_restart_revalidation_and_revoke(client, monkeypatch, tmp_path):
    from sqlalchemy import create_engine

    from app import grants
    from app.http_target import Endpoint, Invalid

    engine = create_engine("sqlite:///" + str(tmp_path / "workspace.db"))
    state = client.app.state

    def restart():
        state.benchmarks = Benchmarks(state.sandbox_manager)
        grants.restore(state.benchmarks, engine)

    answers = {"10.42.0.2", "10.42.0.10"}

    async def resolve(host, port):
        return answers

    monkeypatch.setattr(setup.policy, "resolve", resolve)
    origin = "https://api.test"
    body = dict(origin=origin, ip="10.42.0.2", confirm=True, save=True)
    endpoint = Endpoint(id="test", name="Test", url=origin + "/ok")

    def validate():
        return client.portal.call(state.benchmarks.validate, endpoint)

    def register():
        assert client.post("targets/inspect", json={"origin": origin}).is_success
        assert client.post("targets/register", json=body).is_success

    restart()
    assert client.post("targets/register", json=body).status_code == 409
    register()
    restart()
    assert validate().ip == body["ip"]
    from app.benchmarks import Confirm, Workload

    plan = client.portal.call(
        state.benchmarks.preview, Workload(endpoint=endpoint, requests=999, warmup=1)
    )
    assert plan["confirmation_required"]
    with pytest.raises(Invalid, match="Confirm"):
        client.portal.call(state.benchmarks.start, plan["id"], Confirm(confirm=False))
    answers = {"10.42.0.2", "10.42.0.11"}
    with pytest.raises(Invalid, match="DNS answers changed"):
        validate()
    answers = {"10.42.0.2", "10.42.0.10"}
    restart()
    with pytest.raises(Invalid, match="expired"):
        validate()
    assert client.post("targets/revoke", json=body).is_success
    restart()
    with pytest.raises(Invalid, match="not registered"):
        validate()
    register()
    monkeypatch.setenv("QF_DEMO_PORT", "5499")
    restart()
    with pytest.raises(Invalid, match="expired"):
        validate()
    assert client.post("targets/revoke", json=body).is_success
    register()
    answers = {"10.42.0.2", "169.254.169.254"}
    with pytest.raises(Invalid):
        validate()
    assert origin in client.get("targets").json()["stale"]
    with engine.begin() as conn:
        conn.exec_driver_sql("UPDATE origin_grants_v1 SET pin='invalid'")
    restart()
    assert client.get("targets").json() == {"targets": {}, "damaged": True}
    assert client.post("targets/recover", json={"origin": ""}).status_code == 409
    assert client.post("targets/recover", json={"origin": "", "confirm": True}).is_success
    restart()
    assert client.get("targets").json() == {"targets": {}}
    engine.dispose()


def test_public_ca_lifetime(client, monkeypatch):
    service = client.app.state.setup
    body = dict(
        name="Demo",
        host="10.1.2.3",
        ip="10.1.2.3",
        port=5432,
        username="reader",
        password="unused",
        database="example",
        schemas="app",
        confirm=True,
        ca="-----BEGIN CERTIFICATE-----\nYQ==\n-----END CERTIFICATE-----",
    )
    seen = []

    def verify(self):
        cert = self.profile.sslrootcert
        seen.append(cert)
        assert cert.read_text() == body["ca"]
        if len(seen) == 1:
            raise ProfileError("connection_timeout", "Timed out.", 504)

    monkeypatch.setattr(DatabaseProfileManager, "verify", verify)

    def save(**kwargs):
        return client.post("connections", json={**body, **kwargs})

    assert save(generation=0).status_code == 409
    assert not seen[0].parent.exists()
    first = save(generation=0).json()["active"]
    assert seen[-1].stat().st_mode & 0o077 == 0
    second = save(generation=1, replace=first).json()["active"]
    assert not seen[1].exists() and seen[2].exists()
    with monkeypatch.context() as patch:

        def refuse(*args, **kwargs):
            raise PermissionError("sensitive path")

        patch.setattr(setup.Path, "unlink", refuse)
        response = client.post(
            "connections/remove", json=dict(key=second, generation=2, confirm=True)
        )
        assert response.status_code == 409 and "sensitive path" not in response.text
        assert second in service.profiles
    response = client.post(
        "connections/remove",
        json=dict(key=second, generation=service.status()["generation"], confirm=True),
    )
    assert response.is_success and not seen[2].parent.exists()
    assert save(generation=service.status()["generation"]).is_success
    service.close()
    assert not seen[-1].parent.exists()
