"""One-time CQ imports reuse project change sets; main is never changed here."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.domain.change_sets import ChangeSetState
from dmw.content.project.competency_question_files import parse_competency_question
from dmw.content.project.edit_operations import CreateItem
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.project.project_repository import list_item_files
from dmw.content.project.question_imports import parse_question_export
from dmw.content.services.change_sets.edit_planning import NO_LIBRARY_PINS
from dmw.content.services.context import in_worker_thread
from dmw.content.versioning.blob_reads import required_blob
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from datetime import date

    from dmw.content.domain.project_items import ChangeSetView
    from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
    from dmw.content.services.context import ContentContext
    from dmw.content.services.project.project_content import ProjectContentService
    from dmw.kernel.ids import ProjectId, UserId


async def propose_question_import(  # noqa: PLR0913 - service dependencies and import facts
    context: ContentContext,
    project_content: ProjectContentService,
    change_sets: ProjectChangeSetService,
    *,
    project_id: ProjectId,
    actor: UserId,
    csv: str,
    export_date: date,
) -> ChangeSetView | None:
    questions = parse_question_export(csv, export_date)
    existing: set[str] = set()
    collection = await project_content.find_project_content(project_id)
    if collection is not None:
        main = await project_content.latest_version(project_id)
        heads = {main.commit}
        for state in (ChangeSetState.OPEN, ChangeSetState.SENT_BACK):
            records = await context.records.change_sets.list_for_collection(
                collection.collection_id,
                state,
                context.maximum_listed_items,
                with_pending_proposals=True,  # A pending one's questions count as proposed.
            )
            if len(records) == context.maximum_listed_items:
                raise DmwError(
                    ErrorCode.INVALID_VALUE, "Too many pending proposals to check safely."
                )
            for record in records:
                heads.add(await change_sets.displayed_head(record, collection))

        def read_original_ids() -> set[str]:
            store = context.open_store(collection.collection_id)
            ids: set[str] = set()
            for head in heads:
                for item in list_item_files(store, head):
                    if item.location.kind is ProjectItemKind.COMPETENCY_QUESTION:
                        question = parse_competency_question(required_blob(store, item.file.blob))
                        # A folded question counts as present: the question kept holds it.
                        for provenance in (
                            question.content.provenance,
                            *(folded.provenance for folded in question.content.folded),
                        ):
                            if provenance is not None:
                                ids.add(provenance.original_id)
            return ids

        existing = await in_worker_thread(read_original_ids)
    edits = tuple(
        CreateItem(content=question)
        for question in questions
        if question.provenance is not None and question.provenance.original_id not in existing
    )
    if not edits:
        return None
    return await change_sets.propose_change_set(
        project_id=project_id,
        title="Import competency questions from the CQ Manager",
        edits=edits,
        actor=actor,
        admit_pins=NO_LIBRARY_PINS,
    )
