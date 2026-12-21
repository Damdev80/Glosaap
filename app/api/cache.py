"""Caché local de resultados de informes, compartida entre hilos de una aplicación."""
from __future__ import annotations

import os
import time
from collections import OrderedDict
from collections.abc import Callable, Hashable
from concurrent.futures import Future
from threading import Lock
from typing import Any, TypeVar

T = TypeVar("T")


class TTLCache:
    """LRU con vencimiento desde la carga y una sola consulta en curso por clave."""

    def __init__(
        self,
        ttl: int | None = None,
        maxsize: int = 64,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._ttl = int(os.getenv("GLOSA_WEB_CACHE_TTL", "300")) if ttl is None else ttl
        self._maxsize = maxsize
        self._clock = clock
        self._lock = Lock()
        self._entries: OrderedDict[Hashable, tuple[float, Any]] = OrderedDict()
        self._pending: dict[Hashable, Future[Any]] = {}

    def get_or_load(self, key: Hashable, loader: Callable[[], T], refresh: bool = False) -> tuple[T, bool]:
        if self._ttl <= 0 or self._maxsize <= 0:
            return loader(), False

        with self._lock:
            entry = self._entries.pop(key, None)
            if entry is not None and not refresh and self._clock() < entry[0]:
                self._entries[key] = entry
                return entry[1], True

            future = self._pending.get(key)
            owner = future is None
            if owner:
                future = self._pending[key] = Future()

        if not owner:
            return future.result(), True

        try:
            value = loader()
            expires_at = self._clock() + self._ttl
        except BaseException as exc:
            with self._lock:
                if self._pending.get(key) is future:
                    del self._pending[key]
            future.set_exception(exc)
            raise

        with self._lock:
            # clear() puede haber invalidado la carga mientras consultábamos SQL.
            if self._pending.get(key) is future:
                del self._pending[key]
                self._entries[key] = (expires_at, value)
                if len(self._entries) > self._maxsize:
                    self._entries.popitem(last=False)
        future.set_result(value)
        return value, False

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
            self._pending.clear()
