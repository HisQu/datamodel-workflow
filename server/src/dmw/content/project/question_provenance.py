"""The one-time source of an imported competency question (FR-MODEL-3)."""

from datetime import date
from typing import Literal

from pydantic import Field

from dmw.content.domain.item_values import ContentModel


class QuestionProvenance(ContentModel):
    source_system: Literal["CQ Manager"] = "CQ Manager"
    export_date: date
    original_id: str = Field(min_length=1, max_length=200)
    source_fields: dict[str, str] = Field(default_factory=dict)
