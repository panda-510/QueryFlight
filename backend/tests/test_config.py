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
    with TestClient(create_app(settings)) as client:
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
    with TestClient(create_app(settings)) as client:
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
    with TestClient(create_app(settings)) as client:
        response = client.get("/docs")
        assert response.status_code == 200
        assert 'src="/docs-assets/swagger-ui-bundle.js"' in response.text
        assert "cdn.jsdelivr.net" not in response.text
        assert client.get("/openapi.json").status_code == 200
