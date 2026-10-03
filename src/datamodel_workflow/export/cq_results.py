"""Pure projection of observed CQ answers for operation journals."""

from dataclasses import asdict
from typing import cast

from datamodel_workflow.datamodel.validation.models import CQResult


def cq_result_facts(result: CQResult) -> dict[str, object]:
    """Persist the same typed observed answers as the local checker."""
    return cast(dict[str, object], asdict(result))
