"""The responses a human step asks for (W-11): what a person's answer holds for each kind,
from a free text to a curator's decision on a change set or a result (ADR-0026 D2). The
step itself is `HumanStepDefinition` in `steps.py`."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import Field, StringConstraints, model_validator

from dmw.content.process.definition_values import (
    DefinitionModel,
    ItemName,
    KeyName,
    VersionRefText,
    is_unset,
)


class TextResponse(DefinitionModel):
    kind: Literal["text"]


class ChoiceOption(DefinitionModel):
    key: KeyName
    label: ItemName


class ChoiceResponse(DefinitionModel):
    kind: Literal["choice"]
    options: tuple[ChoiceOption, ...] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def _option_keys_are_unique(self) -> Self:
        keys = [option.key for option in self.options]
        if len(set(keys)) != len(keys):
            message = "choice option keys must be unique"
            raise ValueError(message)
        return self


class CommentRule(StrEnum):
    OPTIONAL = "optional"
    REQUIRED = "required"


class ReviewResponse(DefinitionModel):
    """The common part of every review of a result (Johannes, 3 Nov: "review steps share a
    common class right? … i jsut want to majke sure thigns are modular abuild and not throw
    away"; proposal 0.8, O1): the input it reviews, whether each answer carries a comment, and
    the one Talk with the agent it may offer. Each kind below adds only its own decisions:
    confirm or edit; approve, send back, scrap or merge; accept or reject; confirm or
    discard. A kind's own rules may ask more, such as a reason to reject."""

    input: KeyName
    comment: Annotated[CommentRule | None, Field(exclude_if=is_unset)] = None
    """`required`: every answer carries a comment. `None`, as reviews stored before this
    part have it, leaves the comment to the kind's own decisions."""
    talk: Annotated[VersionRefText | None, Field(exclude_if=is_unset)] = None
    """A talk step (`talk_steps.py`), pinned: while the review waits, the person may send their
    saved edits and a request to the agent turn the reviewed input derives from, in its own
    session, also through tool steps between them (F105, E2). `None` offers no talk."""

    @property
    def comment_rule(self) -> CommentRule:
        return self.comment or CommentRule.OPTIONAL


class ReviewOutputResponse(ReviewResponse):
    """The participant confirms or edits the structured input `input`."""

    kind: Literal["review_output"]
    comment: CommentRule
    """Named by every input review stored (dmw-step/1 on), so it stays required here."""


FileSuffix = Annotated[str, StringConstraints(pattern=r"^\.[a-z0-9]{1,10}$")]
"""A lowercase file name suffix with its dot, such as `.pdf`."""


class WorkspaceFileResponse(DefinitionModel):
    """The participant names one file in the host's workspace by its relative path (Q-81).
    The part `result` is a `workspace_file` value; the file itself stays on the host's PC,
    where a tool step reads it."""

    kind: Literal["workspace_file"]
    suffixes: tuple[FileSuffix, ...] = Field(min_length=1, max_length=10)
    """The file name must end with one of these, compared without case."""


class ReviewChangeSetResponse(ReviewResponse):
    """Curators review the change set the input `input` names (ADR-0026-D2): each answers
    approve, request changes, scrap or merge on its exact head, through module B's review
    rules. The step settles on a merge, a send-back or a scrap; a send-back makes the step
    that produced the change set due again."""

    kind: Literal["review_change_set"]


class DecideResultsResponse(ReviewResponse):
    """Curators accept the knowledge-data result the input `input` names, or reject it with
    a reason (ADR-0026 slice 3a, D2), through module D's curation rules: the part `choice`
    is `accept` or `reject`. The input is the reviewed result the step before produced
    (`annotations` or `instance_data`), the result's key as text in a run started for it,
    or an assembled vita's `dmw-abox-batch/1` manifest (`item`), whose parts it decides
    together (E4). The answer settles the step; only a curator of the result answers."""

    kind: Literal["decide_results"]


class ProposeChangeResponse(DefinitionModel):
    """The participant edits in the step's view, today's form or editor, and answers with
    the change set they saved (ADR-0031 D2, built provisionally, awaiting acceptance). The
    part `result` is that change set; the review step after it decides it."""

    kind: Literal["propose_change"]


class ReleasePart(StrEnum):
    """The parts of a release, one person step each, as the release dialog's pages were."""

    WHAT = "what"
    """The model version and the accepted results."""
    METADATA = "metadata"
    WHERE = "where"
    """Whether the release goes to the installation's ResearchSpace."""


class ReleasePartResponse(DefinitionModel):
    """The participant fills one part of a release (ADR-0026 slice 3b, Johannes 27 Oct): the
    step's view is that part's form, and the answer's `result` is the whole
    `release_request` with this part filled. Every part after the first reads the request so
    far from the input `input` and keeps what it holds."""

    kind: Literal["release_part"]
    part: ReleasePart
    input: KeyName | None = None


class KeepMemoryResponse(DefinitionModel):
    """The participant keeps the passages the step's inputs name as a memory of their own,
    with a title and an optional note, in the step's view (ADR-0031 D5, built provisionally,
    awaiting acceptance; memories are personal, J-01 (a)). Module C creates it through its
    memories service; the part `result` names the memory. It is active at once, so it ends
    the Workflow."""

    kind: Literal["keep_memory"]
    origin: KeyName | None = Field(default=None, exclude_if=is_unset)
    """The input that names where the memory is kept from: a Thread ID, with `/<step key>`
    when it is kept from a step. `None`: no origin is recorded."""


class ReviewMemoryResponse(ReviewResponse):
    """The memory's owner confirms or discards the proposed memory the input `input` names
    (ADR-0031 D5, built provisionally): the part `choice` is `confirm` or `discard`, applied
    through module C's memories service."""

    kind: Literal["review_memory"]


def offered_talk(response: object) -> str | None:
    """The talk step a review offers; `None` for no talk or a response that is no review."""
    return response.talk if isinstance(response, ReviewResponse) else None


type HumanResponse = Annotated[
    TextResponse
    | ChoiceResponse
    | ReviewOutputResponse
    | WorkspaceFileResponse
    | ReviewChangeSetResponse
    | DecideResultsResponse
    | ProposeChangeResponse
    | ReleasePartResponse
    | KeepMemoryResponse
    | ReviewMemoryResponse,
    Field(discriminator="kind"),
]
