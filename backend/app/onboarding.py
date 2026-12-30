"""Local operator actions. No persistent credential store or browser-selected file paths."""

import asyncio
import ipaddress
import json
import os
import re
import socket
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Literal
from uuid import uuid4

import httpx
from fastapi import APIRouter, Request
from pydantic import Field, SecretStr
from starlette.concurrency import run_in_threadpool

from app import grants
from app import http_target as policy
from app.benchmarks import LocalRoute
from app.config import ExternalDatabaseProfile
from app.database_integration import DatabaseProfileManager, ProfileError
from app.http_target import Input, Invalid, check


class SetupRoute(LocalRoute):
    max_bytes = 320 * 1024


router = APIRouter(prefix="/api/setup", route_class=SetupRoute)
BLOCKED = {
    "db",
    "sandbox-db",
    "app",
    "test-db",
    "metadata",
    "metadata.google.internal",
    "kubernetes.default",
    "gateway.docker.internal",
}
PROTECTED = {
    22,
    25,
    53,
    111,
    135,
    139,
    389,
    445,
    465,
    587,
    636,
    2375,
    2376,
    2379,
    2380,
    3306,
    5433,
    6379,
    6443,
    8000,
    10250,
    11211,
    27017,
}


async def checked_addresses(host, port, *, postgres=False, resolved=None) -> frozenset[str]:
    check(
        host not in BLOCKED
        and len(host) <= 253
        and all(
            re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", part) for part in host.split(".")
        ),
        "Use a canonical lowercase development hostname or IPv4.",
    )
    reserved = PROTECTED | {
        int(os.getenv("QF_MANAGEMENT_PORT", "8000")),
        int(os.getenv("QF_DEMO_PORT", "5433")),
    }
    check(
        port not in reserved
        and (port >= 1024 or (not postgres and port in (80, 443)))
        and (postgres or port != 5432),
        "Reserved service port.",
    )
    try:
        addresses = policy.validated_addresses(
            await policy.resolve(host, port) if resolved is None else resolved
        )
        if os.getenv("QF_COMPOSE_NETWORK") == "1":
            internal = await asyncio.gather(
                *(policy.resolve(n, port) for n in ("db", "sandbox-db", socket.gethostname()))
            )
            check(all(internal), "Cannot verify internal service addresses.")
            check(all(addresses.isdisjoint(group) for group in internal), "Protected destination.")
        for ip in addresses:
            if ipaddress.IPv4Address(ip).is_loopback:
                check(
                    host in ("127.0.0.1", "localhost") and addresses == {"127.0.0.1"},
                    "Use explicit loopback.",
                )
        return addresses
    except (OSError, TimeoutError, ValueError, UnicodeError):
        raise Invalid("Cannot verify destination. Check DNS and network access.") from None


async def destination(host, port, *, postgres=False):
    addresses = await checked_addresses(host, port, postgres=postgres)
    check(len(addresses) == 1, "Use a database hostname with one stable IPv4 address.")
    return next(iter(addresses))


class Address(Input):
    host: str = Field(max_length=253)
    port: int = Field(ge=1, le=65535)


class Database(Address):
    name: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9 ._-]{0,62}$")
    database: str = Field(pattern=r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,62}$")
    username: str = Field(pattern=r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,62}$")
    password: SecretStr = Field(min_length=1, max_length=1024)
    schemas: str = Field(max_length=512)
    sslmode: Literal["verify-full", "disable"] = "verify-full"
    ca: str = Field(default="", max_length=32768, repr=False)
    connect_timeout: int = Field(ge=2, le=10, default=3)
    allow_estimated_plans: bool = False
    replace: str | None = None
    ip: str
    confirm: bool
    generation: int


class Choice(Input):
    key: str
    generation: int
    confirm: bool


