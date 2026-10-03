"""Recorded comparisons preserve exact sources, missing usage and human decisions."""

import json

import pytest
import pytest_asyncio

from scripts import compare_recorded_runs as comparison
from datamodel_workflow.core.completion import Usage
from datamodel_workflow.core.context import DatamodelSnapshotRef
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.core.limits import RunLimits
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.text_references import (
    document_reference,
    segment_reference,
)
from datamodel_workflow.generation.prompts import PromptSource
from datamodel_workflow.datamodel.design.proposals import CQProposal
from datamodel_workflow.pipeline.context import prepare
from datamodel_workflow.pipeline.models import (
    Checkpoint,
    Recipe,
    RecipeStep,
    RecordedRun,
)
from datamodel_workflow.steps.kinds.human import AcceptedRecord, Decision
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import HumanInput


@pytest_asyncio.fixture
async def recording():
    document = document_reference(
        project_id="p", corpus_id="c", document_id="doc", revision="v1", text="Alice"
    )
    source = SourceDocument(
        source_id="s",
        document=document,
        text="Alice",
        segments=(
            segment_reference(
                document=document, segment_id="header", text="Alice", start=0, end=5
            ),
        ),
    )
    target = REGISTRY.codec("cqs").encode(
        "prior",
        CQProposal.model_validate_json(
            '{"questions":[{"id":"q","question":"Who is named?","rationale":"Source"}]}'
        ),
        StageReport(valid=True),
    )
    recipe = Recipe(
        id="review_record",
        source=PromptSource(
            repository="test/model",
            commit_sha="a" * 40,
            path="recipe.yaml",
            scope="default",
        ),
        external_inputs={"target": "cqs"},
        steps=(
            RecipeStep(
                id="inspect", kind="review", inputs={"target": "external.target"}
            ),
            RecipeStep(
                id="save",
                kind="accept",
                inputs={"target": "external.target", "review": "inspect"},
            ),
        ),
    )
    prepared = await prepare(
        recipe,
        (source,),
        {"external.target": target},
        None,
        ThreadScope(project_id="p", owner_id="owner"),
        DatamodelSnapshotRef(commit_sha="a" * 40, closure_sha256="b" * 64),
        None,
        RunLimits(),
        {},
        registry=REGISTRY,
    )
    values = (
        Decision(
            target=target.reference,
            decision="accept",
            actor_id="owner",
            reason="Reviewed",
        ),
        AcceptedRecord(target=target.reference, actor_id="owner", operation_id="op"),
    )
    checkpoints = tuple(
        Checkpoint(
            run_id=prepared.run_id,
            input_sha256=prepared.input_sha256,
            ordinal=ordinal,
            step_id=step.id,
            result=REGISTRY.codec(kind).encode(step.id, value, StageReport(valid=True)),
            report=StageReport(valid=True),
            actor_id="owner",
            actor_mode="person",
            action=HumanInput(
                step_id=step.id, actor_id="owner", reason="Reviewed", payload={}
            ),
            created_at="2026-10-02T10:00:00Z",
            calls_used=0,
            estimated_tokens_used=0,
            elapsed_seconds=0,
        )
        for ordinal, (step, kind, value) in enumerate(
            zip(prepared.steps, ("decision", "accepted"), values, strict=True)
        )
    )
    return RecordedRun(prepared=prepared, checkpoints=checkpoints)


def run_set(*runs):
    return runs


def test_cumulative_counters_and_unknown_reported_tokens(recording):
    first, second = recording.checkpoints
    recorded = recording.model_copy(
        update={
            "checkpoints": (
                first.model_copy(
                    update={
                        "calls_used": 2,
                        "estimated_tokens_used": 100,
                        "usage_by_call": (
                            Usage(input_tokens=10, output_tokens=2),
                            Usage(input_tokens=None, output_tokens=3),
                        ),
                    }
                ),
                second.model_copy(
                    update={
                        "calls_used": 3,
                        "estimated_tokens_used": 150,
                        "usage_by_call": (Usage(input_tokens=7, output_tokens=4),),
                    }
                ),
            )
        }
    )
    summary = comparison.summarize(recorded)
    assert (summary["provider_calls"], summary["estimated_tokens"]) == (3, 150)
    assert summary["usage_scope"] == "recorded_checkpoints"
    assert summary["reported_tokens"]["input_tokens"] == {
        "total": None,
        "known_subtotal": 17,
        "unknown_calls": 1,
    }
    assert summary["reported_tokens"]["output_tokens"]["total"] == 9
    assert [check["provider_calls"] for check in summary["checks"]] == [2, 1]
    assert summary["reported_tokens"]["cached_input_tokens"]["total"] is None


