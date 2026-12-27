import json
import sys
import threading
import time
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from http_fixture import Fixture, Server, stats

import cli
from app import benchmarks as b
from app import http_target as policy

API = "/api/benchmarks"


@pytest.fixture(scope="module")
def origin():
    with Server(("127.0.0.1", 0), Fixture) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        yield f"http://127.0.0.1:{server.server_port}"
        server.shutdown()
        thread.join(3)


@pytest.fixture
def client(origin, monkeypatch):
    monkeypatch.setenv("QF_API_TARGETS", origin + "=127.0.0.1")
    app = FastAPI()
    app.state.benchmarks = b.Benchmarks(SimpleNamespace(lifecycle=threading.BoundedSemaphore(1)))
    app.include_router(b.router)
    with TestClient(app, base_url="http://127.0.0.1", headers={"X-QueryFlight": "1"}) as c:
        yield c


def config(origin, route="/ok", **fields):
    return dict(
        endpoint=dict(id="fixture", name="Synthetic", url=origin + route) | fields,
        requests=3,
        concurrency=2,
    )


def launch(c, data, confirm=False):
    p = c.post(API + "/preview", json=data)
    assert p.status_code == 200, p.text
    path = API + "/" + p.json()["id"]
    start = c.post(path + "/start", json={"confirm": confirm})
    assert start.status_code == 202, start.text
    return path


def wait(c, path, condition=lambda r: r["state"] in ("failed", "completed", "cancelled")):
    end = time.monotonic() + 6
    while time.monotonic() < end:
        result = c.get(path).json()
        if condition(result):
            return result
        time.sleep(0.005)
    pytest.fail("Benchmark did not reach expected state")


def test_percentiles():
    assert b.latency([]) is None
    assert set(b.latency([3]).values()) == {3}
    assert b.latency(list(range(100, 0, -1))) == dict(
        min=1, max=100, mean=50.5, p50=50, p90=90, p95=95, p99=99
    )


@pytest.mark.parametrize(
    "url",
    [
        "file:///tmp/test",
        "https://unknown.invalid",
        "http://u:p@localhost/",
        "http://169.254.169.254",
        "http://localhost:99999",
        "http://localhost:0",
        "http://localhost/#frag",
    ],
)
def test_unauthorized(client, url):
    assert client.post(API + "/preview", json=config(url)).status_code >= 400


@pytest.mark.parametrize(
    "ip",
    [
        "0.0.0.0",
        "169.254.169.254",
        "100.100.100.200",
        "168.63.129.16",
        "224.0.0.1",
        "255.255.255.255",
    ],
)
def test_metadata(ip):
    assert not policy.permitted(ip)


def test_dns_and_origin(client, origin, monkeypatch):
    path = API + "/preview"
    data = config(origin)
    for headers in [
        {"origin": "https://untrusted.example"},
        {"host": "attacker.invalid"},
        {"x-queryflight": "0"},
        {"sec-fetch-site": "cross-site"},
    ]:
        assert client.post(path, json=data, headers=headers).status_code == 403

    async def changed(*args):
        return {"127.0.0.2"}

    key = client.post(path, json=data).json()["id"]
    monkeypatch.setattr(policy, "resolve", changed)
    assert client.post(API + "/" + key + "/start", json={}).status_code == 409


@pytest.mark.parametrize(
    "fields",
    [
        dict(headers={"Host": "private"}),
        dict(headers={"X-Note": "private\r\nBad: 1"}),
        dict(headers={"Content-Length": "3"}),
        dict(method="CONNECT"),
        dict(body="private"),
        dict(body="private", method="POST"),
        dict(method="PUT", body="a" * 16385),
        dict(timeout=60),
        dict(path={"unknown": "private"}),
        dict(expected=[999]),
    ],
)
def test_validation(client, origin, fields):
    response = client.post(API + "/preview", json=config(origin, **fields))
    assert response.status_code >= 400 and "private" not in response.text


def test_resource_bounds(client, origin):
    for update in [
        dict(concurrency=51),
        dict(requests=0),
        dict(requests=1000001),
        dict(requests=1000000, warmup=1),
        dict(seconds=14401),
        dict(warmup=101),
        dict(rate=0),
        dict(secret="private"),
    ]:
        r = client.post(API + "/preview", json=config(origin) | update)
        assert r.status_code == 422 and "private" not in r.text


