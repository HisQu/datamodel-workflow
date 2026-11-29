"""Batch built-ins over a real in-process server and fictional source documents."""

from __future__ import annotations

from hashlib import sha256
from typing import TYPE_CHECKING, Final
from unittest.mock import AsyncMock, Mock

import pytest
from pydantic import ValidationError

from dmw.content.public.corpus import (
    CorpusDocument,
    CorpusImportRecord,
    CorpusImportRequest,
    DocumentVersion,
    ImportMode,
    Segment,
)
from dmw.content.public.process import (
    AboxBatchContent,
    ArtifactContent,
    BatchPlanContent,
    ValueKind,
)
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import TurnId, generate_uuid7
from dmw.kernel.json_forms import readable_json_bytes
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.domain.entries import SYSTEM_AUTHOR, ThreadEntry
from dmw.threads.domain.lifecycles import TurnState
from dmw.threads.domain.tool_turn_entries import ToolTurnFinishedPayload, ToolTurnRequestedPayload
from dmw.threads.domain.turn_entries import (
    InstanceDataSet,
    StepOutputPayload,
    ToolValueOutput,
    TurnFinishedPayload,
)
from dmw.threads.persistence.entries import stored_entry
from dmw.threads.persistence.turns import StoredTurn
from dmw.threads.preparation.step_catalogue.batch_catalogue import ASSEMBLE_VITA, PLAN_BATCHES
from dmw.threads.preparation.step_catalogue.catalogue import ThreadsStepCatalogue
from dmw.threads.protocol.tool_turns import ToolValue
from dmw.threads.services.tool_turns.batch_tools import BatchTools
from dmw.threads.services.turns.turn_results import EMPTY_USAGE
from tests.content.fictional_corpora import REGISTER_SEGMENTATION
from tests.content.process.item_checks import support
from tests.threads.hub_support import connected
from tests.threads.process_support import TOOL_RUNS, Proposal, tool_step, use, workflow
from tests.threads.services.tool_turns.test_tool_turns import _entries, _start
from tests.threads.tool_turn_log import built_in_tool_request
from tests.threads.waiting import wait_for_item

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.threads import LoadedThread
    from tests.threads.support import World


def test_batch_tools_are_library_independent() -> None:
    catalogue = ThreadsStepCatalogue()
    for reference in (PLAN_BATCHES, ASSEMBLE_VITA):
        assert catalogue.builtin_tool(reference) is not None
    step = support.tool_step(tool=str(PLAN_BATCHES), parameters={"batch_size": 2})
    assert support.paths(support.step(step)) == set()
    bad = support.tool_step(tool=str(PLAN_BATCHES), parameters={"batch_size": 0})
    assert support.paths(support.step(bad))
    assembly = support.tool_step(
        tool=str(ASSEMBLE_VITA),
        inputs={
            "plan": {"source": "input", "input": "plan"},
            "outputs": {"source": "input", "input": "outputs"},
        },
        input_slots={
            "plan": {"accepts": ["item"], "required": True},
            "outputs": {"accepts": ["item_refs"], "required": True},
        },
        parameters={"vita": "0192f0c1-0000-7000-8000-000000000001@" + "a" * 40},
    )
    assert support.paths(support.step(assembly)) == set()


@pytest.mark.asyncio
async def test_batch_adapter_preserves_the_stored_canonical_artifact() -> None:
    # Spec: QL-7 / T1-10: preserve stored readable_json_bytes and the canonical plan digest.
    ref = "0192f0c1-0000-7000-8000-000000000001@" + "a" * 40
    budget: dict[str, JsonValue] = {
        "context_tokens": 10,
        "prefix_tokens": 1,
        "output_tokens": 2,
        "earlier_context_tokens": 3,
        "batch_size": 1,
    }
    digest = "sha256-jcs:9a14d4f1c3feabc5f31a68dd3c86c70d1993189a5fceeb6efcc98af5061269c0"
    turn_id = TurnId.parse(ref.partition("@")[0])
    base = built_in_tool_request(turn_id, step_key=None, based_on_entry=1)
    scope: JsonValue = {
        "scope": {},
        "scope_digest": "sha256:" + "b" * 64,
        "unit_count": 1,
        "content_version": ref,
        "corpus_version": None,
    }
    inputs = {"units": ToolValue(kind=ValueKind.TEXT_UNITS, value=scope, digest=digest)}
    run = base.run.model_copy(update={"parameters": budget, "inputs": inputs})
    versions = base.versions_used.model_copy(update={"content_version": ref})
    request = base.model_copy(update={"run": run, "versions_used": versions})
    segments = (Segment("head", None, 0, 4, ()), Segment("subentry", 1, 4, 8, ()))
    root = Segment("entry", None, 0, 8, segments)
    document = CorpusDocument(VersionRef.parse(ref).item_id, "fictional", {}, "HeadText", root)
    content = Mock()
    content.corpora.open_document = AsyncMock(
        return_value=DocumentVersion(VersionRef.parse(ref), document)
    )
    sources = Mock(page=AsyncMock(return_value=Mock(units=[Mock(kind="document", unit=ref)])))
    tools = BatchTools(content, Mock(), sources)
    output = (await tools.run(PLAN_BATCHES, Mock(), request))["plan"]
    assert sha256(readable_json_bytes(output.value)).hexdigest() == (
        "cd2c5d200ed2cb183fa1855b435a49a5f7bf99136847f32975c98980786e1fb7"
    )
    plan = BatchPlanContent.model_validate(_content(output))
    assert plan.plan_digest == digest
    assert all(v.head_role == "context" for u in plan.units for v in u.vitae)
    assert (plan.planner, plan.estimator) == ("plan_batches@1", "chars_div_4@1")
    assert (plan.scope_digest, plan.model) == ("sha256:" + "b" * 64, ref)
    assert plan.corpus_version is plan.workflow is None


