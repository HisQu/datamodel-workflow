"""CQ selections share the capability contract; threads only select saved items."""

from typing import Literal
from pydantic import Field

from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.datamodel.design.cq_decision_contracts import (
    CQDecisionRequest as CQDecisionRequest,
    CQSourceSelection as CQSourceSelection,
    CatalogueCQSource as CatalogueCQSource,
    InputCQSource as InputCQSource,
)


class ThreadDecisionCQSource(FrozenModel):
    kind: Literal["thread_decision"]
    thread_id: str = Field(min_length=1, max_length=120)
    item_id: str = Field(min_length=1, max_length=120)
