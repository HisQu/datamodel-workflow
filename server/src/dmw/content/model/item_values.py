"""Values every kind of project item uses: the base of content models and display names."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints


class ContentModel(BaseModel):
    """Base of item content models: immutable, and unknown fields are errors."""

    model_config = ConfigDict(frozen=True, extra="forbid")


type ItemName = Annotated[
    str,
    StringConstraints(
        pattern=r"^[^\s\x00-\x1f\x7f](?:[^\x00-\x1f\x7f]{0,198}[^\s\x00-\x1f\x7f])?$"
    ),
]
"""A display name: 1 to 200 characters on one line, no surrounding whitespace."""
