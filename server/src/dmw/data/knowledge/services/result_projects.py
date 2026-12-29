"""A result, the result it revises and its lineage's root belong to one project (K-9)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.data.knowledge.domain.lineages import lineage_of, revision_base
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import ResultKey

if TYPE_CHECKING:
    from dmw.data.knowledge.domain.facts import ExtractionFacts
    from dmw.data.knowledge.domain.result_keys import ResultReference
    from dmw.data.knowledge.persistence.ports import ExtractionRecords

RESOURCE_KIND: Final = "extraction"


async def require_one_project(records: ExtractionRecords, facts: ExtractionFacts) -> None:
    """Refuse facts whose exact base or lineage root another project recorded, as if there were
    no such result. One without a record passes: module C has verified a review's from its log,
    and a carry-forward keeps the root its recorded base has."""
    named = {revision_base(facts), lineage_of(facts)} - {None, str(facts.key)}
    for record in await records.find_many([ResultKey.parse(str(key)) for key in named]):
        if record.facts.project_id != facts.project_id:
            raise result_not_found(record.facts.key)


def result_not_found(source: ResultReference) -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        "No extraction result comes from this Thread entry.",
        details={"resource_kind": RESOURCE_KIND, "extraction": str(source)},
    )
