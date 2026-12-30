"""One explicitly registered HTTP origin and one pinned IPv4 address per trial."""

import asyncio
import base64
import ipaddress
import json
import os
import re
import socket
from dataclasses import dataclass
from typing import Annotated, Literal
from urllib.parse import quote, urlsplit

import httpx
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

METHODS = ("GET", "HEAD", "OPTIONS", "POST", "PUT", "PATCH", "DELETE")
SEQUENCE = "{{qf:sequence}}"
JSON_SEQUENCE_HELP = (
    "Use valid JSON before substitution. Put {{qf:sequence}} inside a quoted string, "
    'for example {"item":"fixture-{{qf:sequence}}"}.'
)
WRITES = frozenset(METHODS[3:])
LIMITS = dict(
    requests=1_000_000,
    concurrency=50,
    warmup=100,
    seconds=14400,
    rate=500,
    body_bytes=16384,
    response_bytes=1048576,
    header_bytes=8192,
    active=1,
)
Key = Annotated[str, Field(pattern=r"^[A-Za-z0-9_.-]{1,64}$")]
Value = Annotated[str, Field(max_length=2048)]
Values = Annotated[dict[Key, Value], Field(max_length=32)]
BLOCKED = {
    "host",
    "cookie",
    "transfer-encoding",
    "connection",
    "content-length",
    "upgrade",
    "expect",
    "accept-encoding",
    "content-type",
    "te",
    "trailer",
    "forwarded",
    "via",
    "keep-alive",
    "origin",
    "referer",
    "authorization",
    "x-http-method-override",
    "x-method-override",
    "x-http-method",
    "x-original-url",
    "x-rewrite-url",
    "x-queryflight",
}


def allowed_header(name: str) -> bool:
    key = name.lower()
    return key not in BLOCKED and not key.startswith(
        ("proxy-", "sec-", "x-forwarded", "x-original", "x-rewrite")
    )


class Invalid(Exception):
    pass


def check(ok, message):
    if not ok:
        raise Invalid(message)


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Auth(Input):
    kind: Literal["none", "bearer", "basic", "header", "query"] = "none"
    key: Key | None = None
    username: Value = ""
    value: Value = Field(default="", repr=False)


class Endpoint(Input):
    version: Literal["qf-endpoint-1"] = "qf-endpoint-1"
    id: Key
    name: str = Field(min_length=1, max_length=80)
    method: Literal["GET", "HEAD", "OPTIONS", "POST", "PUT", "PATCH", "DELETE"] = "GET"
    url: str = Field(max_length=2048, repr=False)
    path: Values = Field(default_factory=dict, repr=False)
    query: Values = Field(default_factory=dict, repr=False)
    headers: Values = Field(default_factory=dict, repr=False)
    auth: Auth = Field(default_factory=Auth, repr=False)
    body: str = Field(default="", repr=False, max_length=16384)
    content_type: Literal["application/json", "text/plain", "application/x-www-form-urlencoded"] = (
        "application/json"
    )
    timeout: float = Field(default=5, ge=0.05, le=30)
    expected: list[int] = Field(default_factory=lambda: [200], min_length=1, max_length=32)

    @field_validator("content_type", mode="before")
    @classmethod
    def normalize_media(cls, value):
        return value.lower() if isinstance(value, str) else value

    @model_validator(mode="after")
    def statuses(self):
        if len(set(self.expected)) != len(self.expected) or not all(
            200 <= n <= 599 for n in self.expected
        ):
            raise ValueError("Invalid status list")
        return self


class Workload(Input):
    endpoint: Endpoint
    requests: int = Field(default=100, ge=1, le=LIMITS["requests"])
    concurrency: int = Field(default=5, ge=1, le=50)
    warmup: int = Field(default=0, ge=0, le=100)
    seconds: float = Field(default=60, ge=0.1, le=LIMITS["seconds"])
    rate: float | None = Field(default=None, ge=0.1, le=500)
    environment: Literal["local", "development", "test"] = "local"

    @model_validator(mode="after")
    def volume(self):
        if self.requests + self.warmup > LIMITS["requests"]:
            raise ValueError("Request limit includes warm-ups")
        return self


@dataclass(frozen=True, repr=False)
class Target:
    origin: str
    ip: str
    host: str
    url: httpx.URL
    headers: dict
    content: bytes
    addresses: frozenset[str]


def permitted(ip):
    addr = ipaddress.IPv4Address(ip)
    return not (
        addr.is_link_local
        or addr.is_multicast
        or addr.is_reserved
        or ip.startswith("0.")
        or ip in ("100.100.100.200", "168.63.129.16")
    ) and (
        addr.is_global
        or addr.is_loopback
        or any(
            addr in ipaddress.ip_network(cidr)
            for cidr in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
        )
    )


def validated_addresses(addresses: set[str] | frozenset[str]) -> frozenset[str]:
    check(addresses, "No IPv4 address found. Check DNS from the QueryFlight server.")
    check(len(addresses) <= 64, "Too many IPv4 addresses. Use a dedicated test hostname.")
    check(all(permitted(ip) for ip in addresses), "Protected destination in DNS results.")
    return frozenset(addresses)


async def resolve(host, port):
    items = await asyncio.wait_for(
        asyncio.get_running_loop().getaddrinfo(
            host, port, family=socket.AF_INET, type=socket.SOCK_STREAM
        ),
        timeout=3,
    )
    return {row[4][0] for row in items}


