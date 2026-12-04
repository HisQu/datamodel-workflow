"""An agent step's own agent instructions (WD-1+3 VA-05, D-2): an optional pin of a prompt
version beside the task prompt, sent as written in the step's turn. Left out of the stored
step when unset, so no existing step's bytes move; B refuses a pin that is no prompt or a
prompt with placeholders, at the field. Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import PromptContent, StepContent
from dmw.content.public.project import ChangeSetView, CreateItem, ProjectItemKind
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId, ProjectId, UserId
from dmw.kernel.refs import VersionRef
from tests.content.fictional_definitions import (
    ANNOTATION_PROMPT,
    LABELS,
    annotation_step,
    new_reference,
    propose_annotation_workflow,
)
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule

AUTHOR: Final = UserId.generate()
CAREFUL: Final = PromptContent.model_validate(
    {
        "kind": "prompt",
        "name": "Careful marking",
        "text": "Mark only the place names you are sure of. Leave the others unmarked.",
    }
)
"""Agent instructions: no placeholders, sent as written."""


def test_a_step_without_own_instructions_is_stored_as_before() -> None:
    """Spec: brief item 2: the field is left out when empty, so no existing step's hash moves."""
    step = annotation_step(f"{ItemId.generate()}@{'a' * 40}", str(ItemId.generate()))

    assert "agent_instructions" not in step.definition.model_dump(mode="json", by_alias=True)


@pytest.mark.asyncio
async def test_a_step_pins_its_own_agent_instructions_as_a_prompt_without_placeholders(
    content_module: ContentModule,
) -> None:
    """Spec: brief item 2, D-2: the step's instructions are a pinned prompt version, stored with
    the step and read back as written."""
    view = await _definitions(content_module)
    view = await _committed(content_module, view, [CreateItem(CAREFUL)])
    careful = new_reference(view, ProjectItemKind.PROMPT, CAREFUL.name)

    view = await _committed(content_module, view, [CreateItem(_instructed(view, careful))])

    stored = await content_module.process_items.open_step(
        VersionRef.parse(new_reference(view, ProjectItemKind.STEP, "Annotate places carefully"))
    )
    assert stored.definition.model_dump(mode="json")["agent_instructions"] == careful


@pytest.mark.asyncio
async def test_agent_instructions_that_are_no_prompt_or_take_placeholders_are_refused(
    content_module: ContentModule,
) -> None:
    """Spec: D-2: the instructions are sent as written, so their prompt has no placeholders; a
    pin of another kind is refused like a wrong task prompt pin, at the field."""
    view = await _definitions(content_module)
    task_prompt = new_reference(view, ProjectItemKind.PROMPT, ANNOTATION_PROMPT.name)
    label_list = new_reference(view, ProjectItemKind.LABEL_LIST, LABELS.name)

    with pytest.raises(DmwError) as refused:
        await _committed(
            content_module,
            view,
            [CreateItem(_instructed(view, task_prompt)), CreateItem(_instructed(view, label_list))],
        )

    assert refused.value.code is ErrorCode.DEFINITION_INVALID
    problems = refused.value.details["problems"]
    assert isinstance(problems, list)
    paths = {str(problem["path"]) for problem in problems if isinstance(problem, dict)}
    assert {
        "edits.0.content.definition.agent_instructions",
        "edits.1.content.definition.agent_instructions",
    } <= paths


def _instructed(view: ChangeSetView, instructions: str) -> StepContent:
    """The fixture's annotation step under its own name, with `instructions` as its own."""
    step = annotation_step(
        new_reference(view, ProjectItemKind.PROMPT, ANNOTATION_PROMPT.name),
        new_reference(view, ProjectItemKind.LABEL_LIST, LABELS.name).split("@")[0],
    )
    definition = step.definition.model_copy(
        update={"name": "Annotate places carefully", "agent_instructions": instructions}
    )
    return step.model_copy(update={"definition": definition})


async def _definitions(content_module: ContentModule) -> ChangeSetView:
    return await propose_annotation_workflow(
        content_module, project_id=ProjectId.generate(), actor=AUTHOR
    )


async def _committed(
    content_module: ContentModule, view: ChangeSetView, edits: list[CreateItem]
) -> ChangeSetView:
    return await content_module.project_change_sets.commit_item_edits(
        view.record.change_set_id,
        expected_head=view.diff.head,
        edits=edits,
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