def test_real_counts(client, origin):
    before = stats["started"]
    path = launch(client, config(origin, query={"ms": "30"}) | dict(warmup=2, requests=10))
    r = wait(client, path)
    m = r["measured"]
    assert m["completed"] == m["successful"] == 10 and m["statuses"] == {"200": 10}
    assert stats["started"] - before == 12 and r["warmup"]["completed"] == 2
    assert m["peak"] == 2 and m["in_flight"] == m["failed"] == m["error_rate"] == 0
    assert m["small_sample"] and m["rps"] == 10 / m["elapsed"]
    assert sum(w["count"] for w in m["series"]) == 10
    assert client.post(path + "/cancel", json={}).json()["state"] == "completed"
    assert client.get(path + "/export").json() == r


@pytest.mark.parametrize(
    "method,auth,body,content",
    [
        ("POST", dict(kind="bearer", value="synthetic"), '{"item":7}', "application/json"),
        ("PUT", dict(kind="basic", username="u", value="p"), "sample", "text/plain"),
        (
            "PATCH",
            dict(kind="header", key="X-Fixture-Key", value="synthetic"),
            "item=7",
            "application/x-www-form-urlencoded",
        ),
        ("DELETE", dict(kind="query", key="key", value="synthetic"), "sample", "text/plain"),
    ],
)
def test_credentials(client, origin, method, auth, body, content, caplog):
    data = config(
        origin,
        "/items/{id}",
        method=method,
        auth=auth,
        path={"id": "7"},
        query={"page": "2", "private": "never-log-this"},
        headers={"X-Case": "ok"},
        body=body,
        content_type=content,
        expected=[201],
    )
    p = client.post(API + "/preview", json=data)
    key = p.json()["id"]
    assert client.post(f"{API}/{key}/start", json={}).status_code == 409
    path = launch(client, data, True)
    assert wait(client, path)["measured"]["successful"] == 3
    output = p.text + client.get(path + "/export").text + caplog.text
    for item in ("never-log-this", "synthetic", "X-Fixture-Key", "Authorization", json.dumps(body)):
        assert item not in output


@pytest.mark.parametrize(
    "route,error,status",
    [
        ("/bad", "http", 400),
        ("/error", "http", 503),
        ("/large", "oversize", 200),
        ("/encoded", "encoding", 200),
        ("/headers", "headers", 200),
        ("/redirect", "http", 302),
    ],
)
def test_errors(client, origin, route, error, status):
    before = stats["started"]
    m = wait(client, launch(client, config(origin, route)))["measured"]
    assert m["errors"] == {error: 3} and m["statuses"] == {str(status): 3}
    assert m["error_rate"] == 1 and m["latency_ms"] and stats["started"] == before + 3


@pytest.mark.parametrize("method", ["HEAD", "OPTIONS"])
def test_safe_methods(client, origin, method):
    assert (
        wait(client, launch(client, config(origin, method=method)))["measured"]["successful"] == 3
    )


def test_timeouts(client, origin):
    cfg = config(origin, query={"ms": "300"}, timeout=0.05)
    m = wait(client, launch(client, cfg))["measured"]
    assert m["timeouts"] == m["failed"] == 3 and m["latency_ms"]
    r = wait(client, launch(client, config(origin, query={"ms": "400"}) | dict(seconds=0.1)))
    assert r["state"] == "failed" and r["reason"] == "deadline" and r["measured"]["cancelled"] == 2


@pytest.mark.parametrize("options", [dict(warmup=3), dict(rate=1), {}])
def test_cancel(client, origin, options):
    data = config(origin, query={"ms": "400"}) | options
    path = launch(client, data)
    phase = "warmup" if options.get("warmup") else "measured"
    wait(client, path, lambda r: r[phase]["in_flight"] > 0)
    preview = client.post(API + "/preview", json=data).json()
    assert client.post(API + "/" + preview["id"] + "/start", json={}).status_code == 409
    at = client.post(path + "/cancel", json={}).json()[phase]
    r = wait(client, path)
    assert r["state"] == "cancelled"
    m = r[phase]
    assert m["started"] == at["started"] == m["completed"] + m["cancelled"]
    assert m["never_started"] + m["started"] == m["scheduled"] and not m["in_flight"]
    assert wait(client, launch(client, config(origin)))["state"] == "completed"


