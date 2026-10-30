"""The Thread step that decides a review (ADR-0026-D3), shared by its page and inbox."""

from __future__ import annotations

from typing import TYPE_CHECKING, Self

from pydantic import BaseModel, ConfigDict

if TYPE_CHECKING:
    from dmw.content.public.reviews import ReviewSubject


class ReviewSubjectBody(BaseModel):
    """The Thread step that decides the change set: its review is answered there."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    thread_id: str
    step_key: str

    @classmethod
    def of(cls, subject: ReviewSubject | None) -> Self | None:
        if subject is None:
            return None
        return cls(thread_id=str(subject.thread_id), step_key=subject.step_key)
