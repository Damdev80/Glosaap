"""Caché local de resultados de informes, compartida entre hilos de una aplicación."""
from __future__ import annotations

import os
import time
from collections import OrderedDict
from collections.abc import Callable, Hashable
from concurrent.futures import Future
from threading import Lock
from typing import Any, NamedTuple, TypeVar

T = TypeVar("T")


class _PendingLoad(NamedTuple):
    future: Future[tuple[Any, bool]]
    refresh: bool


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
        self._pending: dict[Hashable, _PendingLoad] = {}

    def get_or_load(
        self,
        key: Hashable,
        loader: Callable[[], T],
        refresh: bool = False,
        *,
        cacheable: Callable[[T], bool] | None = None,
    ) -> tuple[T, bool]:
        if self._ttl <= 0 or self._maxsize <= 0:
            return loader(), False

        with self._lock:
            entry = self._entries.pop(key, None)
            if entry is not None and not refresh and self._clock() < entry[0]:
                self._entries[key] = entry
                return entry[1], True

            pending = self._pending.get(key)
            if pending is None or (refresh and not pending.refresh):
                # Reservar el refresco antes de esperar para que otros refrescos lo compartan.
                load = self._pending[key] = _PendingLoad(Future(), refresh)
            else:
                load = pending

        if load is pending:
            value, can_cache = load.future.result()
            return value, can_cache and not refresh

        try:
            if pending is not None:
                pending.future.exception()  # Esperar sin propagar el error de la carga anterior.
            value = loader()
            can_cache = cacheable is None or cacheable(value)
            now = self._clock()
        except BaseException as exc:
            with self._lock:
                if self._pending.get(key) is load:
                    del self._pending[key]
            load.future.set_exception(exc)
            raise

        with self._lock:
            # clear() puede haber invalidado la carga mientras consultábamos SQL.
            if self._pending.get(key) is load:
                del self._pending[key]
                if can_cache:
                    expired = [k for k, (expires, _) in self._entries.items() if expires <= now]
                    for expired_key in expired:
                        del self._entries[expired_key]
                    self._entries[key] = (now + self._ttl, value)
                    if len(self._entries) > self._maxsize:
                        self._entries.popitem(last=False)
        load.future.set_result((value, can_cache))
        return value, False

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
            self._pending.clear()
