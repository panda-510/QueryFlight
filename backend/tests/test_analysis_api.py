import multiprocessing
import time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.analysis import worker
from app.analysis.models import AnalysisResponse
from app.analysis.parser import AnalysisFailure
from app.analysis.router import router


@pytest.fixture
def client():
    # No database lifecycle, credentials or engine needed by the analysis route.
    app = FastAPI()
    app.include_router(router)
    with TestClient(app) as client:
        yield client


def test_real_worker_and_response_contract(client):
    response = client.post("/api/analysis/sql", json={"sql": "DELETE FROM fictional_orders"})
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    result = AnalysisResponse.model_validate(response.json())
    assert result.structure.query_type == "DELETE"
    assert result.findings[0].rule_id == "QF003"
    assert result.verification_status == "not_runtime_verified"
    assert not multiprocessing.active_children()


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"sql": 12},
        {"sql": ""},
        {"sql": "x" * 32001},
        {"sql": "SELECT 1", "execute": True},
        [],
        None,
    ],
)
def test_request_validation(client, payload):
    response = client.post(
        "/api/analysis/sql", json=payload, headers={"content-type": "application/json"}
    )
    assert response.status_code == 422
    assert response.json()["code"] == "invalid_request"


def test_body_and_content_type_limits(client):
    assert client.post("/api/analysis/sql", content="SELECT 1").status_code == 415
    assert (
        client.post(
            "/api/analysis/sql", content="x" * 65537, headers={"content-type": "application/json"}
        ).status_code
        == 413
    )
    assert (
        client.post(
            "/api/analysis/sql", content="{", headers={"content-type": "application/json"}
        ).status_code
        == 422
    )
    response = client.post("/api/analysis/sql", json={"sql": "SELECT '" + "é" * 16000 + "'"})
    assert response.status_code == 413


@pytest.mark.parametrize(
    ("sql", "code"),
    [
        ("SELECT (", "invalid_sql"),
        ("SELECT 1; SELECT 2", "statement_count"),
        ("DROP TABLE fictional_orders", "unsupported_sql"),
    ],
)
def test_safe_analysis_errors(client, sql, code):
    response = client.post("/api/analysis/sql", json={"sql": sql})
    assert response.status_code == 422
    assert response.json()["code"] == code
    assert sql not in response.text


def test_busy_response_and_recovery(client):
    assert worker.SLOTS.acquire(blocking=False)
    assert worker.SLOTS.acquire(blocking=False)
    try:
        response = client.post("/api/analysis/sql", json={"sql": "SELECT 1"})
        assert response.status_code == 503 and response.json()["code"] == "busy"
    finally:
        worker.SLOTS.release()
        worker.SLOTS.release()
    assert client.post("/api/analysis/sql", json={"sql": "SELECT 1"}).status_code == 200


def sleeping_worker(connection, sql):
    time.sleep(30)


def crashed_worker(connection, sql):
    connection.close()


def test_timeout_terminates_worker_and_releases_slot(monkeypatch):
    monkeypatch.setattr(worker, "_worker", sleeping_worker)
    monkeypatch.setattr(worker, "TIMEOUT_SECONDS", 0.1)
    with pytest.raises(AnalysisFailure, match="time limit"):
        worker.run_analysis("SELECT 1")
    assert not multiprocessing.active_children()
    assert worker.SLOTS.acquire(blocking=False)
    assert worker.SLOTS.acquire(blocking=False)
    worker.SLOTS.release()
    worker.SLOTS.release()


def test_worker_failure_is_safe(monkeypatch):
    monkeypatch.setattr(worker, "_worker", crashed_worker)
    with pytest.raises(AnalysisFailure, match="ended unexpectedly"):
        worker.run_analysis("SELECT 1")
    assert not multiprocessing.active_children()


def test_openapi_contract(client):
    schema = client.get("/openapi.json").json()["paths"]["/api/analysis/sql"]["post"]
    assert schema["requestBody"]["content"]["application/json"]["schema"]["properties"]["sql"]
    assert set(schema["responses"]) >= {"200", "413", "415", "422", "503", "504"}


@pytest.mark.parametrize(("code", "status"), [("timeout", 504), ("analysis_failed", 503)])
def test_worker_error_http_mapping(client, monkeypatch, code, status):
    def fail(sql):
        raise AnalysisFailure(code, "Safe failure")

    monkeypatch.setattr("app.analysis.router.run_analysis", fail)
    response = client.post("/api/analysis/sql", json={"sql": "SELECT 1"})
    assert response.status_code == status
    assert response.json()["message"] == "Safe failure"


def test_invalid_unicode_is_rejected(client):
    response = client.post(
        "/api/analysis/sql",
        content=b'{"sql":"SELECT \\ud800"}',
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 422
    assert response.json()["code"] == "invalid_request"
