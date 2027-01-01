import base64
import hashlib

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


@pytest.fixture
def local(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html><head></head></html>")
    (tmp_path / "assets" / "main.js").write_text("export {}")
    settings = Settings(
        _env_file=None,
        postgres_password="test-only",
        metadata_path=tmp_path / "test.db",
        docs_dir=tmp_path,
        static_dir=tmp_path,
    )
    with TestClient(create_app(settings), base_url="http://127.0.0.1:8189") as client:
        yield client


def test_every_registered_path_is_protected(local):
    paths = local.app.openapi()["paths"]
    assert "/api/plans/explain" in paths
    for path, operations in paths.items():
        for verb in operations:
            method = verb.upper()
            for headers in (
                {"host": "outside.invalid", "origin": "http://outside.invalid"},
                {"origin": "null"},
                {"origin": "http://127.0.0.1:8190"},
                {"sec-fetch-site": "cross-site"},
            ):
                response = local.request(method, path, headers={**headers, "X-QueryFlight": "1"})
                assert response.status_code == 403, (path, method)
                assert response.headers["cache-control"] == "no-store"
            if method in {"POST", "DELETE", "PATCH", "PUT"}:
                assert local.request(method, path).status_code == 403


@pytest.mark.parametrize(
    "path",
    [
        "/api/database/connection/verify",
        "/api/sandbox/00000000-0000-0000-0000-000000000000/dataset/00000000-0000-0000-0000-000000000000/cancel",
        "/api/experiments/00000000-0000-0000-0000-000000000000/cancel",
        "/api/simulations/00000000-0000-0000-0000-000000000000/cancel",
    ],
)
def test_bodyless_action(local, path):
    assert local.post(path).status_code == 403
    assert (
        local.post(path, headers={"X-QueryFlight": "1", "sec-fetch-site": "same-site"}).status_code
        == 403
    )


def test_plan_action_and_media_type(local):
    path = "/api/plans/explain"
    data = {"sql": "SELECT id FROM orders"}
    assert local.post(path, json=data).status_code == 403
    local.headers["X-QueryFlight"] = "1"
    assert local.post(path, json=data, headers={"Content-Type": "text/plain"}).status_code == 415
    assert (
        local.post(
            path,
            json=data,
            headers=[("Content-Type", "application/json"), ("Content-Type", "text/plain")],
        ).status_code
        == 415
    )
    for media in ("Application/JSON", "application/json ; charset=utf-8"):
        for url in (path, "/api/analysis/sql", "/api/setup/import"):
            response = local.post(
                url,
                json=data,
                headers={"Content-Type": media, "Origin": str(local.base_url).rstrip("/")},
            )
            assert response.status_code in (200, 409, 422, 503)
            assert response.headers["cache-control"] == "no-store"


def test_security_headers_and_cache(local):
    for url in [
        "/",
        "/docs",
        "/assets/main.js",
        "/api/database/status",
        "/api/traces",
        "/api/missing",
        "/openapi.json",
        "/api/runtime-demo/missing",
    ]:
        response = local.get(url)
        h = response.headers
        assert h["x-frame-options"] == "DENY"
        assert h["x-content-type-options"] == "nosniff"
        assert h["referrer-policy"] == "no-referrer"
        csp = h["content-security-policy"]
        assert "frame-ancestors 'none'" in csp and "unsafe-inline" not in csp
        if url == "/docs":
            script = response.content.split(b"<script>")[1].split(b"</script>")[0]
            assert base64.b64encode(hashlib.sha256(script).digest()).decode() in csp
        if url.startswith(("/api/", "/openapi")):
            assert h["cache-control"] == "no-store"
        if url.startswith("/assets/"):
            assert response.status_code == 200 and h.get("cache-control") != "no-store"


def test_editor_style_nonce_is_scoped_to_one_response(local):
    first = local.get("/")
    nonce = first.text.split('name="editor-style" content="')[1].split('"')[0]
    assert f"'nonce-{nonce}'" in first.headers["Content-Security-Policy"]
    assert nonce not in local.get("/analyzer").text


def test_unexpected_failure_outside_user_middleware(local):
    @local.app.get("/api/fault-control")
    def fault():
        raise RuntimeError("private-marker")

    with TestClient(
        local.app, base_url="http://localhost", raise_server_exceptions=False
    ) as client:
        result = client.get("/api/fault-control")
        assert result.status_code == 500
        assert result.headers["cache-control"] == "no-store"
        assert result.headers["x-frame-options"] == "DENY"
        assert "private-marker" not in result.text