def test_failed_worker(client, origin, monkeypatch):
    async def broken(*args):
        raise RuntimeError("internal-sentinel")

    with monkeypatch.context() as m:
        m.setattr(b.Job, "send", broken)
        result = wait(client, launch(client, config(origin)))
        assert result["state"] == "failed" and "internal-sentinel" not in json.dumps(result)
    assert wait(client, launch(client, config(origin)))["state"] == "completed"


def test_network_error(client, origin):
    result = wait(client, launch(client, config(origin, "/disconnect")))
    assert result["measured"]["network_errors"] == 3
    assert result["measured"]["statuses"] == {}


def test_operator_hostname_pinned_for_entire_trial(client, origin, monkeypatch):
    named = origin.replace("127.0.0.1", "fixture.test")
    monkeypatch.setenv("QF_API_TARGETS", named + "=127.0.0.1")
    lookups = []
    hosts = []
    original = Fixture.do_GET

    async def resolve(host, port):
        lookups.append(host)
        return {"127.0.0.1"} if len(lookups) <= 2 else {"127.0.0.2"}

    def capture(self):
        hosts.append(self.headers["Host"])
        original(self)

    monkeypatch.setattr(policy, "resolve", resolve)
    monkeypatch.setattr(Fixture, "do_GET", capture)
    result = wait(client, launch(client, config(named) | {"warmup": 2}))
    assert result["measured"]["successful"] == 3
    assert result["warmup"]["successful"] == 2
    assert lookups == ["fixture.test"] * 2
    assert hosts == [named.removeprefix("http://")] * 5


@pytest.mark.parametrize("extra", ["127.0.0.1", "169.254.169.254"])
def test_operator_pin_does_not_bypass_dns_policy(client, monkeypatch, extra):
    named = "https://fixture.test"
    monkeypatch.setenv("QF_API_TARGETS", named + "=10.42.0.2")

    async def resolve(host, port):
        return {"10.42.0.2", extra}

    monkeypatch.setattr(policy, "resolve", resolve)
    r = client.post(API + "/preview", json=config(named))
    assert r.status_code == 409
    assert "10.42" not in r.text


def test_operator_multi_address_pin_and_set_change(client, monkeypatch):
    named = "https://fixture.test"
    monkeypatch.setenv("QF_API_TARGETS", named + "=10.42.0.10")
    answers = {"10.42.0.2", "10.42.0.10"}

    async def resolve(host, port):
        return answers

    monkeypatch.setattr(policy, "resolve", resolve)
    data = config(named)
    endpoint = policy.Endpoint(**data["endpoint"])
    target = client.portal.call(client.app.state.benchmarks.validate, endpoint)
    assert target.url.host == target.ip == "10.42.0.10"
    assert target.host == target.headers["host"] == "fixture.test"
    key = client.post(API + "/preview", json=data).json()["id"]
    answers = {"10.42.0.3", "10.42.0.10"}
    assert client.post(API + "/" + key + "/start", json={}).status_code == 409
    answers = {"10.42.0.2", "10.42.0.3"}
    assert client.post(API + "/preview", json=data).status_code == 409


def test_rate_limit_is_never_goodput(client, origin):
    before = stats["started"]
    cfg = config(origin, "/limited", expected=[200, 429])
    result = wait(client, launch(client, cfg))
    m = result["measured"]
    assert m["rate_limited"] == m["failed"] == m["retry_after_responses"] == 3
    assert m["failed_rps"] == m["rps"] > 0
    assert m["goodput"] == 0 and not m["successful_latency_ms"]
    assert m["failed_latency_ms"] == m["latency_ms"]
    assert stats["started"] == before + 3
    assert "Retry-After" not in json.dumps(result)


