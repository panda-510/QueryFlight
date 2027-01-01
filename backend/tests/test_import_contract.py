"""Document preview and benchmark configuration must agree on supported inputs."""

import json

import pytest

from app.http_target import Endpoint, Invalid, operator_targets
from app.import_document import parse


def postman(headers, raw="{}"):
    request = {
        "method": "POST",
        "url": "http://fixture/ok",
        "header": headers,
        "body": {"mode": "raw", "raw": raw},
    }
    doc = {
        "info": {
            "name": "fixture",
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
        },
        "item": [{"name": "send", "request": request}],
    }
    return parse(json.dumps(doc).encode())["items"][0]


def operation(**fields):
    doc = {
        "openapi": "3.1.0",
        "info": {"title": "fixture"},
        "paths": {"/ok": {"post": {"responses": {"200": {}}, **fields}}},
        "components": {"parameters": {"Q": {"name": "q", "in": "query"}}},
    }
    return parse(json.dumps(doc).encode())["items"][0]


def test_active_header_wins():
    item = postman(
        [
            {"key": "Content-Type", "value": "multipart/form-data", "disabled": True},
            {"key": "Content-Type", "value": "Application/JSON; charset=utf-8"},
            {"key": "Authorization", "value": "synthetic", "disabled": True},
        ]
    )
    assert item["content_type"] == "application/json"
    assert item["headers"] == {}


def test_explicit_media_precedence():
    header = [{"key": "Content-Type", "value": "application/json"}]
    assert "unsupported" in postman(header, "invalid")
    assert "unsupported" in postman(header + [{"key": "content-type", "value": "text/plain"}])
    plain = postman([{"key": "content-type", "value": "text/plain"}])
    assert plain["body"] == "{{body}}"
    assert "unsupported" in postman(
        [{"key": "content-type", "value": "multipart/form-data"}], "text"
    )


@pytest.mark.parametrize("key", ["Cookie", "Authorization", "X-Forwarded-Host"])
def test_reserved_import_headers(key):
    assert "unsupported" in postman([{"key": key, "value": "synthetic"}])
    assert "unsupported" in operation(parameters=[{"name": key, "in": "header"}])


def test_openapi_ref_annotations_only():
    param = {"$ref": "#/components/parameters/Q", "description": "fixture"}
    assert operation(parameters=[param])["query"] == {"q": "{{q}}"}
    with pytest.raises(ValueError):
        operation(parameters=[{**param, "name": "override"}])


def test_media_and_unsupported_modes():
    assert (
        operation(requestBody={"content": {"Application/JSON": {}}})["content_type"]
        == "application/json"
    )
    assert "unsupported" in operation(requestBody={"content": {"multipart/form-data": {}}})
    assert (
        Endpoint(
            id="sample", name="sample", url="http://fixture", content_type="Text/Plain"
        ).content_type
        == "text/plain"
    )


def test_operator_config(monkeypatch):
    monkeypatch.setenv("QF_API_TARGETS", " http://example.invalid = 127.0.0.1 ")
    assert operator_targets() == {"http://example.invalid": "127.0.0.1"}
    monkeypatch.setenv("QF_API_TARGETS", "http://fixture=127.0.0.1, http://fixture=127.0.0.2")
    with pytest.raises(Invalid):
        operator_targets()
