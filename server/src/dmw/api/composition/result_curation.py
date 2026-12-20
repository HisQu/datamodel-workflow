"""Who decides a result in its acceptance step (K-9a; ADR-0026 slice 3a): module A's curation of
module D's result. The one rule the knowledge-data routes and module C's step answers use."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.accounts import Action, ItemKindName, ItemResource
from dmw.data import KNOWLEDGE_DATA_CURATION_KIND
from dmw.kernel.ids import ItemId, ProjectId
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule, Principal
    from dmw.data import ExtractionRecord

LABEL_LIST_ITEM_KIND: Final = ItemKindName("label_list")


async def principal_curates(
    accounts: AccountsModule, principal: Principal, record: ExtractionRecord
) -> bool:
    """Whether the person decides the result, in its acceptance step (K-9a; ADR-0026 slice
    3a): instance data belongs to project knowledge data, annotations to their label list.
    The one rule the routes and the step's answers use."""
    project = ProjectId.parse(record.facts.project_id)
    if record.facts.instance_data is not None:
        resource = knowledge_data_curation(project)
    elif record.facts.label_list is not None:
        resource = ItemResource(
            project_id=project,
            item_kind=LABEL_LIST_ITEM_KIND,
            item_id=VersionRef.parse(record.facts.label_list).item_id,
        )
    else:
        return False
    return await accounts.access.can(principal, Action.REVIEW_CHANGE, resource)


def knowledge_data_curation(project: ProjectId) -> ItemResource:
    """What a curator of the project's instance data curates (K-9a): its knowledge data."""
    return ItemResource(
        project_id=project,
        item_kind=ItemKindName(KNOWLEDGE_DATA_CURATION_KIND),
        item_id=ItemId.parse(str(project)),
    )
