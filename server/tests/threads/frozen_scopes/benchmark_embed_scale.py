"""F162 measured: a run to "Embed the corpus"'s first step over a corpus of RG's size.

Manual, not part of the suite (its file name is no `test_*.py`). Run it against a disposable
MongoDB on the fleet:

    just gate --tests tests/threads/frozen_scopes/benchmark_embed_scale.py

Each figure is a JUnit property in the gate's results (`.gate-outcomes.xml`) and a line of
`f162-benchmark.txt` in the fleet job's results (`$FLEET_OUT`). The corpus is fictional and
shaped like RG's (docs/demo/rg/README.md): 72,696 entries imported in 37 parts as
`seed-rg-full` does, four in five split into a head and one or two subentries. The step reads
the units the library's "Expand the corpus's abbreviations" reads: every head and subentry of
the entries without `corpus-vectors/1` records.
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
from dmw.content.corpus.tree_layout import DOCUMENTS_DIRECTORY
from dmw.content.public.corpus import CorpusImportRecord, CorpusImportRequest, ImportMode
from dmw.content.services.corpus.corpora import CorpusService
from dmw.content.services.corpus.derived_records import DerivedRecordService
from dmw.content.versioning.pygit2_store import Pygit2VersionStoreProvider
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
from dmw.threads.domain.workflow_event_entries import WorkflowEventKind
from dmw.threads.frozen_scopes.manifests import ManifestBuilder
from dmw.threads.frozen_scopes.resolution import ScopeResolver
from dmw.threads.frozen_scopes.service import SourceInputs
from tests.content.fictional_corpora import REGISTER_SEGMENTATION
from tests.threads.hub_support import connected
from tests.threads.process_support import TOOL_RUNS, Proposal, expand_tool, tool_step, use, workflow

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable, Coroutine

    from pydantic import JsonValue

    from dmw.content.domain.documents import CorpusDocument
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

ENTRIES: Final = 72_696
IMPORTS: Final = 37
TEST_SECONDS: Final = 840.0
"""Below the gate's 900 s per-test fault timeout, so a slow request still reports."""
FILES_SECONDS: Final = 120.0
"""Kept for measuring the corpus as files after the request."""

