"""Fictional corpus scopes: freezing, paged bodies and turn authorization. A running tool run's
connector reads a scope as a file set (`tool_runs/2`); `test_tool_runs.py` reads the files."""

from __future__ import annotations

import asyncio
import hashlib
from typing import TYPE_CHECKING

import pytest
from pydantic import ValidationError

from dmw.content.public.corpus import CorpusImportRecord, CorpusImportRequest, ImportMode
from dmw.content.public.process import ArtifactContent, SourceScopeSelector
from dmw.content.public.project import FewShotExampleContent, OntologyModuleContent
from dmw.content.versioning.pygit2_store import Pygit2VersionStore
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ConnectorId, TurnId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads import TurnOutcome, TurnState
from dmw.threads.domain.tool_turn_entries import ToolTurnFinishedPayload, ToolTurnRequestedPayload
from dmw.threads.frozen_scopes.models import FrozenScope
from dmw.threads.frozen_scopes.service import SourceInputs
from dmw.threads.services.turns.turn_access import TurnAccess
from tests.support import at
from tests.threads.connector_hub.test_connector_hub import _turn_state
from tests.threads.hub_support import connected
from tests.threads.process_support import TOOL_RUNS, Proposal, expand_tool, tool_step, use, workflow
from tests.threads.tool_run_support import finish_run, input_value

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue

    from dmw.threads import LoadedThread
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


def selector(scope: JsonValue) -> SourceScopeSelector:
    return SourceScopeSelector.model_validate(
        {"kind": "source_scope", "version": 1, "scope": scope}
    )


def _no_complete_file_listing(*_args: object, **_kwargs: object) -> None:
    message = "Source enumeration must not materialize the whole Git file list."
    raise AssertionError(message)