class Setup:
    def __init__(self, manager):
        self.manager = manager
        self.original = manager.profile
        self.profiles = {}
        self.active = "operator"
        self.lock = asyncio.Lock()
        self.directory = None
        self.attempts = []
        self.inspections: dict[str, frozenset[str]] = {}

    def limit(self):
        now = time.monotonic()
        self.attempts = [t for t in self.attempts if now - t < 60]
        check(len(self.attempts) < 40, "Too many setup requests. Retry after a minute.")
        self.attempts.append(now)

    def close(self):
        try:
            self.manager.select(self.original)
        finally:
            self.profiles.clear()
            if self.directory:
                self.directory.cleanup()
                self.directory = None

    def _discard_ca(self, cert):
        try:
            cert.unlink(missing_ok=True)
            if self.directory and not any(cert.parent.iterdir()):
                self.directory.cleanup()
                self.directory = None
        except OSError:
            raise Invalid("Temporary CA cleanup failed. Refresh connections and retry.") from None

    def status(self):
        return dict(
            active=self.active,
            generation=self.manager.status()["generation"],
            operator=self.original.configured,
            items=[
                dict(
                    key=k,
                    **p.model_dump(
                        include={
                            "name",
                            "host",
                            "port",
                            "database",
                            "username",
                            "schemas",
                            "sslmode",
                            "connect_timeout",
                            "allow_estimated_plans",
                        }
                    ),
                    custom_ca=bool(p.sslrootcert and p.sslrootcert.is_absolute()),
                )
                for k, p in self.profiles.items()
            ],
        )

    def remove(self, key):
        old = self.profiles[key]
        if old.sslrootcert and old.sslrootcert.is_absolute():
            self._discard_ca(old.sslrootcert)
        del self.profiles[key]

    async def save(self, b):
        check(
            b.confirm and b.generation == self.manager.status()["generation"],
            "Confirm the current connection details.",
        )
        check(
            b.replace in self.profiles if b.replace else len(self.profiles) < 5,
            "Refresh connections or remove a profile first.",
        )
        check(
            b.name != self.original.name
            and all(p.name != b.name or k == b.replace for k, p in self.profiles.items()),
            "Choose a unique connection name.",
        )
        check(
            b.ip == await destination(b.host, b.port, postgres=True),
            "Destination changed. Inspect again.",
        )
        check(
            b.sslmode == "verify-full" or (b.ip == "127.0.0.1" and not b.ca),
            "Use verified TLS outside loopback.",
        )
        check("\x00" not in b.password.get_secret_value(), "Invalid password.")
        key = uuid4().hex
        cert = None
        if b.ca:
            check(
                re.fullmatch(
                    r"\s*(?:-----BEGIN CERTIFICATE-----[A-Za-z0-9+/=\r\n]+"
                    r"-----END CERTIFICATE-----\s*)+",
                    b.ca,
                ),
                "Use public PEM certificates only.",
            )
            if not self.directory:
                self.directory = tempfile.TemporaryDirectory()
        try:
            if b.ca:
                fd, path = tempfile.mkstemp(dir=self.directory.name)
                cert = Path(path)
                with os.fdopen(fd, "w") as out:
                    out.write(b.ca)
            profile = ExternalDatabaseProfile(
                **b.model_dump(exclude={"ca", "ip", "confirm", "replace", "generation"}),
                sslrootcert=cert,
            )
            profile._pin = b.ip
            if not cert and b.sslmode == "verify-full":
                profile.sslrootcert = Path("system")
            await run_in_threadpool(DatabaseProfileManager(profile).verify)
            if b.replace:
                self.remove(b.replace)
            self.manager.select(profile)
            self.profiles[key] = profile
            self.active = key
        finally:
            if cert and key not in self.profiles:
                self._discard_ca(cert)


@contextmanager
def idle(request):
    state = request.app.state
    lock = state.sandbox_manager.lifecycle
    check(lock.acquire(False), "Finish the active benchmark or sandbox operation first.")
    try:
        yield
    finally:
        lock.release()


@router.get("/connections")
async def connections(request: Request):
    return request.app.state.setup.status()


@router.post("/resolve")
async def resolve(request: Request, body: Address):
    setup = request.app.state.setup
    setup.limit()
    check(not setup.lock.locked(), "Setup busy.")
    async with setup.lock:
        return {"ip": await destination(body.host, body.port, postgres=True)}


@router.post("/connections")
async def save(request: Request, body: Database):
    setup = request.app.state.setup
    setup.limit()
    check(not setup.lock.locked(), "Setup busy.")
    async with setup.lock:
        with idle(request):
            try:
                await setup.save(body)
            except ProfileError as exc:
                raise Invalid(exc.message) from None
            except (OSError, ValueError):
                raise Invalid("Check schemas, TLS and connection fields.") from None
            return setup.status()


@router.post("/connections/{action}")
async def change(request: Request, action: Literal["select", "remove"], body: Choice):
    setup = request.app.state.setup
    check(not setup.lock.locked(), "Setup busy.")
    async with setup.lock:
        with idle(request):
            check(
                body.confirm and body.generation == setup.status()["generation"],
                "Confirm against refreshed connection details.",
            )
            key = body.key
            check(
                key in setup.profiles or (key == "operator" and action == "select"),
                "Unknown profile.",
            )
            if action == "select" or key == setup.active:
                setup.active = key if action == "select" else "operator"
                setup.manager.select(
                    setup.original if setup.active == "operator" else setup.profiles[key]
                )
            if action == "remove":
                setup.remove(key)
            return setup.status()


class Origin(Input):
    save: bool = False
    origin: str = Field(max_length=320)
    ip: str = ""
    confirm: bool = False


@router.get("/targets")
async def targets(request: Request):
    service = request.app.state.benchmarks
    data = dict(targets=service.targets)
    if service.saved:
        data.update(saved=service.saved, stale=sorted(service.stale))
    if service.damaged:
        data["damaged"] = True
    return data


@router.post("/targets/recover")
async def recover(request: Request, body: Origin):
    check(body.confirm and body.origin == "", "Confirm removal of invalid grants.")
    service = request.app.state.benchmarks
    with idle(request):
        check(not service.validating, "Target validation in progress.")
        for key in tuple(service.damaged):
            grants.change(service, key)
            service.damaged.remove(key)
    return await targets(request)


