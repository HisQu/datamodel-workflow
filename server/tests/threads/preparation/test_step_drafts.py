"""Spec (threads.md T-3b): a step turn whose output is instance data names its draft file,
and the draft continues exactly when the step's last turn on the path ended without
recording its output; a turn that writes a draft goes only to a connector that keeps one.
A talk with that step's agent (F105, #272) writes in the same file, started with the result
it is about in the lines the check reads, and an older connector accepts that start and keeps
the file. Pure: entries are built without the log; fictional values."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, Protocol, cast

from pydantic import BaseModel

from dmw.kernel.checks import ClaimKind
from dmw.kernel.errors import ErrorCode
from dmw.threads import read_instance_data_draft
from dmw.threads.connector_hub.input_features import unagreed_needs
from dmw.threads.domain.turn_entries import (
    ExpectedOutput,
    InstanceDataSet,
    InstanceEvidence,
    InstanceStatement,
    OutputKind,
    StepOutputPayload,
    TurnFinishedPayload,
    TurnRequestedPayload,
)
from dmw.threads.preparation.step_drafts import step_draft, talk_draft
from dmw.threads.protocol.draft_messages import RUN_BOXES_FEATURE, StepDraft, StepDraftOutput
from dmw.threads.protocol.turns import TurnTools
from dmw.threads.services.output_checks.instance_data_submission import EvidenceDraft

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.threads.domain.entries import ThreadEntry


class _Construct[Model: BaseModel](Protocol):
    def __call__(self, **fields: object) -> Model: ...


def _built[Model: BaseModel](model: type[Model], **fields: object) -> Model:
    """A payload with only the fields the rule reads, unvalidated."""
    construct = cast("_Construct[Model]", model.model_construct)
    return construct(**fields)


INSTANCE_DATA: Final = _built(ExpectedOutput, kind=OutputKind.INSTANCE_DATA)
PROTOCOL_SCHEMA: Final = (
    Path(__file__).resolve().parents[4]
    / "schema"
    / "connector-protocol"
    / "server-to-connector.schema.json"
)


def _path(*payloads: object) -> Sequence[ThreadEntry]:
    return [SimpleNamespace(payload=payload) for payload in payloads]  # type: ignore[misc]


def _requested(turn: str, step_key: str = "extract") -> TurnRequestedPayload:
    return _built(TurnRequestedPayload, kind="turn_requested", turn_id=turn, step_key=step_key)


def _finished(turn: str) -> TurnFinishedPayload:
    return _built(TurnFinishedPayload, kind="turn_finished", turn_id=turn)


def _output(turn: str) -> StepOutputPayload:
    return _built(StepOutputPayload, kind="step_output", turn_id=turn)


def _continues(path: Sequence[ThreadEntry]) -> bool:
    draft = step_draft(path, "extract", INSTANCE_DATA)
    assert draft is not None
    return draft.continues


def test_the_first_turn_of_a_step_starts_an_empty_draft() -> None:
    assert _continues(_path()) is False


def test_a_turn_that_ended_without_its_output_leaves_its_draft_to_the_next() -> None:
    assert _continues(_path(_requested("t1"), _finished("t1"))) is True


def test_a_turn_that_recorded_its_output_leaves_nothing_to_continue() -> None:
    assert _continues(_path(_requested("t1"), _output("t1"), _finished("t1"))) is False


def test_only_the_steps_own_last_turn_decides() -> None:
    other = _requested("t2", step_key="check")
    path = _path(_requested("t1"), _finished("t1"), other, _finished("t2"))
    assert _continues(path) is True
    rerun_recorded = _path(
        _requested("t1"), _finished("t1"), _requested("t3"), _output("t3"), _finished("t3")
    )
    assert _continues(rerun_recorded) is False


def test_other_outputs_and_turns_without_a_step_write_no_draft() -> None:
    annotations = _built(ExpectedOutput, kind=OutputKind.ANNOTATIONS)
    assert step_draft(_path(), "extract", annotations) is None
    assert step_draft(_path(), None, INSTANCE_DATA) is None


def test_a_draft_turn_goes_only_to_a_connector_that_keeps_drafts() -> None:
    request = _built(
        TurnRequestedPayload,
        tools=TurnTools(dmw=["submit_instance_data"], skill_servers=[], agent_skills=[]),
        input=(),
        draft=StepDraft(output=StepDraftOutput.INSTANCE_DATA, continues=False),
    )

    refused = unagreed_needs(request, frozenset())

    assert refused is not None
    assert refused.code is ErrorCode.CAPABILITY_MISMATCH
    assert unagreed_needs(request, frozenset({RUN_BOXES_FEATURE})) is None


DOCUMENT: Final = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a@" + "1" * 40
OTHER_DOCUMENT: Final = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9d@" + "4" * 40
MODEL: Final = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9c@" + "3" * 40
NAME: Final = '<urn:dmw:entity:fabelmann> <https://example.invalid/name> "Fabelmann" .'
PERSON: Final = (
    "<urn:dmw:entity:fabelmann> <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> "
    "<https://example.invalid/Person> ."
)


def _talked_about() -> InstanceDataSet:
    """A recorded result whose second statement quotes a selection's other document, at
    the second occurrence of its quote."""
    here = InstanceEvidence(segment=f"{DOCUMENT}#head", start=0, end=9, quote="Fabelmann")
    there = InstanceEvidence(
        segment=f"{OTHER_DOCUMENT}#subentry.1", start=20, end=29, quote="Fabelmann"
    )
    return InstanceDataSet(
        output_kind="instance_data",
        document=DOCUMENT,
        documents=(DOCUMENT, OTHER_DOCUMENT),
        model=MODEL,
        statements=(
            InstanceStatement(triples=(PERSON, NAME), evidence=(here,), note="the head names him"),
            InstanceStatement(
                triples=(NAME,), evidence=(there,), note="", claim=ClaimKind.UNRESOLVED
            ),
        ),
    )


def test_a_talk_starts_the_steps_draft_with_its_result_as_the_check_reads_it() -> None:
    occurrences = {(f"{OTHER_DOCUMENT}#subentry.1", 20, 29): 2}

    draft = talk_draft(INSTANCE_DATA, _talked_about(), occurrences)

    assert draft is not None
    assert draft.output is StepDraftOutput.INSTANCE_DATA
    assert draft.continues is True, "a connector that cannot write the start keeps the file"
    assert draft.text is not None
    read = read_instance_data_draft(draft.text, sha256="sha256:" + "0" * 64, size_bytes=1)
    assert read.problems == ()
    first, second = read.statements
    assert first.turtle == f"{PERSON}\n{NAME}"
    assert first.note == "the head names him"
    assert first.evidence == (
        EvidenceDraft(segment_path="head", quote="Fabelmann", occurrence=1, document=None),
    ), "the result's own document is not named"
    assert second.claim is ClaimKind.UNRESOLVED
    assert second.evidence == (
        EvidenceDraft(
            segment_path="subentry.1", quote="Fabelmann", occurrence=2, document=OTHER_DOCUMENT
        ),
    )


def test_a_talk_on_any_other_output_writes_no_draft() -> None:
    annotations = _built(ExpectedOutput, kind=OutputKind.ANNOTATIONS)
    assert talk_draft(annotations, None, {}) is None
    unknown = talk_draft(INSTANCE_DATA, None, {})
    assert unknown is not None, "with no recorded result, the step's file is still the draft"
    assert unknown.text is None


def test_a_draft_start_travels_beside_the_fields_an_older_connector_reads() -> None:
    """Connectors 0.1.14 and 0.1.15 check `turn.start` against a schema whose `StepDraft`
    has no `text` and leaves other fields open, so they accept the field and keep the file."""
    schema = json.loads(PROTOCOL_SCHEMA.read_text(encoding="utf-8"))
    step_draft_schema = schema["$defs"]["StepDraft"]
    assert step_draft_schema.get("additionalProperties", True) is not False
    assert "unevaluatedProperties" not in step_draft_schema
    assert set(step_draft_schema["required"]) == {"output", "continues"}
    sent = StepDraft(output=StepDraftOutput.INSTANCE_DATA, continues=True, text="{}\n")
    assert sent.model_dump(mode="json") == {
        "output": "instance_data",
        "continues": True,
        "text": "{}\n",
    }
    plain = StepDraft(output=StepDraftOutput.INSTANCE_DATA, continues=False)
    assert plain.model_dump(mode="json") == {"output": "instance_data", "continues": False}