async def test_three_thousand_units_freeze_and_page_at_exact_versions(
    processes_world: World,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    world = processes_world
    old = CollectionVersionRef.parse(str(world.bindings.corpus_version))
    records = tuple(
        CorpusImportRecord(
            key=f"fictional-{n:05}",
            text=f"Invented registry entry {n}. " + "Fictional prose. " * 12,
            metadata={"volume": str(n % 3)},
        )
        for n in range(3000)
    )
    imported = await world.content.corpora.import_documents(
        corpus_id=old.collection_id,
        request=CorpusImportRequest(
            records=records, mode=ImportMode.REPLACE_ALL, segmentation=None
        ),
        expected_version=old.commit,
        actor=world.host,
    )
    bindings = world.bindings.model_copy(
        update={"corpus_version": str(imported.version), "subject": None}
    )
    sources = world.threads.source_inputs
    with monkeypatch.context() as patch:
        patch.setattr(Pygit2VersionStore, "list_files", _no_complete_file_listing)
        frozen = await sources.freeze(selector({"corpus": "bound"}), bindings)
    assert frozen.unit_count == 3000
    assert len(frozen.model_dump_json().encode()) < 1024
    assert (
        await sources.freeze(selector({"corpus": "bound"}), bindings)
    ).scope_digest == frozen.scope_digest
    seen: set[str] = set()
    body_bytes = 0
    offset = 0
    pages = 0
    while True:
        page = await sources.page(frozen, offset=offset, limit=128)
        pages += 1
        assert page.unit_count == 3000
        assert len(page.units) <= 128
        assert not seen.intersection(unit.unit for unit in page.units)
        seen.update(unit.unit for unit in page.units)
        for unit in page.units:
            # Each body as the file sets read it, given again by its module at read time.
            body = (await sources.unit_text(frozen, unit)).encode()
            assert f"sha256:{hashlib.sha256(body).hexdigest()}" == unit.text_sha256
            body_bytes += len(body)
        if page.next_offset is None:
            break
        offset = page.next_offset
    assert len(seen) == 3000
    assert pages == 24
    assert body_bytes > 256 * 1024
    subset = await sources.freeze(selector({"metadata": {"volume": "1"}}), bindings)
    assert subset.unit_count == 1000
    changed = await world.content.corpora.import_documents(
        corpus_id=old.collection_id,
        request=CorpusImportRequest(
            records=(CorpusImportRecord(key="fictional-00000", text="Changed invented entry."),),
            mode=ImportMode.UPSERT,
            segmentation=None,
        ),
        expected_version=imported.version.commit,
        actor=world.host,
    )
    newer = bindings.model_copy(update={"corpus_version": str(changed.version)})
    assert (
        await sources.freeze(selector({"corpus": "bound"}), newer)
    ).scope_digest != frozen.scope_digest
    # The original manifest remains readable after the corpus advances.
    assert (await sources.page(frozen, offset=0, limit=128)).unit_count == 3000


async def test_limits_unknown_and_unbound_scopes(processes_world: World, tmp_path: Path) -> None:
    world = processes_world
    threads = world.threads
    sources = SourceInputs(
        world.content,
        threads.storage,
        access=TurnAccess(world.project_readers, threads.storage, threads.results),
        directory=tmp_path / "small-scopes",
        maximum_units=0,
    )
    with pytest.raises(DmwError) as limit:
        await sources.freeze(selector({"corpus": "bound"}), world.bindings)
    assert limit.value.code is ErrorCode.CONTENT_LIMIT_EXCEEDED
    assert list((tmp_path / "small-scopes").iterdir()) == []
    with pytest.raises(DmwError, match="bound corpus"):
        await world.threads.source_inputs.freeze(
            selector({"corpus": "bound"}),
            world.bindings.model_copy(update={"corpus_version": None, "subject": None}),
        )
    with pytest.raises(DmwError) as unknown:
        await world.threads.source_inputs.freeze(
            selector({"documents": ["unknown-fictional-key"]}), world.bindings
        )
    assert unknown.value.code is ErrorCode.RESOURCE_NOT_FOUND
    with pytest.raises(ValidationError):
        selector({"corpus": "unbound"})
    frozen = await world.threads.source_inputs.freeze(selector({"corpus": "bound"}), world.bindings)
    with pytest.raises(DmwError):
        await world.threads.source_inputs.page(frozen, offset=0, limit=129)


async def _scope_thread(world: World) -> LoadedThread:
    """A Thread whose one tool step reads the bound corpus as a frozen scope, `units`."""
    proposal = Proposal(world)
    tool = await proposal.add(expand_tool())
    step = await proposal.add(
        tool_step(
            tool,
            inputs={
                "units": {
                    "source": "selector",
                    "selector": selector({"corpus": "bound"}).model_dump(mode="json"),
                }
            },
        )
    )
    pipeline = await proposal.add(workflow([use("scope", step)]))
    version = await proposal.merge()
    return await world.threads.starts.start(
        project_id=world.project_id,
        title="Fictional corpus scope",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="scope-start",
    )


async def test_workflow_scope_is_recorded_and_only_its_running_connector_can_read(
    processes_world: World,
) -> None:
    world = processes_world
    loaded = await _scope_thread(world)
    sources = world.threads.source_inputs
    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        turn_id = TurnId.parse(str(at(start, "turn_id")))
        access = at(start, "file_read")
        grant = await world.upload_tokens.authenticate(str(at(access, "token")))
        assert grant is not None
        assert grant.turn_id == turn_id
        scope = await sources.allowed_input(turn_id, world.connector_id, "units")
        assert isinstance(scope, FrozenScope)
        assert scope.unit_count == 1
        assert FrozenScope.model_validate(input_value(start, "units")) == scope
        with pytest.raises(DmwError):
            await sources.allowed_input(turn_id, ConnectorId.generate(), "units")
        with pytest.raises(DmwError):
            await sources.allowed_input(turn_id, world.connector_id, "outside")
        entries = await world.threads.reads.entries(loaded.thread.thread_id, after=0, limit=200)
        recorded = next(
            entry.payload
            for entry in entries
            if isinstance(entry.payload, ToolTurnRequestedPayload)
        )
        assert recorded.run.inputs["units"].value == scope.model_dump(mode="json")
        assert recorded.versions_used.corpus_version == world.bindings.corpus_version
        await finish_run(socket, start, {"expanded": []})
        await asyncio.sleep(0.1)
        with pytest.raises(DmwError):
            await sources.allowed_input(turn_id, world.connector_id, "units")
        assert await world.upload_tokens.authenticate(str(at(access, "token"))) is None


async def test_a_source_read_after_the_hosts_access_ended_is_refused_and_ends_the_turn(
    processes_world: World,
) -> None:
    """SOT-01b: the token issued at the send no longer reads once its host may not; while the
    project is deleted (where A denies every read too), the turn is held instead (F121)."""
    world = processes_world
    loaded = await _scope_thread(world)
    sources = world.threads.source_inputs
    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        turn_id = TurnId.parse(str(at(start, "turn_id")))
        await sources.allowed_input(turn_id, world.connector_id, "units")  # a reader reads
        world.project_readers.ended.add(world.host)
        world.removed_projects.removed.add(world.project_id)
        with pytest.raises(DmwError) as held:
            await sources.allowed_input(turn_id, world.connector_id, "units")
        assert held.value.code is ErrorCode.RESOURCE_NOT_FOUND
        assert await _turn_state(world.threads, str(turn_id)) is TurnState.DISPATCHED, "held"
        world.removed_projects.removed.clear()  # restored; the host still may not read
        with pytest.raises(DmwError) as refused:
            await sources.allowed_input(turn_id, world.connector_id, "units")
        await socket.wait_for("turn.cancel")  # it may run on at the connector
    assert refused.value.code is ErrorCode.PERMISSION_DENIED
    assert refused.value.details == {"reason": "project_access_ended"}
    token = str(at(start, "file_read", "token"))
    assert await world.upload_tokens.authenticate(token) is None, "its token is revoked"
    entries = await world.threads.reads.entries(loaded.thread.thread_id, after=0, limit=200)
    (finished,) = (e.payload for e in entries if isinstance(e.payload, ToolTurnFinishedPayload))
    assert finished.outcome is TurnOutcome.FAILED
    assert finished.problem is not None
    assert finished.problem.details == {"reason": "project_access_ended"}
    still_running = [{"turn_id": str(turn_id), "state": "running"}]
    async with connected(world, running_turns=still_running) as again:
        await again.wait_for("turn.cancel")  # and after a reconnect


async def test_composable_segments_items_and_terms(processes_world: World) -> None:
    world = processes_world
    sources = world.threads.source_inputs
    first = str(world.document)
    segments: JsonValue = {"segments": {"type": "subentry", "within": {"documents": [first]}}}
    frozen = await sources.freeze(selector(segments), world.bindings)
    assert frozen.unit_count == 2
    chosen: JsonValue = {"segment_refs": [f"{first}#subentry.1"]}
    kept = await sources.freeze(selector({"except": [segments, chosen]}), world.bindings)
    assert kept.unit_count == 1
    assert (await sources.page(kept, offset=0, limit=128)).units[0].unit.endswith("#subentry.2")
    combined = await sources.freeze(
        selector({"union": [chosen, {"intersection": [segments, chosen]}]}), world.bindings
    )
    assert combined.unit_count == 1
    nested = await sources.freeze(
        selector({"segments": {"type": "subentry", "within": chosen}}), world.bindings
    )
    assert nested.unit_count == 1
    proposal = Proposal(world)
    for number in range(25):
        await proposal.add(
            FewShotExampleContent(
                kind="few_shot_example",
                name=f"Invented {number}",
                input_text=f"Fictional example {number}.",
                source=None,
                output_turtle="<urn:fictional:a> <urn:fictional:b> <urn:fictional:c> .",
                notes="",
                tags=("fictional",),
            )
        )
    await proposal.add(
        OntologyModuleContent(
            kind="ontology_module",
            name="Fictional terms",
            turtle="@prefix owl: <http://www.w3.org/2002/07/owl#> . "
            "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . "
            '<urn:fictional:Lantern> a owl:Class ; rdfs:label "Lantern" .',
        )
    )
    version = await proposal.merge()
    bindings = world.bindings.model_copy(update={"content_version": str(version)})
    items = await sources.freeze(
        selector({"items": {"kind": "few_shot_example", "filter": {"tags": ["fictional"]}}}),
        bindings,
    )
    assert items.unit_count == 25  # candidate sets have no few-shot display cap
    terms = await sources.freeze(
        selector({"terms": {"term_kinds": ["class"], "modules": []}}), bindings
    )
    page = await sources.page(terms, offset=0, limit=128)
    assert terms.unit_count == 1
    assert (await sources.unit_text(terms, page.units[0])).startswith("Lantern")


_TAXONOMY = (
    "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
    "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
    '<urn:fictional:Scribe> a owl:Class ; rdfs:label "Scribe"@en .\n'
)


def _artifact(name: str, schema: str, content: JsonValue) -> ArtifactContent:
    return ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": name,
            "description": f"The fictional {name.lower()}.",
            "media_type": "text/markdown" if schema == "markdown" else "application/json",
            "schema": schema,
            "derived_from": [],
            "content": content,
        }
    )