def test_streaming_latency_and_bounded_history():
    d = b.Distribution(True)
    values = [0.000001, 0.05, 1, 5, 10, 100, 999.9, 30000] * 2000
    for ms in values:
        d.record(ms)
    assert d.exact is None and len(d.bins) <= 8
    result = d.snapshot()
    for key, value in b.latency(values).items():
        if key.startswith("p"):
            assert value <= result[key] <= value * 1.020001
        else:
            assert result[key] == pytest.approx(value)
    c = b.Counts(1000000)
    c.begin = 1
    c.window(1)
    c.window(14401)
    assert len(c.windows) == 120 and min(c.windows) == 14281


@pytest.mark.parametrize("count", [999, 1000])
@pytest.mark.parametrize("confirmed", [False, True])
def test_cli_confirmation_boundary(client, origin, monkeypatch, capsys, count, confirmed):
    args = [
        "queryflight",
        "benchmark",
        "--url",
        origin + "/ok",
        "--requests",
        str(count),
        "--detach",
    ]
    if confirmed:
        args.append("--confirm")
    monkeypatch.setattr(sys, "argv", args)
    before = stats["started"]
    if count == 1000 and not confirmed:
        with pytest.raises(ValueError):
            cli.run(cli.parse(), client)
        assert "--confirm" in capsys.readouterr().err
        assert stats["started"] == before
        return

    result = cli.run(cli.parse(), client)
    assert result["plan"]["confirmation_required"] is (count == 1000)
    path = API + "/" + result["id"]
    client.post(path + "/cancel", json={})
    assert wait(client, path)["measured"]["in_flight"] == 0


def test_large_confirmation_cancel_and_cleanup(client, origin):
    data = config(origin, query={"ms": "50"}) | dict(requests=1000000, seconds=14400, rate=20)
    preview = client.post(API + "/preview", json=data).json()
    assert preview["confirmation_required"]
    path = API + "/" + preview["id"]
    assert client.post(path + "/start", json={}).status_code == 409
    assert client.post(path + "/start", json={"confirm": True}).status_code == 202
    assert client.post(path + "/start", json={"confirm": True}).status_code == 409
    wait(client, path, lambda r: r["measured"]["started"] >= 2)
    client.post(path + "/cancel", json={})
    m = wait(client, path)["measured"]
    assert m["started"] == m["completed"] + m["cancelled"] < 1000000
    assert m["in_flight"] == 0 and m["approximate_percentiles"]
    assert wait(client, launch(client, config(origin)))["state"] == "completed"


def test_worker_transport_isolation(client, origin, monkeypatch):
    transports = []
    original = b.httpx.AsyncHTTPTransport

    class CheckedTransport(original):
        def __init__(self, **options):
            assert options["limits"].max_connections == 1
            assert options["verify"].check_hostname
            assert options["retries"] == 0 and not options["trust_env"]
            super().__init__(**options)
            transports.append(self)
            self.closed = False
            self.calls = 0

        async def handle_async_request(self, request):
            self.calls += 1
            return await super().handle_async_request(request)

        async def __aexit__(self, *args):
            await super().__aexit__(*args)
            self.closed = True

    monkeypatch.setattr(b.httpx, "AsyncHTTPTransport", CheckedTransport)
    workload = config(origin, query={"ms": "5"}) | dict(concurrency=4, requests=40, warmup=4)
    result = wait(client, launch(client, workload))
    assert result["measured"]["successful"] == 40
    assert len(transports) == 4 and sum(t.calls for t in transports) == 44
    assert all(t.closed and t.calls >= 2 for t in transports)


@pytest.mark.parametrize(
    "override",
    [
        {"headers": {"X-Counter": "{{qf:sequence}}"}},
        {"query": {"counter": "{{qf:sequence}}"}},
        {"body": '"{{qf:unknown}}"'},
        {"body": '{"invalid":{{qf:sequence}}}'},
        {"body": '"{{qf:sequence}}"', "method": "GET"},
    ],
)
def test_sequence_is_body_only(client, origin, override):
    before = stats["started"]
    body = config(origin, **({"method": "POST"} | override))
    assert client.post(API + "/preview", json=body).status_code >= 400
    assert stats["started"] == before