UNITS: Final[JsonValue] = {
    "source": "selector",
    "selector": {
        "kind": "source_scope",
        "version": 1,
        "scope": {
            "union": [
                {
                    "segments": {
                        "type": segment_type,
                        "within": {
                            "without_records": {
                                "kind": "corpus-vectors/1",
                                "within": {"corpus": "bound"},
                            }
                        },
                    }
                }
                for segment_type in ("head", "subentry")
            ]
        },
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


def _timed_sync[**P, R](meter: Meter, name: str, method: Callable[P, R]) -> Callable[P, R]:
    def timed(*args: P.args, **kwargs: P.kwargs) -> R:
        start = perf_counter()
        try:
            return method(*args, **kwargs)
        finally:
            meter.add(name, perf_counter() - start)

    return timed


def _timed_walk[**P, T](
    meter: Meter, name: str, method: Callable[P, AsyncIterator[T]]
) -> Callable[P, AsyncIterator[T]]:
    async def timed(*args: P.args, **kwargs: P.kwargs) -> AsyncIterator[T]:
        documents = method(*args, **kwargs)
        while True:
            start = perf_counter()
            try:
                document = await anext(documents)
            except StopAsyncIteration:
                return
            meter.add(name, perf_counter() - start)
            yield document

    return timed


def _measure(monkeypatch: pytest.MonkeyPatch, meter: Meter) -> None:
    patch = monkeypatch.setattr
    patch(
        CorpusService,
        "open_document",
        _timed(meter, "B open_document", CorpusService.open_document),
    )
    walk = _timed_walk(meter, "B iter_documents: one document", CorpusService.iter_documents)
    patch(CorpusService, "iter_documents", walk)
    without = _timed(meter, "B without_records", DerivedRecordService.without_records)
    patch(DerivedRecordService, "without_records", without)
    opens = _timed_sync(meter, "Git repository opens", Pygit2VersionStoreProvider.open)
    patch(Pygit2VersionStoreProvider, "open", opens)
    for name in ("_documents", "_without_records", "_segments"):
        patch(ScopeResolver, name, _timed(meter, f"resolve {name}", getattr(ScopeResolver, name)))
    for name in ("add", "combine", "keep", "publish"):
        patch(
            ManifestBuilder,
            name,
            _timed_sync(meter, f"manifest {name}", getattr(ManifestBuilder, name)),
        )
    patch(SourceInputs, "freeze", _timed(meter, "freeze", SourceInputs.freeze))


def _register(number: int) -> str:
    """A fictional entry: four in five a head and one or two numbered subentries."""
    head = f"Fictional register {number}, Valdoria. " + "Invented clerk and invented see. " * 8
    match number % 5:
        case 0:
            return head
        case 4:
            return f"{head}\n1. Invented grant {number}."
        case _:
            return f"{head}\n1. Invented grant {number}.\n2. Invented letter {number}, Valdoria."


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


def _units_of(document: CorpusDocument) -> int:
    """The heads and subentries a tool reads from one document, each as its text."""
    count = 0
    segments = list(document.root_segment.children)
    while segments:
        segment = segments.pop()
        if segment.segment_type in {"head", "subentry"}:
            document.text_of(segment).encode("utf-8")
            count += 1
        segments.extend(segment.children)
    return count


async def _corpus_as_files(world: World, corpus: CollectionVersionRef) -> list[str]:
    """The same input as the corpus version's document files: listed from its tree and one
    records query, each file read once from one opened repository, and turned into the heads
    and subentries a tool reads (the reader's work on the PC, timed here)."""
    context = world.content.corpora._context  # noqa: SLF001 - one opened store, as files are read
    prefix = f"{DOCUMENTS_DIRECTORY.text}/"
    start = perf_counter()
    entries = await asyncio.to_thread(
        lambda: [
            entry
            for entry in context.open_store(corpus.collection_id).iter_tree_entries(corpus.commit)
            if entry.path.startswith(prefix)
        ]
    )
    listed = perf_counter() - start
    start = perf_counter()
    references = await world.content.corpora.document_references(corpus)
    referenced = perf_counter() - start
    start = perf_counter()
    missing = await world.content.corpora.derived_records.without_records(
        corpus.collection_id, "corpus-vectors/1", references
    )
    filtered = perf_counter() - start

    def read_all() -> tuple[int, int, float, float]:
        store = context.open_store(corpus.collection_id)
        size = units = 0
        reading = parsing = 0.0
        for entry in entries:
            began = perf_counter()
            data = store.read_blob(entry.object_id)
            reading += perf_counter() - began
            assert data is not None
            size += len(data)
            began = perf_counter()
            units += _units_of(parse_document(data))
            parsing += perf_counter() - began
        return size, units, reading, parsing

    size, units, reading, parsing = await asyncio.to_thread(read_all)
    megabytes = sum(entry.size for entry in entries) / 1e6
    return [
        f"files: {len(entries)} document files listed from the tree with sizes, "
        f"{megabytes:.1f} MB, in {listed:.2f} s",
        f"files: {len(references)} document references from the tree in {referenced:.2f} s",
        f"files: {len(missing)} without corpus-vectors/1 records, one query, {filtered:.2f} s",
        f"files: every document read once, {size / 1e6:.1f} MB, {reading:.2f} s",
        f"files: {units} heads and subentries from the documents in {parsing:.2f} s",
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
    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        view = (await world.threads.runner.load(thread_id)).view
        _measure(monkeypatch, meter)
        budget = TEST_SECONDS - FILES_SECONDS - (perf_counter() - began)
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
                lines.append(f"run-to request answered after {perf_counter() - start:.2f} s")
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
        units = payload.run.inputs["units"].value
        count = units.get("unit_count") if isinstance(units, dict) else None
        lines.append(f"frozen units: {count}")
    lines.extend(await _corpus_as_files(world, corpus))
    _report(record_property, lines)