# Larger than one source unit (1 MiB), as Sol's r1 witness was.
_LARGE_TAXONOMY = _TAXONOMY + "".join(
    f'<urn:fictional:Office{number}> a owl:Class ; rdfs:label "Office {number}"@en .\n'
    for number in range(20_000)
)


@pytest.mark.parametrize("turtle", [_TAXONOMY, _LARGE_TAXONOMY], ids=["one part", "several parts"])
async def test_bound_reference_vocabularies_go_by_reference_as_their_turtle(
    processes_world: World, turtle: str
) -> None:
    # TR-B1b-01: a tool gets each bound vocabulary's Turtle through the connector's paged,
    # digest-checked reads, so the host's PC needs no copy and no workspace. A vocabulary
    # larger than a unit goes as ordered parts, which join back to its Turtle.
    world = processes_world
    proposal = Proposal(world)
    taxonomy = await proposal.add(
        _artifact("Fictional taxonomy", "markdown", f"# Taxonomy\n\n```turtle\n{turtle}```\n")
    )
    descriptor = await proposal.add(
        _artifact(
            "Reference vocabularies",
            "dmw-reference-vocabularies/1",
            {"vocabularies": [{"name": "Taxonomy", "artifact": taxonomy.split("@")[0]}]},
        )
    )
    await proposal.add(
        _artifact(
            "Bindings",
            "dmw-bindings/1",
            {"module": "project", "roles": {"reference_vocabularies": descriptor.split("@")[0]}},
        )
    )
    version = await proposal.merge()
    bindings = world.bindings.model_copy(update={"content_version": str(version)})
    sources = world.threads.source_inputs

    frozen, read = await sources.freeze_vocabularies(bindings)

    assert read == (taxonomy,)
    assert frozen.scope == {"kind": "reference_vocabularies"}
    page = await sources.page(frozen, offset=0, limit=128)
    units = [unit.unit for unit in page.units]
    assert units == [f"{taxonomy}#part-{number:04d}" for number in range(1, len(units) + 1)]
    assert {unit.kind for unit in page.units} == {"item"}
    assert (len(units) > 1) == (turtle is _LARGE_TAXONOMY)
    texts = []
    for unit in page.units:
        text = await sources.unit_text(frozen, unit)
        assert f"sha256:{hashlib.sha256(text.encode()).hexdigest()}" == unit.text_sha256
        texts.append(text)
    assert "".join(texts) == turtle
