import sys
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from threading import BoundedSemaphore, Lock, RLock
from time import perf_counter_ns
from uuid import uuid4
from weakref import WeakKeyDictionary

from sqlalchemy import event

from .collector import Collector
from .models import RequestStart, RequestTrace, SourceLocation, SQLTrace
from .sql import SQLNormalizer


@dataclass
class _Request:
    owner: object
    start: RequestStart
    clock: int
    active: bool = True
    order: int = 0
    queries: list[SQLTrace] = field(default_factory=list)
    lock: object = field(default_factory=RLock)


_current: ContextVar[_Request | None] = ContextVar("queryflight_request", default=None)
_notifying: ContextVar[bool] = ContextVar("queryflight_notifying", default=False)
_registry = WeakKeyDictionary()
_registry_lock = Lock()


def current_trace_id() -> str | None:
    """Read-only correlation for the active request; no event or parameter access."""
    request = _current.get()
    return request.start.trace_id if request is not None and request.active else None


class Instrumentation:
    def __init__(
        self,
        collector: Collector,
        max_active: int = 100,
        max_queries: int = 100,
        source_root: Path | None = None,
    ):
        if not 1 <= max_active <= 1000 or not 1 <= max_queries <= 1000:
            raise ValueError("trace limits must be between 1 and 1000")
        self.source_root = source_root.resolve() if source_root is not None else None
        self.collector = collector
        self.max_queries = max_queries
        self._slots = BoundedSemaphore(max_active)
        self._normalizer = SQLNormalizer()
        self.enabled = True

    def _notify(self, method, value):
        token = _notifying.set(True)
        try:
            getattr(self.collector, method)(value)
        except Exception:
            pass  # Collector failure must not replace an application/DB exception.
        finally:
            _notifying.reset(token)

    def begin(self, method):
        if not self.enabled or _notifying.get() or not self._slots.acquire(blocking=False):
            return None
        try:
            request = _Request(
                self,
                RequestStart(
                    trace_id=uuid4().hex,
                    method=method
                    if method
                    in {
                        "GET",
                        "POST",
                        "PUT",
                        "PATCH",
                        "DELETE",
                        "HEAD",
                        "OPTIONS",
                        "CONNECT",
                        "TRACE",
                    }
                    else "OTHER",
                    started_at=datetime.now(UTC),
                ),
                perf_counter_ns(),
            )
            self._notify("request_started", request.start)
            return request
        except Exception:
            self._slots.release()
            return None

    def finish(self, request, scope, status, failed):
        with request.lock:
            if not request.active:
                return
            request.active = False
            try:
                route = getattr(scope.get("route"), "path", "[unmatched]")
                trace = RequestTrace(
                    **request.start.model_dump(),
                    route=route[:256],
                    status_code=status,
                    duration_ms=(perf_counter_ns() - request.clock) / 1e6,
                    outcome="failed" if failed or status is None or status >= 500 else "completed",
                    queries=tuple(sorted(request.queries, key=lambda q: q.order)),
                    dropped_queries=request.order - len(request.queries),
                )
                self._notify("request_completed", trace)
            except Exception:
                pass
            finally:
                request.queries.clear()
                self._slots.release()

    def attach(self, engine):
        """Call at startup, before connections are checked out. Idempotent per owner."""
        target = getattr(engine, "sync_engine", engine)
        if target.dialect.name != "postgresql":
            raise ValueError("Only PostgreSQL SQLAlchemy engines are supported")
        with _registry_lock:
            owner = _registry.get(target)
            if owner is self:
                return
            if owner is not None:
                raise ValueError("Engine already belongs to another instrumentation instance")
            listeners = [
                ("before_cursor_execute", self._before),
                ("after_cursor_execute", self._after),
                ("handle_error", self._error),
            ]
            installed = []
            try:
                for name, callback in listeners:
                    event.listen(target, name, callback)
                    installed.append((name, callback))
            except Exception:
                for name, callback in installed:
                    event.remove(target, name, callback)
                raise
            _registry[target] = self

    def detach(self, engine):
        """Remove at shutdown after requests drain, never during event dispatch."""
        target = getattr(engine, "sync_engine", engine)
        with _registry_lock:
            if _registry.get(target) is not self:
                return
            for name, callback in [
                ("before_cursor_execute", self._before),
                ("after_cursor_execute", self._after),
                ("handle_error", self._error),
            ]:
                event.remove(target, name, callback)
            del _registry[target]

    def _source(self):
        if self.source_root is None:
            return None
        frame = sys._getframe(1)
        try:
            for _ in range(32):
                if frame is None:
                    break
                path = Path(frame.f_code.co_filename)
                if path.is_absolute():
                    try:
                        path = path.resolve()
                    except (OSError, RuntimeError, ValueError):
                        frame = frame.f_back
                        continue
                if path.is_relative_to(self.source_root):
                    relative = path.relative_to(self.source_root).as_posix()
                    excluded = {".venv", "venv", "site-packages", "dist-packages"}
                    if path.parent != Path(__file__).resolve().parent and excluded.isdisjoint(
                        path.parts
                    ):
                        return SourceLocation(
                            file=relative[:256],
                            line=frame.f_lineno,
                            function=frame.f_code.co_name[:128],
                        )
                frame = frame.f_back
        finally:
            del frame  # Never retain stacks, locals, parameters or absolute paths.
        return None

    def _before(self, conn, cursor, statement, parameters, context, executemany):
        try:
            request = _current.get()
            if not self.enabled or _notifying.get() or request is None or request.owner is not self:
                return
            with request.lock:
                if not request.active:
                    return
                request.order += 1
                if request.order > self.max_queries:
                    return
                # Reserve an order, but retain no statement, parameters, cursor or connection.
                normalized = self._normalizer.normalize(statement)
                context._queryflight_pending = (
                    request,
                    request.order,
                    normalized,
                    self._source(),
                    perf_counter_ns(),
                )
        except Exception:
            pass

    def _end(self, context, success):
        if context is None:
            return
        try:
            pending = getattr(context, "_queryflight_pending", None)
            if pending is None:
                return
            del context._queryflight_pending
            request, order, normalized, source, start = pending
            duration = (perf_counter_ns() - start) / 1e6
            with request.lock:
                if not request.active or not self.enabled:
                    return
                query = SQLTrace(
                    trace_id=request.start.trace_id,
                    order=order,
                    duration_ms=duration,
                    success=success,
                    statement=normalized[0],
                    fingerprint=normalized[1],
                    fingerprint_version=normalized[2],
                    source=source,
                )
                request.queries.append(query)
                self._notify("sql_executed", query)
        except Exception:
            pass

    def _after(self, conn, cursor, statement, parameters, context, executemany):
        self._end(context, True)

    def _error(self, exception_context):
        self._end(exception_context.execution_context, False)
        # Returning None preserves SQLAlchemy's original error propagation.


class TraceMiddleware:
    def __init__(self, app, instrumentation: Instrumentation):
        self.app = app
        self.instrumentation = instrumentation

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        runtime = self.instrumentation
        request = runtime.begin(scope.get("method", "OTHER"))
        # Clear any inherited context even if this request cannot be collected.
        token = _current.set(request)
        status = None

        async def traced_send(message):
            nonlocal status
            await send(message)
            if message["type"] == "http.response.start":
                status = message["status"]
            if (
                message["type"] == "http.response.body"
                and not message.get("more_body", False)
                and request is not None
            ):
                runtime.finish(request, scope, status, False)

        try:
            await self.app(scope, receive, traced_send)
        except BaseException:
            if request is not None:
                runtime.finish(request, scope, status, True)
            raise
        finally:
            try:
                if request is not None:
                    runtime.finish(request, scope, status, True)
            finally:
                _current.reset(token)
