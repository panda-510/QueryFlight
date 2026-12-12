from collections import deque
from threading import Lock
from typing import Protocol

from app.instrumentation.models import RequestStart, RequestTrace, SQLTrace


class Collector(Protocol):
    def request_started(self, request: RequestStart) -> None: ...
    def sql_executed(self, query: SQLTrace) -> None: ...
    def request_completed(self, trace: RequestTrace) -> None: ...


class MemoryCollector:
    def __init__(self, capacity: int = 100):
        if not 1 <= capacity <= 1000:
            raise ValueError("capacity must be between 1 and 1000")
        self._traces: deque[RequestTrace] = deque(maxlen=capacity)
        self._lock = Lock()

    def request_started(self, request: RequestStart) -> None:
        pass

    def sql_executed(self, query: SQLTrace) -> None:
        pass

    def request_completed(self, trace: RequestTrace) -> None:
        with self._lock:
            self._traces.append(trace)

    def snapshot(self) -> tuple[RequestTrace, ...]:
        with self._lock:
            return tuple(self._traces)
