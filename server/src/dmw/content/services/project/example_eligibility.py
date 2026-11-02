"""Which accepted examples still count at a content version (vector-search.md V-7): one
owner for every path that lists examples (the frozen source scope and the tagged
`few_shot_examples@1` source). Q-OS-5, accepted by Johannes, 2026-10-27.

An example does not count when it is test data that must fail (X-05: its output is wrong on
purpose), when its output uses a term the version marks `owl:deprecated`, or when the
project's bindings set an `example_cut_off` and the example was last changed before the
merge of that labelled module version (ADR-0033 labels; v1's `min_example_version`).

The annotation pool (workflow-design-proposal.md 0.4, vector-search.md V-1) is the
`dmw-annotation-set/1` artifacts merged into `main` at the content version that count: made
with the label list version the content version holds, under the same cut-off. A draft in an
open change set never counts. Built provisionally, awaiting acceptance (G3).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.content.process.artifacts import ANNOTATION_SET_SCHEMA
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.project_libraries import bindings_at, searched_modules
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from dmw.content.domain.project_items import FewShotExampleVersion
    from dmw.content.process.bindings import ExampleCutOff
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.process_items import ProcessItemService
    from dmw.content.services.project.ontology import OntologyService
    from dmw.content.services.project.project_content import ProjectContentService
    from dmw.content.services.versions.version_labels import VersionLabelService
    from dmw.content.versions.label_history import LabelIndex
    from dmw.kernel.refs import CollectionVersionRef, GitObjectId


@dataclass(frozen=True, slots=True)
class AcceptedAnnotationSet:
    """One set of the annotation pool: its version and the documents it annotates."""

    reference: VersionRef
    documents: tuple[VersionRef, ...]


@final
class ExampleEligibility:
    __slots__ = ("_context", "_labels", "_ontology", "_process_items", "_project_content")

    def __init__(
        self,
        context: ContentContext,
        ontology: OntologyService,
        labels: VersionLabelService,
        *,
        project_content: ProjectContentService,
        process_items: ProcessItemService,
    ) -> None:
        self._context = context
        self._ontology = ontology
        self._labels = labels
        self._project_content = project_content
        self._process_items = process_items

    async def accepted_annotation_sets(
        self, content_version: CollectionVersionRef
    ) -> AsyncIterator[AcceptedAnnotationSet]:
        """The annotation pool at the content version, in item order."""
        async for reference in self._project_content.iter_item_references(
            content_version, ProjectItemKind.ARTIFACT
        ):
            artifact = await self._process_items.open_artifact(reference)
            content = artifact.content
            if artifact.schema_name != ANNOTATION_SET_SCHEMA or not isinstance(content, dict):
                continue
            label_list, document = content.get("label_list"), content.get("document")
            documents = content.get("documents") or [document]
            if not isinstance(label_list, str) or not isinstance(documents, list):
                continue
            if not await self._process_items.is_reviewed(reference, ProjectItemKind.ARTIFACT):
                continue  # a draft in an open change set is never accepted
            if await self.annotation_set_eligible(
                content_version, reference, VersionRef.parse(label_list)
            ):
                yield AcceptedAnnotationSet(
                    reference=reference,
                    documents=tuple(VersionRef.parse(str(each)) for each in documents),
                )

    async def eligible(
        self, content_version: CollectionVersionRef, example: FewShotExampleVersion
    ) -> bool:
        if example.content.expected_violations:
            return False
        if await self._ontology.retired_terms_in(content_version, example.content.output_turtle):
            return False
        return await self._renewed(content_version, example.reference.item_id)

    async def annotation_set_eligible(
        self,
        content_version: CollectionVersionRef,
        annotation_set: VersionRef,
        label_list: VersionRef,
    ) -> bool:
        """An accepted annotation set counts when it was made with the label list version the
        content version holds (Q-43: examples are bound to the exact versions) and its last
        change is not older than the cut-off. Built provisionally, awaiting acceptance (G3)."""
        bound = await in_worker_thread(
            lambda: searched_modules(self._context, content_version).stored_item(
                (ProjectItemKind.LABEL_LIST,), label_list.item_id
            )
        )
        if bound != label_list:
            return False
        return await self._renewed(content_version, annotation_set.item_id)

    async def _renewed(self, content_version: CollectionVersionRef, item_id: ItemId) -> bool:
        """Whether the example's last change is at or after the project's cut-off, if any."""
        found = await in_worker_thread(lambda: bindings_at(self._context, content_version))
        cut_off = None if found is None else found.bindings.example_cut_off
        if cut_off is None:
            return True
        index = await self._labels.index(content_version.collection_id)
        changed = last_change(index, item_id, content_version.commit)
        if changed is None:
            return True  # not this project's example (a library's): its own project decides
        return _position(index, changed) >= _position(index, _cut_off_commit(index, cut_off))


def last_change(index: LabelIndex, item_id: ItemId, at: GitObjectId) -> GitObjectId | None:
    """The commit of the item's last labelled change at or before `at`. Not `by_blob`, which
    keeps a blob's first label: an item changed and changed back was last changed later."""
    bound = _position(index, at)
    changes = [
        label for label in index.items.get(item_id, []) if _position(index, label.commit) <= bound
    ]
    return changes[-1].commit if changes else None


def _cut_off_commit(index: LabelIndex, cut_off: ExampleCutOff) -> GitObjectId:
    for label in index.items.get(ItemId.parse(cut_off.module), []):
        if str(label.version) == cut_off.version:
            return label.commit
    raise DmwError(
        ErrorCode.INVALID_VALUE,
        "The example cut-off names a module version that has no such label.",
        details={
            "setting": "example_cut_off",
            "module": cut_off.module,
            "version": cut_off.version,
        },
    )


def _position(index: LabelIndex, commit: GitObjectId) -> int:
    """The commit's place in the main branch's history, by the whole collection's labels."""
    label = index.by_commit.get(commit)
    return len(index.whole) if label is None else index.whole.index(label)