async def _plan(
    world: World, *, records: tuple[CorpusImportRecord, ...] | None = None
) -> tuple[LoadedThread, ToolTurnRequestedPayload, ToolValue]:
    old = CollectionVersionRef.parse(str(world.bindings.corpus_version))
    imported = await world.content.corpora.import_documents(
        corpus_id=old.collection_id,
        request=CorpusImportRequest(
            records=records
            or (
                CorpusImportRecord(
                    key="long",
                    text="Invented head.\n" + "\n".join(f"{n}. " + "x" * 240 for n in range(1, 5)),
                ),
                CorpusImportRecord(key="short-a", text="Invented A.\n1. A short petition."),
                CorpusImportRecord(key="short-b", text="Invented B.\n1. Another petition."),
            ),
            mode=ImportMode.REPLACE_ALL,
            segmentation=REGISTER_SEGMENTATION,
        ),
        expected_version=old.commit,
        actor=world.host,
    )
    world.bindings = world.bindings.model_copy(
        update={"corpus_version": str(imported.version), "subject": None}
    )
    proposal = Proposal(world)
    step = await proposal.add(
        tool_step(
            str(PLAN_BATCHES),
            inputs={
                "units": {
                    "source": "selector",
                    "selector": {
                        "kind": "source_scope",
                        "version": 1,
                        "scope": {"corpus": "bound"},
                    },
                }
            },
            parameters={
                "context_tokens": 180,
                "output_tokens": 20,
                "earlier_context_tokens": 10,
                "batch_size": 2,
            },
        )
    )
    pipeline = await proposal.add(workflow([use("plan", step)]))
    loaded = await _start(world, pipeline, await proposal.merge())
    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await wait_for_item(
            lambda: _entries(world, loaded),
            lambda e: isinstance(e.payload, ToolTurnFinishedPayload),
            "the built-in tool run to finish",
        )
        assert not socket.of_type("turn.start"), "built-ins never reach the connector"
    entries = await _entries(world, loaded)
    finished = next(e.payload for e in entries if isinstance(e.payload, ToolTurnFinishedPayload))
    assert finished.problem is None
    request = next(e.payload for e in entries if isinstance(e.payload, ToolTurnRequestedPayload))
    output = next(e.payload.output for e in entries if isinstance(e.payload, StepOutputPayload))
    assert isinstance(output, ToolValueOutput)
    assert finished.provider_contact.value == "none"
    return (
        loaded,
        request,
        ToolValue(kind=output.value_kind, value=output.value, digest=output.digest),
    )


