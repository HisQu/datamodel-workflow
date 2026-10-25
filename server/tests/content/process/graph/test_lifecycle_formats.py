"""The lifecycle field and the descriptions of prompts and artifacts in every item format
(process-governance.md PG-6, PS-1): stored when set, left out when unset, and the
transitions of the state machine."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.definition_files import parse_definition, serialise_definition
from dmw.content.process.lifecycle import (
    ItemLifecycle,
    LifecycleState,
    lifecycle_transition_problem,
)
from dmw.content.process.prompts import PromptContent
from dmw.content.process.skills import SkillContent
from dmw.kernel.ids import ItemId
from tests.content.fictional_definitions import LABELS, REVIEW_STEP
from tests.seed.seed_files import definitions, item_file_codec

if TYPE_CHECKING:
    from dmw.content.process.definition_files import ProcessContent

LIMITS: Final = item_file_codec().definition_limits
ITEM_ID: Final = ItemId.generate()
REPLACEMENT: Final = str(ItemId.generate())
DEPRECATED: Final = ItemLifecycle(
    state=LifecycleState.DEPRECATED,
    reason="Split into two smaller steps.",
    replaced_by=REPLACEMENT,
)
PROMPT: Final = PromptContent(
    kind="prompt",
    name="Fictional prompt",
    text="Annotate {document}.\n",
    description="Asks for the entities of one fictional entry.",
)
TEXT_ARTIFACT: Final = ArtifactContent.model_validate(
    {
        "kind": "artifact",
        "name": "Fictional guideline",
        "media_type": "text/markdown",
        "schema": "markdown",
        "derived_from": [],
        "content": "# Guideline\n",
        "description": "How to mark petitioners in the fictional register.",
    }
)
JSON_ARTIFACT: Final = ArtifactContent.model_validate(
    {
        **TEXT_ARTIFACT.model_dump(by_alias=True),
        "media_type": "application/json",
        "schema": "fictional-table/1",
        "content": {},
    }
)
SKILL: Final = SkillContent(
    kind="skill",
    name="fictional-skill",
    description="Looks up fictional terms.",
    files=(),
    body="Use the lookup.\n",
)


def _round_trip(content: ProcessContent) -> tuple[bytes, ProcessContent]:
    stored = serialise_definition(ITEM_ID, content, LIMITS)
    return stored, parse_definition(stored).content


@pytest.mark.parametrize(
    "content",
    [PROMPT, TEXT_ARTIFACT, JSON_ARTIFACT, SKILL, LABELS, REVIEW_STEP],
    ids=["prompt", "text artifact", "json artifact", "skill", "label list", "human step"],
)
def test_a_lifecycle_is_stored_and_read_back_in_every_format(content: ProcessContent) -> None:
    with_lifecycle = (
        content.model_copy(
            update={"definition": content.definition.model_copy(update={"lifecycle": DEPRECATED})}
        )
        if hasattr(content, "definition")
        else content.model_copy(update={"lifecycle": DEPRECATED})
    )
    stored, read = _round_trip(with_lifecycle)
    assert read == with_lifecycle
    assert b"Split into two smaller steps." in stored
    assert serialise_definition(ITEM_ID, read, LIMITS) == stored


def test_prompt_and_artifact_descriptions_are_header_lines() -> None:
    stored, read = _round_trip(PROMPT)
    assert read == PROMPT
    assert b"<!-- description: Asks for the entities of one fictional entry. -->\n\n" in stored
    stored, read = _round_trip(TEXT_ARTIFACT)
    assert read == TEXT_ARTIFACT
    assert b"<!-- description: How to mark petitioners" in stored


def test_an_unset_lifecycle_and_description_leave_every_seed_file_unchanged() -> None:
    for reference, content in definitions().items():
        stored = serialise_definition(reference.item_id, content, LIMITS)
        assert b"lifecycle" not in stored, reference
        assert parse_definition(stored).content == content


def test_a_prompt_header_out_of_order_is_refused() -> None:
    stored = serialise_definition(
        ITEM_ID, PROMPT.model_copy(update={"lifecycle": DEPRECATED}), LIMITS
    )
    swapped = stored.replace(
        b"<!-- description: Asks for the entities of one fictional entry. -->\n", b""
    ).replace(b"-->\n\n", b"-->\n<!-- description: Late. -->\n\n", 1)
    with pytest.raises(Exception, match="dmw-prompt/1"):
        parse_definition(swapped)


@pytest.mark.parametrize(
    ("previous", "current", "allowed"),
    [
        (None, LifecycleState.DRAFT, True),
        (None, LifecycleState.ACTIVE, True),
        (None, LifecycleState.DEPRECATED, False),
        (LifecycleState.DRAFT, LifecycleState.ACTIVE, True),
        (LifecycleState.DRAFT, LifecycleState.RETIRED, True),
        (LifecycleState.DRAFT, LifecycleState.DEPRECATED, False),
        (LifecycleState.ACTIVE, LifecycleState.DEPRECATED, True),
        (LifecycleState.ACTIVE, LifecycleState.RETIRED, False),
        (LifecycleState.ACTIVE, LifecycleState.DRAFT, False),
        (LifecycleState.DEPRECATED, LifecycleState.ACTIVE, True),
        (LifecycleState.DEPRECATED, LifecycleState.RETIRED, True),
        (LifecycleState.RETIRED, LifecycleState.DEPRECATED, True),
        (LifecycleState.RETIRED, LifecycleState.ACTIVE, False),
        (LifecycleState.ACTIVE, LifecycleState.ACTIVE, True),
        (LifecycleState.DRAFT, LifecycleState.WITHDRAWN, True),
        (LifecycleState.ACTIVE, LifecycleState.WITHDRAWN, True),
        (LifecycleState.DEPRECATED, LifecycleState.WITHDRAWN, True),
        (LifecycleState.RETIRED, LifecycleState.WITHDRAWN, True),
        (LifecycleState.WITHDRAWN, LifecycleState.DEPRECATED, True),
        (LifecycleState.WITHDRAWN, LifecycleState.ACTIVE, False),
        (LifecycleState.WITHDRAWN, LifecycleState.RETIRED, False),
        (None, LifecycleState.WITHDRAWN, False),
    ],
)
def test_lifecycle_transitions_follow_the_state_machine(
    previous: LifecycleState | None, current: LifecycleState, *, allowed: bool
) -> None:
    before = None if previous is None else ItemLifecycle(state=previous)
    problem = lifecycle_transition_problem(
        before, ItemLifecycle(state=current, reason="Fictional.")
    )
    assert (problem is None) is allowed, problem


def test_a_withdrawal_needs_a_reason() -> None:
    active = ItemLifecycle(state=LifecycleState.ACTIVE)
    problem = lifecycle_transition_problem(active, ItemLifecycle(state=LifecycleState.WITHDRAWN))
    assert problem is not None
    assert "why" in problem


def test_what_each_state_lets_run() -> None:
    starts = {state for state in LifecycleState if state.starts_new_work}
    keeps = {state for state in LifecycleState if state.keeps_running}
    assert starts == {LifecycleState.DRAFT, LifecycleState.ACTIVE, LifecycleState.DEPRECATED}
    assert keeps == set(LifecycleState) - {LifecycleState.WITHDRAWN}


def test_a_reason_must_fit_in_one_header_line() -> None:
    with pytest.raises(ValueError, match="lifecycle reason"):
        ItemLifecycle(state=LifecycleState.RETIRED, reason="Unsafe --> remove")
    with pytest.raises(ValueError, match="pattern"):
        ItemLifecycle(state=LifecycleState.RETIRED, reason="two\nlines")