def inputs(e):
    check(
        e.url.isascii() and not re.search(r"[\\?#@\s\x00-\x1f\x7f]", e.url),
        "Use a plain HTTP(S) URL. Supply parameters separately.",
    )
    parts = urlsplit(e.url)
    host = parts.hostname or ""
    check(
        parts.scheme in ("http", "https")
        and re.fullmatch(r"[a-z0-9][a-z0-9.-]{0,252}", host)
        and not host.endswith(".")
        and ".." not in host
        and parts.port != 0,
        "Use an HTTP(S) hostname or IPv4 address and valid port.",
    )
    port = parts.port or (443 if parts.scheme == "https" else 80)
    authority = host + (f":{parts.port}" if parts.port else "")
    check(parts.netloc == authority, "Use a lowercase canonical host and numeric port.")
    origin = f"{parts.scheme}://{authority}"
    path = parts.path or "/"
    check(set(re.findall(r"\{([\w.-]+)\}", path)) == set(e.path), "Match every path placeholder.")
    for key, value in e.path.items():
        check(value not in ("", ".", ".."), "Use nonempty path values.")
        path = path.replace("{" + key + "}", quote(value, safe=""))
    check("{" not in path and "}" not in path and not path.startswith("//"), "Invalid path.")
    headers = {}
    for key, value in e.headers.items():
        k = key.lower()
        check(
            k not in headers and allowed_header(k),
            "Remove duplicate, routing or reserved headers.",
        )
        headers[k] = value
    check(
        not any(
            "{{" in v
            for v in [
                *e.path.values(),
                *e.query.values(),
                *e.headers.values(),
                e.body.replace(SEQUENCE, ""),
                e.auth.value,
                e.auth.username,
            ]
        ),
        "Resolve template variables first.",
    )
    query = e.query.copy()
    a = e.auth
    if a.kind != "none":
        check(
            a.value and not any(ord(c) < 32 or ord(c) == 127 for c in a.value + a.username),
            "Supply a valid runtime credential.",
        )
        if a.kind == "basic":
            check(a.username and ":" not in a.username, "Supply a Basic username without colons.")
            headers["authorization"] = (
                "Basic " + base64.b64encode((a.username + ":" + a.value).encode()).decode()
            )
        elif a.kind == "bearer":
            headers["authorization"] = "Bearer " + a.value
        else:
            check(a.key, "Supply an API key name.")
            if a.kind == "query":
                check(a.key not in query, "Duplicate API key parameter.")
                query[a.key] = a.value
            else:
                k = a.key.lower()
                check(
                    allowed_header(k) and k not in headers,
                    "Reserved API key header.",
                )
                headers[k] = a.value
    content = e.body.encode()
    if content:
        check(
            e.method in WRITES and len(content) <= LIMITS["body_bytes"],
            "Invalid body method or size.",
        )
        if e.content_type == "application/json":
            try:
                json.loads(content, parse_constant=lambda _: check(False, "Invalid JSON number."))
            except json.JSONDecodeError:
                if SEQUENCE in e.body:
                    raise Invalid(JSON_SEQUENCE_HELP) from None
                raise Invalid("Supply a valid JSON request body.") from None
        if e.content_type == "application/x-www-form-urlencoded":
            check(
                e.body.isascii()
                and all("=" in pair for pair in e.body.split("&"))
                and not re.search(r"%(?![0-9a-fA-F]{2})", e.body),
                "Supply URL-encoded key=value pairs.",
            )
        headers["content-type"] = e.content_type
    headers.update({"host": authority, "accept-encoding": "identity"})
    check(
        all(v.isascii() and v.strip() == v and v.isprintable() for v in headers.values())
        and sum(len(k) + len(v) + 4 for k, v in headers.items()) <= 7900,
        "Check header characters and size.",
    )
    url = httpx.URL(origin + path, params=query)
    check(len(url.raw_path) <= 8192 and url.host == host, "Invalid or oversized request path.")
    return origin, host, port, url, headers, content


def operator_targets() -> dict[str, str]:
    try:
        targets = {}
        for pair in os.getenv("QF_API_TARGETS", "").split(","):
            if pair.strip():
                origin, pin = (part.strip() for part in pair.split("=", 1))
                check(
                    origin and pin and origin not in targets, "Check operator target configuration."
                )
                targets[origin] = pin
        return targets
    except ValueError:
        raise Invalid("Check operator target configuration.") from None


def verified_pin(origin: str, pin: str, addresses: frozenset[str]) -> str:
    if origin == "http://api-fixture:9090" and pin == "fixture":
        check(len(addresses) == 1, "Use one private demo fixture instance.")
        pin = next(iter(addresses))
        check(ipaddress.IPv4Address(pin).is_private, "Invalid demo fixture address.")
    check(pin in addresses, "DNS no longer includes the authorized IP. Verify registration.")
    return pin


async def authorize(e, dynamic=None, validate_saved=None):
    try:
        origin, host, port, url, headers, content = inputs(e)
        entries = operator_targets()
        if dynamic and origin in dynamic:
            entries.setdefault(origin, dynamic[origin])
        check(
            origin in entries,
            "Origin not registered. Authorize it in API Collections or configure QF_API_TARGETS.",
        )
        answers = frozenset(await resolve(host, port))
        if validate_saved and dynamic and origin in dynamic:
            check(
                entries[origin] == dynamic[origin],
                "Operator pin changed. Revoke the browser grant.",
            )
            await validate_saved(origin, host, port, answers)
        addresses = validated_addresses(answers)
        pin = verified_pin(origin, entries[origin], addresses)
        return Target(origin, pin, host, url.copy_with(host=pin), headers, content, addresses)
    except Invalid:
        raise
    except Exception:
        raise Invalid("Check URL, body, operator registration and DNS resolution.") from None
