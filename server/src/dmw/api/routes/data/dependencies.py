"""FastAPI dependencies of the knowledge-data routes, and their permission checks
(knowledge-data.md, Provided interface).

Module D checks no permissions; these routes ask module A first. A result or dataset in a
project the caller may not read is reported as not found. Accepting or rejecting a result
needs `review_change` on its label list or the project knowledge-data scope (K-9a).

No `from __future__ import annotations`: FastAPI reads these annotations at runtime.
"""

from dataclasses import dataclass
from typing import Annotated, Final

from fastapi import Depends, Request

from dmw.accounts import (
    AccountsModule,
    Action,
    ItemKindName,
    ItemResource,
    Principal,
    ProjectResource,
)
from dmw.api.content_reads import ContentReads
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.resources import application_resources
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentPrincipal,
)
from dmw.api.run_reading import readable_run
from dmw.content import ContentModule
from dmw.content.public.versioning import ChangeSetRecord, ChangeSetState
from dmw.data import (
    KNOWLEDGE_DATA_CURATION_KIND,
    CurationDecision,
    CurationDecisionId,
    DatasetId,
    DatasetRecord,
    ExtractionRecord,
    KnowledgeData,
    MergeFacts,
    ResultReference,
    RunFacts,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, ItemId, ProjectId, ThreadId
from dmw.kernel.refs import VersionRef
from dmw.threads import ThreadRecord, ThreadsModule

LABEL_LIST_ITEM_KIND: Final = ItemKindName("label_list")

DATA_READ_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    **AUTHENTICATED_ROUTE_RESPONSES,
    400: problem_response_documentation("`invalid_identifier` or `invalid_version_reference`."),
    404: problem_response_documentation(
        "`resource_not_found`: extraction, dataset, dataset_version, export or export_target."
    ),
}
DATA_WRITE_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    **DATA_READ_RESPONSES,
    409: problem_response_documentation(
        "`illegal_state_transition`, `correction_base_stale`, `dataset_version_conflict` (with "
        "`details.latest_version`), `dataset_version_unchecked` (an export of a version without "
        "a passing check report), `export_target_changed` or `idempotency_key_conflict`."
    ),
    413: problem_response_documentation("`content_limit_exceeded`."),
    422: problem_response_documentation(
        "`request_validation_failed`, `invalid_value`, `dataset_member_invalid`, "
        "`dataset_checks_failed` (with the release's check report in `details.checks`) or "
        "`output_invalid`."
    ),
}


async def knowledge_data(request: Request) -> KnowledgeData:
    return application_resources(request).knowledge


Knowledge = Annotated[KnowledgeData, Depends(knowledge_data)]


@dataclass(frozen=True, slots=True)
class DataCaller:
    """Who calls, what they may do, and knowledge data."""

    principal: Principal
    accounts: AccountsModule
    knowledge: KnowledgeData
    threads: ThreadsModule
    """For the facts of a Thread output recorded again on request (K-2), and of a run."""
    content: ContentModule
    """For the facts of a merged change set."""

    async def require(self, action: Action, project_id: ProjectId) -> None:
        await self.accounts.access.require(self.principal, action, ProjectResource(project_id))

    async def may(self, action: Action, project_id: ProjectId) -> bool:
        return await self.accounts.access.can(self.principal, action, ProjectResource(project_id))

    async def extraction(self, source: ResultReference, action: Action) -> ExtractionRecord:
        """The result, if the caller may take `action` in its project."""
        record = await self.knowledge.extractions.view(source)
        project_id = ProjectId.parse(record.facts.project_id)
        if not await self.may(Action.READ_PROJECT, project_id):
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No extraction result comes from this Thread entry.",
                details={"resource_kind": "extraction", "extraction": str(source)},
            )
        await self.require(action, project_id)
        return record

    async def curation_decision(
        self, decision_id: CurationDecisionId
    ) -> tuple[ExtractionRecord, CurationDecision]:
        """The result and its curation decision, if the caller may read its project."""
        record, decision = await self.knowledge.extractions.decision(decision_id)
        project_id = ProjectId.parse(record.facts.project_id)
        if not await self.may(Action.READ_PROJECT, project_id):
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No curation decision has this ID.",
                details={"resource_kind": "curation_decision", "decision_id": str(decision_id)},
            )
        return record, decision

    async def run(self, thread_id: ThreadId) -> ThreadRecord:
        """The Run, if the caller may read it (`readable_run`); otherwise not found."""
        return await readable_run(self.accounts, self.threads, self.principal, thread_id)

    async def run_facts(self, thread_id: ThreadId) -> RunFacts:
        """The Thread's facts as a run, if the caller may read the Run."""
        await self.run(thread_id)
        return await self.threads.knowledge.handoff.run_facts(thread_id)

    async def change_set(self, change_set_id: ChangeSetId) -> tuple[ChangeSetRecord, ProjectId]:
        """The change set's record and project, if the caller may read that project; access
        is checked on the record alone, before anything else is read."""
        reads = self.content.project_change_sets
        record, collection = await reads.project_change_set(change_set_id)
        if not await self.may(Action.READ_PROJECT, collection.project_id):
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No change set has this ID.",
                details={"resource_kind": "change_set", "change_set_id": str(change_set_id)},
            )
        return record, collection.project_id

    async def merge_facts(self, change_set_id: ChangeSetId) -> MergeFacts | None:
        """The facts of the change set's merge, if the caller may read its project; `None`
        while it is not merged."""
        record, project_id = await self.change_set(change_set_id)
        if record.state is not ChangeSetState.MERGED:
            return None
        reads = self.content.project_change_sets
        check_run = await reads.merged_head_check_run(record)
        merge, approvals = await reads.merged_head_decisions(record)
        decisions = (*approvals, *(() if merge is None else (merge,)))
        changed = await reads.touched_items(record.change_set_id)
        at_head = await reads.versions_at_merged_head(
            record,
            {*changed, *(item for decision in decisions for item in decision.covered_items)},
        )
        return MergeFacts.of(record, project_id, check_run, approvals, merge=merge, at_head=at_head)

    async def curates(self, record: ExtractionRecord) -> bool:
        return await principal_curates(self.accounts, self.principal, record)

    async def dataset(self, dataset_id: DatasetId, action: Action) -> DatasetRecord:
        """The dataset, if the caller may take `action` in its project."""
        record = await self.knowledge.datasets.record(dataset_id)
        project_id = ProjectId.parse(record.project_id)
        if not await self.may(Action.READ_PROJECT, project_id):
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No dataset has this ID.",
                details={"resource_kind": "dataset", "dataset_id": str(dataset_id)},
            )
        await self.require(action, project_id)
        return record


async def data_caller(
    request: Request, principal: CurrentPrincipal, accounts: Accounts, knowledge: Knowledge
) -> DataCaller:
    return DataCaller(
        principal=principal,
        accounts=accounts,
        knowledge=knowledge,
        threads=application_resources(request).threads,
        content=application_resources(request).content,
    )


Caller = Annotated[DataCaller, Depends(data_caller)]


async def content_reads(request: Request, caller: Caller) -> ContentReads:
    return ContentReads(
        principal=caller.principal,
        accounts=caller.accounts,
        content=application_resources(request).content,
    )


ContentReader = Annotated[ContentReads, Depends(content_reads)]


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
