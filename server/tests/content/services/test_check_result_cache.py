"""Identical admission coalesces; every semantic input and engine identity invalidates."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import override

import pytest

from dmw.content.services.change_sets.check_result_cache import CheckResultCache
from dmw.kernel.checks import (
    CannotRunReason,
    CheckKind,
    CheckReport,
    CheckRequest,
    CheckResult,
    CheckStatus,
    ContextGraph,
    DerivationRule,
    DerivedGraph,
    MaterialisedGraph,
    RdfGraphSource,
)

REQUEST = CheckRequest(
    (RdfGraphSource("head", b"<urn:s> <urn:p> <urn:o> ."),),
    (),
    (),
    (),
    run_consistency_checks=False,
)
REPORT = CheckReport("fictional-engine/1", 1, 1, ())
SCOPE = ("collection@head", "base", "library@pin")


class Engine:
    def __init__(self) -> None:
        self.cache_identity = "fictional-engine/1"
        self.calls = 0
        self.report = REPORT

    async def run_checks(self, request: CheckRequest) -> CheckReport:
        del request
        self.calls += 1
        return self.report

    async def materialise(self, source: RdfGraphSource) -> MaterialisedGraph:
        """Not cached: an ontology release's full artefact is made once per release."""
        raise NotImplementedError(source.name)

    async def derive(
        self,
        model: tuple[RdfGraphSource, ...],
        data: tuple[RdfGraphSource, ...],
        rules: tuple[DerivationRule, ...],
    ) -> DerivedGraph:
        """Not cached: a derived graph is rebuilt for each reader (checks.md DR-2)."""
        raise NotImplementedError(len(model) + len(data) + len(rules))


class PausedEngine(Engine):
    def __init__(self) -> None:
        super().__init__()
        self.started = asyncio.Event()
        self.release = asyncio.Event()

    @override
    async def run_checks(self, request: CheckRequest) -> CheckReport:
        self.calls += 1
        self.started.set()
        await self.release.wait()
        return self.report


@pytest.mark.asyncio
async def test_same_input_coalesces_and_one_cancelled_caller_cannot_cancel_the_others() -> None:
    engine, cache = PausedEngine(), CheckResultCache()
    first = asyncio.create_task(cache.run(engine, REQUEST, scope=SCOPE))
    await engine.started.wait()
    second = asyncio.create_task(cache.run(engine, REQUEST, scope=SCOPE))
    first.cancel()
    with pytest.raises(asyncio.CancelledError):
        await first
    engine.release.set()
    assert await second == REPORT
    assert await cache.run(engine, REQUEST, scope=SCOPE) == REPORT
    assert engine.calls == 1


@pytest.mark.asyncio
async def test_heads_pins_context_content_and_engine_versions_each_invalidate() -> None:
    engine, cache = Engine(), CheckResultCache()
    await cache.run(engine, REQUEST, scope=SCOPE)
    await cache.run(engine, replace(REQUEST), scope=SCOPE)
    assert engine.calls == 1
    requests = (
        replace(REQUEST, model=(RdfGraphSource("another-head", REQUEST.model[0].turtle),)),
        replace(REQUEST, model=(RdfGraphSource("head", b""),)),
        replace(REQUEST, data=REQUEST.model),
        replace(REQUEST, context_graphs=(ContextGraph("urn:context", REQUEST.model),)),
        replace(REQUEST, context_graphs=(ContextGraph("urn:context", (), "missing"),)),
        replace(REQUEST, run_consistency_checks=True),
    )
    for request in requests:
        await cache.run(engine, request, scope=SCOPE)
    await cache.run(engine, REQUEST, scope=("new-head", *SCOPE[1:]))
    await cache.run(engine, REQUEST, scope=(*SCOPE[:2], "library@new-pin"))
    await cache.run(engine, REQUEST, scope=(SCOPE[0], "new-base", SCOPE[2]))
    engine.cache_identity = "fictional-engine/2"
    await cache.run(engine, REQUEST, scope=SCOPE)
    assert engine.calls == 11


@pytest.mark.asyncio
async def test_reports_are_bounded_and_incomplete_results_are_retried() -> None:
    engine, cache = Engine(), CheckResultCache(maximum_reports=1)
    await cache.run(engine, REQUEST, scope=SCOPE)
    await cache.run(engine, REQUEST, scope=("other-head",))
    await cache.run(engine, REQUEST, scope=SCOPE)
    assert engine.calls == 3
    tiny = CheckResultCache(maximum_bytes=1)
    await tiny.run(engine, REQUEST, scope=SCOPE)
    await tiny.run(engine, REQUEST, scope=SCOPE)
    assert engine.calls == 5
    engine.report = replace(
        REPORT,
        results=(
            CheckResult(
                "consistency",
                CheckKind.CONSISTENCY,
                CheckStatus.CANNOT_RUN,
                "retry",
                CannotRunReason.ENGINE_FAILED,
                (),
                0,
                None,
            ),
        ),
    )
    retry = CheckResultCache()
    await retry.run(engine, REQUEST, scope=SCOPE)
    await retry.run(engine, REQUEST, scope=SCOPE)
    assert engine.calls == 7


@pytest.mark.asyncio
async def test_failed_checks_are_reused_and_engine_instances_are_isolated() -> None:
    engine, cache = Engine(), CheckResultCache()
    engine.report = replace(
        REPORT,
        results=(
            CheckResult(
                "consistency",
                CheckKind.CONSISTENCY,
                CheckStatus.FAILED,
                "violation",
                None,
                (),
                0,
                None,
            ),
        ),
    )
    for _ in range(2):
        assert await cache.run(engine, REQUEST, scope=SCOPE) == engine.report
    assert engine.calls == 1
    other = Engine()
    assert await cache.run(other, REQUEST, scope=SCOPE) == REPORT
    assert other.calls == 1


@pytest.mark.asyncio
async def test_a_report_that_leaves_out_a_requested_check_is_retried() -> None:
    """A report answers every check its request names (`CheckRequest.requested_check_ids`);
    one that leaves one out is incomplete, so the next look runs the checks again (#216 cut 3,
    Sol round 3: else a readiness case that could not run would stay so)."""
    engine, cache = Engine(), CheckResultCache()
    consistency = replace(REQUEST, run_consistency_checks=True)

    for _ in range(2):
        assert await cache.run(engine, consistency, scope=SCOPE) == REPORT

    assert engine.calls == 2
