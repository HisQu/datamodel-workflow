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

import pytest
from pydantic import BaseModel

from dmw.kernel.checks import ClaimKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads import read_instance_data_draft
from dmw.threads.connector_hub.input_features import unagreed_needs
from dmw.threads.domain.instance_data_draft_lines import instance_data_draft_text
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
from dmw.threads.preparation.turn_policy import (
    PreparationPolicy,
    check_draft_size,
    check_turn_size,
)
from dmw.threads.protocol.draft_messages import RUN_BOXES_FEATURE, StepDraft, StepDraftOutput
from dmw.threads.protocol.turns import InputBlock, InputPurpose, TurnOutcome, TurnTools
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


def _finished(
    turn: str, connector: str | None = None, outcome: TurnOutcome = TurnOutcome.FAILED
) -> TurnFinishedPayload:
    """A turn's end; by default one that ended unfinished, as a timeout does."""
    return _built(
        TurnFinishedPayload,
        kind="turn_finished",
        turn_id=turn,
        connector_id=connector,
        outcome=outcome,
    )


def _output(turn: str) -> StepOutputPayload:
    return _built(StepOutputPayload, kind="step_output", turn_id=turn)


def _continues(path: Sequence[ThreadEntry]) -> bool:
    draft = step_draft(path, "extract", INSTANCE_DATA)
    assert draft is not None
    return draft.continues


@pytest.mark.parametrize(
    ("path", "continues"),
    [
        (_path(), False),  # the first turn of a step starts an empty draft
        (_path(_requested("t1"), _finished("t1")), True),  # ended without its output
        (_path(_requested("t1"), _output("t1"), _finished("t1")), False),  # recorded it
        (
            _path(
                _requested("t1"),
                _finished("t1"),
                _requested("t2", step_key="check"),
                _finished("t2"),
            ),
            True,
        ),
        (
            _path(
                _requested("t1"),
                _finished("t1"),
                _requested("t3"),
                _output("t3"),
                _finished("t3"),
            ),
            False,
        ),
    ],
    ids=[
        "first turn",
        "ended without its output",
        "recorded its output",
        "another step's turn last",
        "a rerun recorded its output",
    ],
)
def test_only_the_steps_own_last_turn_decides(
    path: Sequence[ThreadEntry], *, continues: bool
) -> None:
    assert _continues(path) is continues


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


LONG_TRIPLES: Final = tuple(
    f'<urn:dmw:entity:fabelmann> <https://example.invalid/name> "{"F" * 700}{number}" .'
    for number in range(30)
)
"""Canonical triples far longer than the Turtle the agent wrote for them."""
QUOTE_WITH_A_BREAK: Final = "Fabel\u2028mann"
"""A quote holding U+2028, which Python's `splitlines` takes for a line end."""


def _talked_about() -> InstanceDataSet:
    """A recorded result: a statement with 11 spans and long canonical triples, and one that
    quotes a selection's other document at the second occurrence of a quote holding U+2028."""
    here = tuple(
        InstanceEvidence(segment=f"{DOCUMENT}#head", start=n, end=n + 9, quote="Fabelmann")
        for n in range(11)
    )
    there = InstanceEvidence(
        segment=f"{OTHER_DOCUMENT}#subentry.1", start=20, end=30, quote=QUOTE_WITH_A_BREAK
    )
    return InstanceDataSet(
        output_kind="instance_data",
        document=DOCUMENT,
        documents=(DOCUMENT, OTHER_DOCUMENT),
        model=MODEL,
        statements=(
            InstanceStatement(
                triples=(PERSON, *LONG_TRIPLES), evidence=here, note="the head names him"
            ),
            InstanceStatement(
                triples=(NAME,), evidence=(there,), note="", claim=ClaimKind.UNRESOLVED
            ),
        ),
    )