def _content(value: ToolValue) -> dict[str, JsonValue]:
    assert isinstance(value.value, dict)
    artifact = ArtifactContent.model_validate(value.value["content"])
    assert isinstance(artifact.content, dict)
    return artifact.content


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_real_builtin_plans_splits_groups_and_rejects_invalid_artifacts(
    processes_world: World,
) -> None:
    world = processes_world
    loaded, request, output = await _plan(world)
    plan = BatchPlanContent.model_validate(_content(output))
    assert plan.corpus_version == processes_world.bindings.corpus_version
    assert len(plan.sources) == 3
    assert len(plan.units) == 3
    assert plan.units[1].depends_on == ("u1",)
    assert len(plan.units[2].vitae) == 2
    tools = BatchTools(world.content, world.threads.storage, world.threads.source_inputs)
    repeated = await tools.run(PLAN_BATCHES, loaded.thread.thread_id, request)
    assert repeated["plan"].model_dump_json() == output.model_dump_json()
    tiny = request.run.model_copy(
        update={
            "parameters": {"context_tokens": 1, "output_tokens": 0},
        }
    )
    unplannable = await tools.run(
        PLAN_BATCHES, loaded.thread.thread_id, request.model_copy(update={"run": tiny})
    )
    rejected = BatchPlanContent.model_validate(_content(unplannable["plan"]))
    assert not rejected.units
    assert len(rejected.unplannable) == 3
    broken = plan.model_dump(mode="json")
    broken["units"][1]["vitae"][0]["regests"] = broken["units"][0]["vitae"][0]["regests"]
    with pytest.raises(ValidationError, match="exactly once"):
        ArtifactContent.model_validate(
            {
                "kind": "artifact",
                "name": "Invalid plan",
                "media_type": "application/json",
                "schema": "dmw-batch-plan/1",
                "derived_from": [],
                "content": broken,
            }
        )
    broken = plan.model_dump(mode="json")
    broken["units"][0]["depends_on"] = ["u2"]
    with pytest.raises(ValidationError, match="earlier units"):
        BatchPlanContent.model_validate(broken)


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_a_plan_capped_at_one_vita_refuses_a_larger_selection(
    processes_world: World,
) -> None:
    """Spec (E4; the Workflows lead's decision, 2 Nov 21:04: Extraction (new) reviews one
    vita per Run): a plan with `maximum_vitae` refuses a selection of more vitae before it
    plans, so no unit and no paid call of it ever runs. 0, the default, is no cap; a cap the
    selection fits plans as before."""
    world = processes_world
    loaded, request, output = await _plan(world)
    tools = BatchTools(world.content, world.threads.storage, world.threads.source_inputs)

    async def planned(maximum: int) -> dict[str, ToolValue]:
        run = request.run.model_copy(
            update={"parameters": {**request.run.parameters, "maximum_vitae": maximum}}
        )
        return await tools.run(
            PLAN_BATCHES, loaded.thread.thread_id, request.model_copy(update={"run": run})
        )

    with pytest.raises(DmwError) as refused:
        await planned(1)
    assert refused.value.code.identifier == "invalid_value"
    assert "at most 1 vita" in str(refused.value)
    assert "holds 3" in str(refused.value)
    fits = await planned(3)
    assert _content(fits["plan"])["units"] == _content(output)["units"]
    parameters = _content(output)["parameters"]
    assert isinstance(parameters, dict)
    assert "maximum_vitae" not in parameters, "no cap, no bytes"


