"""A derived value is built once at a time per key, however many threads ask for it."""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from dmw.kernel.bounded_cache import BoundedCache


def test_callers_of_a_key_being_built_share_its_one_build() -> None:
    cache: BoundedCache[str, object] = BoundedCache(4)
    builds: list[str] = []
    started = threading.Event()
    release = threading.Event()

    second_started = threading.Event()

    def slow_build() -> object:
        builds.append("first")
        started.set()
        assert release.wait(5)
        return object()

    def second_build() -> object:
        builds.append("second")
        second_started.set()
        return object()

    with ThreadPoolExecutor(max_workers=3) as pool:
        first = pool.submit(cache.get_or_build, "graph", slow_build)
        assert started.wait(5)
        second = pool.submit(cache.get_or_build, "graph", second_build)
        second_started.wait(0.5)  # a second build would start at once
        other = cache.get_or_build("other graph", object)
        release.set()
        assert first.result(5) is second.result(5)

    assert builds == ["first"]
    assert cache.get_or_build("other graph", object) is other


def test_a_failed_build_is_built_again_by_the_next_caller() -> None:
    cache: BoundedCache[str, str] = BoundedCache(4)

    def failing() -> str:
        message = "fictional parse error"
        raise ValueError(message)

    with pytest.raises(ValueError, match="fictional parse error"):
        cache.get_or_build("graph", failing)
    assert cache.get_or_build("graph", lambda: "built") == "built"
