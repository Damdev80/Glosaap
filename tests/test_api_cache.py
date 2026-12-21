"""Vencimiento, expulsión y concurrencia de la caché web."""
from concurrent.futures import Future, ThreadPoolExecutor
from threading import Event
from unittest.mock import Mock

import pytest

from app.api.cache import TTLCache


def test_expiration_refresh_and_clear():
    clock = Mock(return_value=0)
    cache = TTLCache(ttl=10, clock=clock)
    load = Mock(side_effect=[1, 2, 3, 4])
    assert cache.get_or_load("a", load) == (1, False)
    clock.return_value = 9
    assert cache.get_or_load("a", load) == (1, True)
    assert load.call_count == 1
    clock.return_value = 10
    assert cache.get_or_load("a", load) == (2, False)
    assert cache.get_or_load("a", load, refresh=True) == (3, False)
    assert cache.get_or_load("a", load) == (3, True)
    cache.clear()
    assert cache.get_or_load("a", load) == (4, False)


def test_zero_ttl_disables_cache(monkeypatch):
    monkeypatch.setenv("GLOSA_WEB_CACHE_TTL", "0")
    cache = TTLCache()
    load = Mock(return_value=None)
    for _ in range(2):
        assert cache.get_or_load("a", load) == (None, False)
    assert load.call_count == 2


def test_insert_purges_expired_entries_before_evicting_live_lru():
    clock = Mock(return_value=0)
    cache = TTLCache(ttl=10, maxsize=3, clock=clock)
    for key in ("old", "older"):
        cache.get_or_load(key, lambda: 1)
    clock.return_value = 5
    cache.get_or_load("live", lambda: 2)
    for key in ("old", "older"):
        assert cache.get_or_load(key, lambda: 0) == (1, True)
    clock.return_value = 10
    cache.get_or_load("new", lambda: 3)
    assert cache.get_or_load("live", lambda: 0) == (2, True)
    assert set(cache._entries) == {"live", "new"}


@pytest.mark.parametrize("failure", [False, True])
def test_refresh_waits_for_pending_load_then_reloads(monkeypatch, failure):
    started, joined = Event(), Event()

    class ObservedFuture(Future):
        def result(self, timeout=None):
            joined.set()
            return super().result(timeout=5)

    monkeypatch.setattr("app.api.cache.Future", ObservedFuture)
    cache = TTLCache(ttl=60)

    def initial():
        started.set()
        assert joined.wait(5)
        if failure:
            raise RuntimeError("sin conexión")
        return "old"

    def reload():
        assert joined.is_set()
        return "new"

    loader = Mock(side_effect=reload)
    with ThreadPoolExecutor(max_workers=3) as pool:
        first = pool.submit(cache.get_or_load, "a", initial)
        assert started.wait(5)
        refreshes = [pool.submit(cache.get_or_load, "a", loader, refresh=True) for _ in range(2)]
        if failure:
            with pytest.raises(RuntimeError, match="sin conexión"):
                first.result(timeout=5)
        else:
            assert first.result(timeout=5) == ("old", False)
        for refresh in refreshes:
            assert refresh.result(timeout=5) == ("new", False)
    loader.assert_called_once_with()
    assert cache.get_or_load("a", lambda: None) == ("new", True)


def test_lru_hit_keeps_entry():
    cache = TTLCache(ttl=60)
    for key in range(64):
        assert cache.get_or_load(key, lambda: 1) == (1, False)
    assert cache.get_or_load(0, lambda: 2) == (1, True)
    cache.get_or_load(64, lambda: 2)
    assert cache.get_or_load(1, lambda: 2) == (2, False)
    assert cache.get_or_load(0, lambda: 2) == (1, True)


@pytest.mark.parametrize("failure", [False, True])
def test_single_flight_shares_value_or_error_and_retries(monkeypatch, failure):
    started = Event()
    waiting = Event()

    class ObservedFuture(Future):
        def result(self, timeout=None):
            waiting.set()
            return super().result(timeout=5)

    monkeypatch.setattr("app.api.cache.Future", ObservedFuture)
    cache = TTLCache(ttl=60)

    def query():
        started.set()
        assert waiting.wait(5)
        if failure:
            raise RuntimeError("sin conexión")
        return 42

    loader = Mock(side_effect=query)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(cache.get_or_load, "sql", loader)
        assert started.wait(5)
        second = pool.submit(cache.get_or_load, "sql", loader)
        if failure:
            for task in (first, second):
                with pytest.raises(RuntimeError, match="sin conexión"):
                    task.result(timeout=5)
            assert cache.get_or_load("sql", lambda: 7) == (7, False)
        else:
            assert first.result(timeout=5) == (42, False)
            assert second.result(timeout=5) == (42, True)
    assert loader.call_count == 1


def test_clear_during_load_does_not_repopulate_or_block_another_key():
    cache = TTLCache(ttl=60)
    started, release = Event(), Event()

    def query():
        started.set()
        assert release.wait(5)
        return "old"

    with ThreadPoolExecutor(max_workers=1) as pool:
        previous = pool.submit(cache.get_or_load, "a", query)
        assert started.wait(5)
        try:
            assert cache.get_or_load("b", lambda: 1) == (1, False)
            cache.clear()
            assert cache.get_or_load("a", lambda: "new") == ("new", False)
        finally:
            release.set()
        assert previous.result(timeout=5) == ("old", False)
    assert cache.get_or_load("a", lambda: None) == ("new", True)
