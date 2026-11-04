"""F162 measured: "Embed the corpus"'s first step over a corpus of RG's size, which takes the
corpus version as its document files (`corpus_documents@1`).

Manual, not part of the suite (its file name is no `test_*.py`). Run it against a disposable
MongoDB on the fleet:

    just gate --tests tests/threads/frozen_scopes/benchmark_embed_scale.py

Each figure is a JUnit property in the gate's results (`.gate-outcomes.xml`) and a line of
`f162-benchmark.txt` in the fleet job's results (`$FLEET_OUT`). The corpus is fictional and
shaped to RG's numbers (orchestrator, 3 Nov): 72,696 entries imported in 37 parts as
`seed-rg-full` does, each with a head, 92,925 subentries in all. Measured: when the run-to
request is answered and when the connector gets its `turn.start`; the freeze, its units and the
repository openings; serving every document file in contents pages of 128, as the file sets
do; and the heads and subentries the SDK reads from those files.
"""

from __future__ import annotations

import asyncio
import os
import threading
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from time import perf_counter
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.corpus.serialisation import parse_document
from dmw.content.domain.documents import segment_paths
from dmw.content.public.corpus import CorpusImportRecord, CorpusImportRequest, ImportMode
from dmw.content.services.corpus.corpora import CorpusService
from dmw.content.services.corpus.derived_records import DerivedRecordService
from dmw.content.versioning.pygit2_store import Pygit2VersionStoreProvider
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
from dmw.threads.domain.workflow_event_entries import WorkflowEventKind
from dmw.threads.frozen_scopes.models import FrozenScope
from dmw.threads.frozen_scopes.service import SourceInputs
from dmw.threads.protocol.tool_runs import TOOL_RUNS_V2_FEATURE
from tests.content.fictional_corpora import REGISTER_SEGMENTATION
from tests.threads.hub_support import connected
from tests.threads.process_support import Proposal, expand_tool, tool_step, use, workflow

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable, Coroutine

    from pydantic import JsonValue

    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

ENTRIES: Final = 72_696
SUBENTRIES: Final = 92_925
IMPORTS: Final = 37
PAGE_FILES: Final = 128
TEST_SECONDS: Final = 840.0
"""Below the gate's 900 s per-test fault timeout, so a slow run still reports."""
SEGMENTS: Final = ("head", "subentry")

UNITS: Final[JsonValue] = {
    "source": "selector",
    "selector": {
        "kind": "corpus_documents",
        "version": 1,
        "without_records": "corpus-vectors/1",
        "segments": list(SEGMENTS),
    },
}


@dataclass
class Meter:
    """Calls and seconds per measured function, from the event loop and worker threads."""

    counts: Counter[str] = field(default_factory=Counter)
    seconds: defaultdict[str, float] = field(default_factory=lambda: defaultdict(float))
    lock: threading.Lock = field(default_factory=threading.Lock)

    def add(self, name: str, elapsed: float) -> None:
        with self.lock:
            self.counts[name] += 1
            self.seconds[name] += elapsed

    def lines(self) -> list[str]:
        with self.lock:
            return [
                f"{name}: {self.counts[name]} calls, {self.seconds[name]:.2f} s"
                for name in sorted(self.counts)
            ]


def _timed[**P, R](
    meter: Meter, name: str, method: Callable[P, Awaitable[R]]
) -> Callable[P, Coroutine[object, object, R]]:
    async def timed(*args: P.args, **kwargs: P.kwargs) -> R:
        start = perf_counter()
        try:
            return await method(*args, **kwargs)
        finally:
            meter.add(name, perf_counter() - start)

    return timed


def _timed_batches[**P, T](
    meter: Meter, name: str, method: Callable[P, AsyncIterator[T]]
) -> Callable[P, AsyncIterator[T]]:
    """Each batch's read timed as one call, the last one finding none included."""

    async def timed(*args: P.args, **kwargs: P.kwargs) -> AsyncIterator[T]:
        batches = method(*args, **kwargs)
        while True:
            start = perf_counter()
            try:
                batch = await anext(batches)
            except StopAsyncIteration:
                return
            finally:
                meter.add(name, perf_counter() - start)
            yield batch

    return timed


def _timed_sync[**P, R](meter: Meter, name: str, method: Callable[P, R]) -> Callable[P, R]:
    def timed(*args: P.args, **kwargs: P.kwargs) -> R:
        start = perf_counter()
        try:
            return method(*args, **kwargs)
        finally:
            meter.add(name, perf_counter() - start)

    return timed


def _measure(monkeypatch: pytest.MonkeyPatch, meter: Meter) -> None:
    patch = monkeypatch.setattr
    files = _timed_batches(
        meter, "CorpusService.document_files batches", CorpusService.document_files
    )
    patch(CorpusService, "document_files", files)
    for owner, name in (
        (CorpusService, "document_references"),
        (CorpusService, "open_document"),
        (DerivedRecordService, "without_records"),
        (SourceInputs, "freeze_documents"),
        (SourceInputs, "freeze"),
    ):
        patch(owner, name, _timed(meter, f"{owner.__name__}.{name}", getattr(owner, name)))
    opens = _timed_sync(meter, "Git repository opens", Pygit2VersionStoreProvider.open)
    patch(Pygit2VersionStoreProvider, "open", opens)


