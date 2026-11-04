"""The body of a change set's rebuild of its kept-up-to-date items (ADR-0044), a Run of
module C: what the rebuild routes answer, and what a review shows of it. Here because two
route packages use it (api-route-independence)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.threads import RebuildState

if TYPE_CHECKING:
    from dmw.kernel.ids import ChangeSetId
    from dmw.kernel.refs import GitObjectId
    from dmw.threads import MaintainedRebuild


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class RebuildProblemBody(_Body):
    code: str
    message: str


class MaintainedRebuildBody(_Body):
    change_set_id: str
    head: str = Field(description="The change set's head the rebuild builds at.")
    state: RebuildState | None = Field(
        description="null: nothing at this head waits for a rebuild."
    )
    host: str | None = Field(description="Whose PC runs it.")
    thread_id: str | None = Field(
        description="The Run it runs in; null until it starts on its host's PC."
    )
    problem: RebuildProblemBody | None = Field(
        default=None, description="Why it failed: the host PC's own reason, or the output's."
    )

    @classmethod
    def of(
        cls, change_set: ChangeSetId, head: GitObjectId, record: MaintainedRebuild | None
    ) -> Self:
        if record is None:
            return cls(
                change_set_id=str(change_set), head=str(head), state=None, host=None, thread_id=None
            )
        problem = record.problem
        return cls(
            change_set_id=str(change_set),
            head=str(head),
            state=record.state,
            host=str(record.host),
            thread_id=str(record.thread_id) if record.thread_id is not None else None,
            problem=(
                RebuildProblemBody(code=problem.code, message=problem.message)
                if problem is not None
                else None
            ),
        )