async def _part(
    world: World, loaded: LoadedThread, plan: BatchPlanContent, number: int, *, final: bool = True
) -> str:
    thread = loaded.thread.thread_id
    turn_id = TurnId(generate_uuid7())
    vita = plan.sources[0]
    output = InstanceDataSet.model_validate(
        {
            "output_kind": "instance_data",
            "document": vita.vita,
            "model": plan.model,
            "statements": [
                {
                    "triples": ['<urn:dmw:entity:a> <https://example.invalid/p> "fictional" .'],
                    "evidence": [{"segment": vita.regests[0], "start": 0, "end": 1, "quote": "1"}],
                    "note": "",
                }
            ],
        }
    )
    payload = StepOutputPayload(
        kind="step_output", turn_id=str(turn_id), part="result", output=output
    )
    finished = TurnFinishedPayload.model_validate(
        {
            "kind": "turn_finished",
            "turn_id": str(turn_id),
            "request_entry": 1,
            "outcome": "completed",
            "stop_reason": "end_turn",
            "agent_messages": [],
            "local_tool_calls": [],
            "output_entry": number if final else number - 1,
            "usage": EMPTY_USAGE.model_dump(mode="json"),
            "agent": None,
            "session_use": None,
            "agent_compacted_context": False,
            "provider_contact": "none",
            "problem": None,
            "connector_id": None,
            "permission_profile": "fictional",
            "started_at": None,
            "finished_at": None,
            "redacted_patterns": [],
            "reported_by": "connector",
        }
    )
    for n, body in ((number, payload), (number + 1, finished)):
        entry = ThreadEntry(
            thread_id=str(thread),
            number=n,
            at=world.clock.now(),
            author=SYSTEM_AUTHOR,
            payload=body,
        )
        await world.threads.storage.entries.insert(
            stored_entry(
                entry,
                project_id=world.project_id,
                idempotency_key=None,
                search_text=None,
                turn_id=turn_id,
            )
        )
    await world.threads.storage.turns.insert(
        StoredTurn(
            turn_id=turn_id.value,
            thread_id=thread.value,
            project_id=world.project_id.value,
            request_entry=1,
            host=world.host.value,
            state=TurnState.COMPLETED,
            attempt=1,
            connector_id=None,
            session_key=None,
            session_mode=None,
            created_at=world.clock.now(),
            dispatched_at=None,
            accepted_at=None,
            finished_entry=number + 1,
            cancel_reason=None,
            updated_at=world.clock.now(),
        )
    )
    return f"{thread}#{number}"


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_assembly_resolves_final_outputs_and_stays_partial(processes_world: World) -> None:
    world = processes_world
    loaded, request, value = await _plan(world)
    plan = BatchPlanContent.model_validate(_content(value))
    tools = BatchTools(world.content, world.threads.storage, world.threads.source_inputs)
    ref1 = await _part(world, loaded, plan, 100)
    ref2 = await _part(world, loaded, plan, 102)
    draft = await _part(world, loaded, plan, 104, final=False)

    async def assemble(refs: list[JsonValue]) -> ToolValue:
        outputs = ToolValue(kind=ValueKind.ITEM_REFS, value=refs, digest="sha256-jcs:" + "0" * 64)
        run = request.run.model_copy(
            update={
                "inputs": {"plan": value, "outputs": outputs},
                "parameters": {"vita": plan.sources[0].vita},
            }
        )
        result = await tools.run(
            ASSEMBLE_VITA, loaded.thread.thread_id, request.model_copy(update={"run": run})
        )
        return result["assembly"]

    one: list[JsonValue] = [{"ref": ref1, "label": "u1", "score": 1}]
    partial = _content(await assemble(one))
    assert partial["complete"] is False
    assert partial["missing_units"] == ["u2"]
    both: list[JsonValue] = [*one, {"ref": ref2, "label": "u2", "score": 1}]
    complete = await assemble(both)
    content = _content(complete)
    assert content["complete"] is True
    assert content["membership"] == [[ref1, ref2]]
    assert "statements" not in content
    assert (await assemble(list(reversed(both)))).model_dump_json() == complete.model_dump_json()
    with pytest.raises(DmwError):
        await assemble([{"ref": draft, "label": "u1", "score": 1}])
    with pytest.raises(DmwError):
        await assemble([*one, {"ref": ref1, "label": "u2", "score": 1}])


def test_assembly_artifact_refuses_unlisted_membership() -> None:
    with pytest.raises(ValidationError, match="listed part outputs"):
        AboxBatchContent.model_validate(
            {
                "format": "dmw-abox-batch/1",
                "vita": "0192f0c1-0000-7000-8000-000000000001@" + "a" * 40,
                "plan_digest": "sha256-jcs:" + "a" * 64,
                "required_units": ["u1"],
                "part_outputs": [],
                "complete": False,
                "missing_units": ["u1"],
                "membership": [["0192f0c1-0000-7000-8000-000000000001#2"]],
                "digest": "sha256-jcs:" + "b" * 64,
                "assembly_tool": "assemble_vita_abox@1",
            }
        )


_PART: Final = "0192f0c1-0000-7000-8000-000000000001#2"
_OTHER_PART: Final = "0192f0c1-0000-7000-8000-000000000001#4"


@pytest.mark.parametrize(
    ("required", "parts", "missing"),
    [
        (["u1"], [], []),
        (["u1", "u2"], [], ["u2"]),
        (["u1"], [_PART, _OTHER_PART], []),
    ],
)
def test_assembly_artifact_names_one_part_for_each_unit_not_missing(
    required: list[str], parts: list[str], missing: list[str]
) -> None:
    """Spec (E4; Sol r3 U1 of the claim fix): a manifest lists one part output for each
    required unit that is not missing, so `complete` never stands for parts it lacks, and
    acceptance can pair each unit with its part."""
    with pytest.raises(ValidationError, match="one part output"):
        AboxBatchContent.model_validate(
            {
                "format": "dmw-abox-batch/1",
                "vita": "0192f0c1-0000-7000-8000-000000000001@" + "a" * 40,
                "plan_digest": "sha256-jcs:" + "a" * 64,
                "required_units": required,
                "part_outputs": parts,
                "complete": not missing,
                "missing_units": missing,
                "membership": [],
                "digest": "sha256-jcs:" + "b" * 64,
                "assembly_tool": "assemble_vita_abox@1",
            }
        )