@router.post("/targets/{action}")
async def target(action: Literal["inspect", "register", "revoke"], body: Origin, request: Request):
    setup = request.app.state.setup
    service = request.app.state.benchmarks
    check(not setup.lock.locked(), "Setup busy.")
    async with setup.lock:
        setup.limit()
        if action == "revoke":
            check(
                body.confirm and service.targets.get(body.origin) == body.ip,
                "Confirm this registration.",
            )
            with idle(request):
                check(not service.validating, "Target validation in progress.")
                if body.origin in service.saved:
                    grants.change(service, body.origin)
                    del service.saved[body.origin]
                    service.stale.discard(body.origin)
                del service.targets[body.origin]
                del service.target_answers[body.origin]
                setup.inspections.pop(body.origin, None)
                service.pending = None
            return await targets(request)
        try:
            e = policy.Endpoint(id="check", name="Check", url=body.origin)
            origin, host, port, *_ = policy.inputs(e)
        except Exception:
            raise Invalid("Enter an exact HTTP(S) origin without paths or credentials.") from None
        check(origin == body.origin, "Enter the exact origin without a path or trailing slash.")
        try:
            addresses = await checked_addresses(host, port)
        except Invalid:
            grants.expire(service, origin)
            raise
        if origin in service.saved and service.target_answers[origin] != addresses:
            grants.expire(service, origin)
        entries = policy.operator_targets()
        if origin in entries:
            check(action == "inspect", "This origin is managed by the operator environment.")
            ip = policy.verified_pin(origin, entries[origin], addresses)
            return dict(origin=origin, ip=ip, configured=True)
        ip = min(addresses, key=ipaddress.IPv4Address)
        if action == "inspect":
            if len(setup.inspections) >= 40 and origin not in setup.inspections:
                setup.inspections.pop(next(iter(setup.inspections)))
            setup.inspections[origin] = addresses
            return dict(origin=origin, ip=ip, configured=False)
        inspected = setup.inspections.get(origin)
        check(
            inspected == addresses or (not body.save and inspected is None and len(addresses) == 1),
            "DNS answers changed or inspection expired. Inspect the origin again.",
        )
        check(body.confirm and body.ip == ip, "Confirm the current verified IP address.")
        check(
            len(service.targets) + len(service.damaged) < 8 and origin not in service.targets,
            "Revoke an existing registration first.",
        )
        with idle(request):
            check(not service.validating, "Validation busy.")
            if body.save:
                service.saved[origin] = grants.change(service, origin, ip, addresses)
            service.targets[origin] = ip
            service.target_answers[origin] = addresses
            setup.inspections.pop(origin, None)
        return await targets(request)


class Document(Input):
    text: str | None = Field(default=None, max_length=262144, repr=False)
    url: str | None = Field(default=None, max_length=2048, repr=False)


async def download(service, url):
    check("{" not in url, "Use a concrete document URL.")
    e = policy.Endpoint(id="spec", name="Specification", url=url)
    target = await service.validate(e)
    data = bytearray()
    async with asyncio.timeout(6), httpx.AsyncHTTPTransport(trust_env=False, retries=0) as pool:
        response = await pool.handle_async_request(
            httpx.Request(
                "GET",
                target.url,
                headers=target.headers,
                extensions={
                    "sni_hostname": target.host,
                    "timeout": dict.fromkeys(("connect", "read", "write", "pool"), 4),
                },
            )
        )
        try:
            check(
                response.status_code == 200,
                "Use a direct specification returning 200. Redirects are blocked.",
            )
            check(
                response.headers.get("content-encoding", "identity").lower() == "identity",
                "Use an uncompressed document.",
            )
            async for chunk in response.aiter_raw():
                check(len(data) + len(chunk) <= 262144, "Maximum document size is 256 KiB.")
                data.extend(chunk)
        finally:
            await response.aclose()
    return bytes(data)


@router.post("/import")
async def preview(body: Document, request: Request):
    state = request.app.state
    check(not state.setup.lock.locked(), "Setup busy.")
    async with state.setup.lock:
        state.setup.limit()
        check(bool(body.url) != bool(body.text), "Choose one document.")
        try:
            data = await download(state.benchmarks, body.url) if body.url else body.text.encode()
            check(len(data) <= 262144, "Maximum document size is 256 KiB.")
            check(
                not data.lstrip().startswith(b"<"),
                "Swagger UI is HTML. Supply the direct JSON or YAML URL.",
            )
            proc = await asyncio.create_subprocess_exec(
                sys.executable,
                "-m",
                "app.import_document",
                cwd=Path(__file__).resolve().parents[1],
                env={"PYTHONDONTWRITEBYTECODE": "1"},
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
            )
            try:
                answer, _ = await asyncio.wait_for(proc.communicate(data), 3)
            finally:
                if proc.returncode is None:
                    proc.kill()
                    await proc.wait()
            check(
                proc.returncode == 0,
                "Invalid document. Check format, duplicate keys, aliases and references.",
            )
            return json.loads(answer)
        except (TimeoutError, httpx.HTTPError, OSError, ValueError):
            raise Invalid("Cannot read document. Check format, DNS, TLS and timeout.") from None