def _register(number: int) -> str:
    """A fictional entry: a head and one subentry, two for the first 20,229, so the corpus
    holds RG's 92,925 subentries beside its 72,696 heads."""
    head = f"Fictional register {number}, Valdoria. " + "Invented clerk and invented see. " * 8
    subentries = 2 if number < SUBENTRIES - ENTRIES else 1
    return "\n".join(
        (head, *(f"{n}. Invented grant {number}.{n}, Valdoria." for n in range(1, subentries + 1)))
    )


async def _import_corpus(world: World) -> CollectionVersionRef:
    version = CollectionVersionRef.parse(str(world.bindings.corpus_version))
    size = -(-ENTRIES // IMPORTS)
    for part, first in enumerate(range(0, ENTRIES, size)):
        records = tuple(
            CorpusImportRecord(key=f"fictional-{n:06}", text=_register(n))
            for n in range(first, min(first + size, ENTRIES))
        )
        imported = await world.content.corpora.import_documents(
            corpus_id=version.collection_id,
            request=CorpusImportRequest(
                records=records,
                mode=ImportMode.REPLACE_ALL if part == 0 else ImportMode.UPSERT,
                segmentation=REGISTER_SEGMENTATION if part == 0 else None,
            ),
            expected_version=version.commit,
            actor=world.host,
        )
        version = imported.version
    return version


async def _served(sources: SourceInputs, frozen: FrozenScope) -> list[str]:
    """Every document file in contents pages of 128, as the file sets serve them, and the
    heads and subentries the SDK reads from them."""
    units = await sources.frozen_units(frozen)
    start = perf_counter()
    texts: list[str] = []
    for first in range(0, len(units), PAGE_FILES):
        texts.extend(await sources.unit_texts(frozen, units[first : first + PAGE_FILES]))
    served = perf_counter() - start
    size = sum(len(text.encode("utf-8")) for text in texts)
    start = perf_counter()
    counted = Counter(
        segment.segment_type
        for text in texts
        for document in (parse_document(text.encode("utf-8")),)
        for path in segment_paths(document.root_segment)
        if (segment := document.root_segment.descendant(path)) is not None
        and segment.segment_type in SEGMENTS
    )
    read = perf_counter() - start
    return [
        f"served: {len(texts)} document files, {size / 1e6:.1f} MB, in "
        f"{-(-len(units) // PAGE_FILES)} pages, {served:.2f} s",
        f"read by the SDK's rule: {counted['head']} heads and {counted['subentry']} "
        f"subentries, {sum(counted.values())} units, {read:.2f} s",
    ]


def _report(record_property: Callable[[str, object], None], lines: list[str]) -> None:
    for number, line in enumerate(lines):
        record_property(f"f162-{number:02}", line)
    results = os.environ.get("FLEET_OUT")
    if results:
        (Path(results) / "f162-benchmark.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


async def test_a_run_to_the_corpus_step_over_rgs_size(
    processes_world: World,
    monkeypatch: pytest.MonkeyPatch,
    record_property: Callable[[str, object], None],
) -> None:
    began = perf_counter()
    world = processes_world
    corpus = await _import_corpus(world)
    imported = perf_counter() - began
    proposal = Proposal(world)
    tool = await proposal.add(expand_tool())
    step = await proposal.add(tool_step(tool, inputs={"units": UNITS}))
    pipeline = await proposal.add(workflow([use("expand", step, start="on_request")]))
    version = await proposal.merge()
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Embed a fictional corpus of RG's size",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(
            update={"content_version": str(version), "corpus_version": str(corpus), "subject": None}
        ),
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )
    thread_id = loaded.thread.thread_id
    meter = Meter()
    lines = [f"corpus: {ENTRIES} entries in {IMPORTS} imports, {imported:.1f} s"]
    async with connected(world, features=[TOOL_RUNS_V2_FEATURE]) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await world.threads.wakes.settled()
        view = (await world.threads.runner.load(thread_id)).view
        _measure(monkeypatch, meter)
        budget = TEST_SECONDS - (perf_counter() - began)
        start = perf_counter()
        try:
            async with asyncio.timeout(budget):
                await world.threads.hosting.workflow_action(
                    thread_id,
                    event=WorkflowEventKind.RUN_TO,
                    step_key="expand",
                    expected_last_entry=view.last_number,
                    actor=world.host,
                )
                lines.append(f"run-to request answered after {perf_counter() - start:.3f} s")
                await socket.wait_for("turn.start", within=budget - (perf_counter() - start))
                lines.append(f"turn.start at the connector after {perf_counter() - start:.2f} s")
        except TimeoutError:
            lines.append(f"no answer and no turn.start within {budget:.0f} s")
        lines.extend(meter.lines())
        monkeypatch.undo()
    requested = [
        entry.payload
        for entry in (await world.threads.runner.load(thread_id)).path
        if isinstance(entry.payload, ToolTurnRequestedPayload)
    ]
    for payload in requested:
        frozen = FrozenScope.model_validate(payload.run.inputs["units"].value)
        lines.append(f"frozen: {frozen.unit_count} units, the scope {frozen.scope}")
        lines.extend(await _served(world.threads.source_inputs, frozen))
    _report(record_property, lines)