def test_no_checkpoint_and_unreported_calls_remain_unknown(recording):
    empty = comparison.summarize(recording.model_copy(update={"checkpoints": ()}))
    assert empty["provider_calls"] is None and empty["estimated_tokens"] is None
    assert empty["reported_tokens"]["input_tokens"]["total"] is None
    missing = recording.model_copy(
        update={
            "checkpoints": (
                recording.checkpoints[0].model_copy(update={"calls_used": 1}),
            )
        }
    )
    assert (
        comparison.summarize(missing)["reported_tokens"]["output_tokens"]["total"]
        is None
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("revision,text", [("v2", "Alice"), ("v1", "Bobby")])
async def test_exact_pairing_shared_run_attribution_and_duplicate_rejection(
    recording, revision, text
):
    paired = comparison.compare(run_set(recording), run_set(recording))["pairs"]
    assert len(paired) == 1 and paired[0]["paired"]
    source = recording.prepared.documents[0]
    changed = document_reference(
        project_id="p", corpus_id="c", document_id="doc", revision=revision, text=text
    )
    other_source = source.model_copy(
        update={
            "document": changed,
            "text": text,
            "segments": tuple(
                segment.model_copy(update={"document": changed})
                for segment in source.segments
            ),
        }
    )
    original = recording.prepared
    prepared = await prepare(
        original.recipe,
        (other_source,),
        original.bound_inputs,
        None,
        original.scope,
        original.snapshot,
        original.selection,
        original.limits,
        {},
        registry=REGISTRY,
    )
    other = RecordedRun(prepared=prepared, checkpoints=())
    assert len(comparison.compare(run_set(recording), run_set(other))["pairs"]) == 2
    with pytest.raises(InvalidRequest, match="one attempt"):
        comparison.compare(run_set(recording, recording), run_set())
    multi = recording.model_copy(
        update={
            "prepared": recording.prepared.model_copy(
                update={"documents": (source, other_source)}
            )
        }
    )
    assert comparison.summarize(multi)["metric_scope"] == "shared_run"


def test_outcomes_are_typed_receipts_and_checks_never_research_grades(recording):
    summary = comparison.summarize(recording)
    assert [outcome["type"] for outcome in summary["outcomes"]] == [
        "decision",
        "acceptance",
    ]
    assert summary["outcomes"][0]["record"]["decision"] == "accept"
    assert summary["outcomes"][1]["record"]["operation_id"] == "op"
    reviewed = comparison.summarize(
        recording.model_copy(update={"checkpoints": recording.checkpoints[:1]})
    )
    assert [outcome["type"] for outcome in reviewed["outcomes"]] == ["decision"]
    assert summary["research_grade"] is None


def test_corrupt_preparation_checkpoint_and_result_are_rejected(recording):
    for changed in ({"run_id": "wrong"}, {"ordinal": 1}, {"input_sha256": "wrong"}):
        bad = recording.model_copy(
            update={
                "checkpoints": (recording.checkpoints[0].model_copy(update=changed),)
            }
        )
        with pytest.raises(IntegrityViolation):
            comparison.compare(run_set(bad), run_set())
    bad = recording.model_copy(
        update={
            "prepared": recording.prepared.model_copy(update={"input_sha256": "bad"})
        }
    )
    with pytest.raises(IntegrityViolation):
        comparison.compare(run_set(bad), run_set())
    checkpoint = recording.checkpoints[0]
    tampered = checkpoint.result.model_copy(update={"payload": {}})
    bad = recording.model_copy(
        update={"checkpoints": (checkpoint.model_copy(update={"result": tampered}),)}
    )
    with pytest.raises(IntegrityViolation):
        comparison.compare(run_set(bad), run_set())
    failed = recording.model_copy(
        update={
            "checkpoints": (
                checkpoint.model_copy(
                    update={"result": None, "report": StageReport(valid=False)}
                ),
            )
        }
    )
    summary = comparison.compare(run_set(failed), run_set())["pairs"][0]["baseline"]
    assert summary["checks"][0]["valid"] is False and summary["outcomes"] == []


def test_cli_reads_canonical_recording_files_and_directories_offline(
    recording, tmp_path, capsys
):
    path = tmp_path / "recordings.json"
    path.write_text(recording.model_dump_json(), encoding="utf-8")
    assert comparison.main([str(path), str(path)]) == 0
    assert json.loads(capsys.readouterr().out)["pairs"][0]["paired"]
    assert comparison.main([str(tmp_path), str(path)]) == 0
    assert json.loads(capsys.readouterr().out)["pairs"][0]["paired"]
    path.write_text("{}", encoding="utf-8")
    assert comparison.main([str(path), str(path)]) == 1
    assert (
        json.loads(capsys.readouterr().out)["error"] == "comparison.invalid_recording"
    )
