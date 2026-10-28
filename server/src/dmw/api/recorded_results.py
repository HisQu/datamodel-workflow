"""Adapter from knowledge data (module D) to the port project content (module B) declares
for what is recorded on documents (`RecordedResults`; F88), so B imports nothing of D: each
proposed or accepted result as data attached to its documents."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.content.public.corpus import AttachedData, AttachedKind, AttachedState, LabelRef
from dmw.data import CurationState, model_terms_of
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data import ExtractionRecord, KnowledgeData
    from dmw.kernel.ids import ProjectId

_STATES = {
    CurationState.ACCEPTED: AttachedState.ACCEPTED,
    CurationState.PROPOSED: AttachedState.PROPOSED,
}


@final
class KnowledgeRecordedResults:
    __slots__ = ("_knowledge",)

    def __init__(self, knowledge: KnowledgeData) -> None:
        self._knowledge = knowledge

    async def attached_to_documents(self, project_id: ProjectId) -> Sequence[AttachedData]:
        records = await self._knowledge.extractions.attached_to_documents(project_id)
        return [_attached(record) for record in records]


def _attached(record: ExtractionRecord) -> AttachedData:
    facts = record.facts
    label_list = None if facts.label_list is None else VersionRef.parse(facts.label_list)
    return AttachedData(
        documents=frozenset(
            VersionRef.parse(document).item_id for document in facts.documents or (facts.document,)
        ),
        kind=AttachedKind.ANNOTATION if label_list is not None else AttachedKind.EXTRACTION_RESULT,
        state=_STATES[record.state],
        label_list=label_list,
        labels=(
            frozenset()
            if label_list is None
            else frozenset(LabelRef(label_list.item_id, label.key) for label in facts.labels)
        ),
        terms=frozenset(term.value for term in model_terms_of(facts)),
    )
