from pathlib import Path

from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.config import Settings
from app.main import create_app


def test_settings_preserve_special_characters_in_password():
    settings = Settings(_env_file=None, postgres_password=SecretStr("test@:/%?#"))
    assert settings.database_url.password == "test@:/%?#"
    assert "test@:/%?#" not in repr(settings)
    assert "test@:/%?#" not in str(settings.database_url)


def test_liveness_does_not_need_database(tmp_path: Path):
    settings = Settings(
        _env_file=None,
        postgres_password=SecretStr("test-only"),
        postgres_port=1,
        metadata_path=tmp_path / "metadata.db",
        static_dir=tmp_path / "missing",
    )
    with TestClient(
        create_app(settings), base_url="http://localhost", headers={"X-QueryFlight": "1"}
    ) as client:
        assert client.get("/api/health/live").json() == {"status": "ok"}
        assert client.get("/api/no-such-route").status_code == 404


def test_frontend_routes_do_not_mask_api_errors(tmp_path: Path):
    (tmp_path / "index.html").write_text("<!doctype html><title>test frontend</title>")
    settings = Settings(
        _env_file=None,
        postgres_password=SecretStr("test-only"),
        metadata_path=tmp_path / "metadata.db",
        static_dir=tmp_path,
    )
    with TestClient(
        create_app(settings), base_url="http://localhost", headers={"X-QueryFlight": "1"}
    ) as client:
        assert "test frontend" in client.get("/traces").text
        assert client.get("/api/unknown").status_code == 404
        assert client.get("/assets/missing.js").status_code == 404


def test_api_docs_use_only_local_assets(tmp_path: Path):
    settings = Settings(
        _env_file=None,
        postgres_password=SecretStr("test-only"),
        metadata_path=tmp_path / "metadata.db",
        docs_dir=tmp_path,
    )
    with TestClient(
        create_app(settings), base_url="http://localhost", headers={"X-QueryFlight": "1"}
    ) as client:
        response = client.get("/docs")
        assert response.status_code == 200
        assert 'src="/docs-assets/swagger-ui-bundle.js"' in response.text
        assert "cdn.jsdelivr.net" not in response.text
        assert client.get("/openapi.json").status_code == 200


def test_missing_page_only_serves_html_for_unmatched_document_get(tmp_path):
    from fastapi import HTTPException

    page = "<!doctype html><title>test frontend</title>"
    (tmp_path / "index.html").write_text(page)
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app.js").write_text("export {}")
    app = create_app(
        Settings(
            _env_file=None,
            postgres_password=SecretStr("test-only"),
            metadata_path=tmp_path / "metadata.db",
            static_dir=tmp_path,
            docs_dir=tmp_path,
        )
    )

    @app.get("/matched")
    def matched():
        raise HTTPException(404, "owned by endpoint", headers={"X-Owner": "test"})

    with TestClient(app, base_url="http://localhost", headers={"X-QueryFlight": "1"}) as client:
        headers = {"Accept": "text/html,application/xhtml+xml,*/*;q=0.8"}
        for path in ["/missing", "/nested/lost/?page=1"]:
            result = client.get(path, headers=headers)
            assert result.status_code == 404 and result.text == page
            assert result.headers["cache-control"] == "no-store"
            assert result.headers["content-type"].startswith("text/html")
        for accept in ["*/*", "application/json", "text/html;q=0", "text/html;q=invalid"]:
            assert client.get("/missing", headers={"accept": accept}).json() == {
                "detail": "Not Found"
            }
        assert (
            client.get("/missing", headers={**headers, "sec-fetch-dest": "script"}).json()["detail"]
            == "Not Found"
        )
        for path in [
            "/api",
            "/api/missing",
            "/api/runtime-demo/missing",
            "/docs/missing",
            "/assets/missing",
            "/docs-assets/missing",
            "/static/missing",
            "/favicon.ico",
            "/nested/missing.js",
            "/openapi.json/missing",
            "/missing.css",
            "/missing.png",
        ]:
            result = client.get(path, headers=headers)
            assert result.status_code == 404 and "text/html" not in result.headers["content-type"]
        for method in ["HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]:
            result = client.request(method, "/missing", headers=headers)
            assert result.status_code == 404 and "text/html" not in result.headers["content-type"]
        assert client.post("/traces", headers=headers).status_code == 405
        assert client.post("/api/health/live", headers=headers).status_code == 405
        assert client.get("/assets/app.js").text == "export {}"
        assert client.get("/api/health/live").json() == {"status": "ok"}
        assert client.get("/openapi.json").json()["info"]["title"] == "QueryFlight"
        result = client.get("/matched", headers=headers)
        assert result.status_code == 404 and result.headers["x-owner"] == "test"
        assert result.json() == {"detail": "owned by endpoint"}