def test_a_recorded_result_written_as_draft_lines_reads_back_as_it_was() -> None:
    text = instance_data_draft_text(_talked_about(), {(f"{OTHER_DOCUMENT}#subentry.1", 20, 30): 2})

    read = read_instance_data_draft(text, sha256="sha256:" + "0" * 64, size_bytes=1)

    assert read.problems == (), "whatever a recorded statement holds, its line reads back"
    first, second = read.statements
    assert first.turtle == "\n".join((PERSON, *LONG_TRIPLES))
    assert len(first.evidence) == 11
    assert first.note == "the head names him"
    assert first.evidence[0] == EvidenceDraft(
        segment_path="head", quote="Fabelmann", occurrence=1, document=None
    ), "the result's own document is not named"
    assert second.claim is ClaimKind.UNRESOLVED
    assert second.evidence == (
        EvidenceDraft(
            segment_path="subentry.1",
            quote=QUOTE_WITH_A_BREAK,
            occurrence=2,
            document=OTHER_DOCUMENT,
        ),
    ), "a line ends at a line feed only, not at a line break inside a quote"


def test_a_talk_starts_the_steps_draft_unless_this_pc_keeps_an_unfinished_one() -> None:
    submitted = (_requested("t1"), _output("t1"), _finished("t1", "pc-a"))
    timed_out = _path(*submitted, _requested("t2"), _finished("t2", "pc-a"))
    cancelled_unsent = _path(*submitted, _requested("t2"), _finished("t2"))
    started = StepDraft(output=StepDraftOutput.INSTANCE_DATA, continues=True, text="{}\n")

    assert talk_draft(_path(*submitted), "extract", INSTANCE_DATA, "{}\n", "pc-a") == started
    assert talk_draft(timed_out, "extract", INSTANCE_DATA, "{}\n", "pc-a") == StepDraft(
        output=StepDraftOutput.INSTANCE_DATA, continues=True
    ), "a talk tried again on the PC that holds its unfinished corrections keeps them"
    assert talk_draft(timed_out, "extract", INSTANCE_DATA, "{}\n", "pc-b") == started, (
        "another PC holds no such file: it gets the result to correct"
    )
    assert talk_draft(cancelled_unsent, "extract", INSTANCE_DATA, "{}\n", "pc-a") == started, (
        "a talk that never reached a PC left no corrections"
    )


def test_a_talk_on_any_other_output_writes_no_draft() -> None:
    annotations = _built(ExpectedOutput, kind=OutputKind.ANNOTATIONS)
    assert talk_draft(_path(), "extract", annotations, None, "pc-a") is None
    unknown = talk_draft(_path(), "extract", INSTANCE_DATA, None, "pc-a")
    assert unknown is not None, "with no recorded result, the step's file is still the draft"
    assert unknown.text is None


def test_a_talks_start_fits_what_the_draft_tools_read_and_the_turns_frame() -> None:
    policy = PreparationPolicy(
        maximum_turn_input_bytes=40,
        maximum_draft_bytes=20,
        characters_per_token=4,
        default_timeout_seconds=60,
        default_maximum_tool_rounds=10,
        server_version="0.0.0",
    )
    block = InputBlock(purpose=InputPurpose.STEP_PROMPT, text="x" * 25)

    def draft(size: int) -> StepDraft:
        return StepDraft(output=StepDraftOutput.INSTANCE_DATA, continues=True, text="y" * size)

    with pytest.raises(DmwError) as unreadable:
        check_draft_size(policy, draft(21))
    assert unreadable.value.code is ErrorCode.CONTEXT_LIMIT_EXCEEDED
    assert unreadable.value.details["setting"] == "threads.connector_hub.maximum_frame_bytes"
    check_draft_size(policy, draft(20))
    with pytest.raises(DmwError) as too_large:
        check_turn_size(policy, [block], draft(16))
    assert too_large.value.details["setting"] == "threads.maximum_turn_input_bytes"
    check_turn_size(policy, [block], draft(15))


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
