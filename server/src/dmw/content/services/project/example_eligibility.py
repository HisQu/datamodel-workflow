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

Among several compatible versions of one source, only the newest counts (R7,
workflow-design-proposal.md 0.8): the one whose last change is latest in the label history.
Both listings, `eligible_examples` and `accepted_annotation_sets`, apply it, so no reader of
examples decides it again.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.project_items import FewShotExampleVersion
from dmw.content.process.artifacts import (
    AnnotationSetBasis,
    AnnotationSetFit,
    annotation_set_basis,
    documents_fit,
)
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.project_libraries import bindings_at
from dmw.content.services.process.version_catalog import searched_modules
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import SegmentRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from pydantic import JsonValue

    from dmw.content.process.bindings import ExampleCutOff
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.process_items import ProcessItemService
    from dmw.content.services.project.ontology import OntologyService
    from dmw.content.services.project.project_content import ProjectContentService
    from dmw.content.services.versions.version_labels import VersionLabelService
    from dmw.content.versions.label_history import LabelIndex
    from dmw.kernel.refs import CollectionVersionRef, GitObjectId


@final
class ExampleEligibility:
    __slots__ = ("_context", "_labels", "_ontology", "_process_items", "_project_content")

    def __init__(
        self,
        context: ContentContext,
        ontology: OntologyService,
        labels: VersionLabelService,
        project_content: ProjectContentService,
        process_items: ProcessItemService,
    ) -> None:
        self._context = context
        self._ontology = ontology
        self._labels = labels
        self._project_content = project_content
        self._process_items = process_items

    async def eligible_examples(
        self, content_version: CollectionVersionRef, tags: frozenset[str]
    ) -> list[VersionRef]:
        """The project's own few-shot examples at the content version that count and carry
        every one of `tags`, in listing order (examples of pinned libraries are not listed).
        The newest version per source is chosen first: tags narrow it and never bring back
        an older version (Sol r1 S1)."""
        found: list[tuple[VersionRef, _Source]] = []
        tagged: dict[VersionRef, frozenset[str]] = {}
        async for item in self._project_content.iter_items(content_version):
            if item.kind is not ProjectItemKind.FEW_SHOT_EXAMPLE:
                continue
            opened = await self._project_content.open_item(item.reference)
            if isinstance(opened, FewShotExampleVersion) and await self.eligible(
                content_version, opened
            ):
                found.append((item.reference, _example_source(opened.content.source)))
                tagged[item.reference] = frozenset(opened.content.tags)
        newest = await self._newest_per_source(content_version, found)
        return [reference for reference in newest if tags <= tagged[reference]]

    async def accepted_annotation_sets(
        self, content_version: CollectionVersionRef
    ) -> AsyncIterator[VersionRef]:
        """The annotation pool at the content version, in item order."""
        for choice in await self._annotation_sets(content_version, _NO_SUBJECT):
            if choice.fit is AnnotationSetFit.FITS:
                yield choice.reference

    async def annotation_set_choices(
        self, content_version: CollectionVersionRef, subject: frozenset[VersionRef]
    ) -> tuple[AnnotationSetChoice, ...]:
        """The sets a person may pick for an annotations input of a Run on `subject`'s
        document versions (#230): those on any of its documents, any version, each with its
        fit; the fitting first, then the rest, each group in item order. With no subject,
        every set."""
        items = {document.item_id for document in subject}
        found = [
            choice
            for choice in await self._annotation_sets(content_version, subject)
            if not items or items & {document.item_id for document in choice.basis.documents}
        ]
        return tuple(sorted(found, key=lambda choice: choice.fit is not AnnotationSetFit.FITS))

    async def annotation_set_value(
        self,
        content_version: CollectionVersionRef,
        reference: VersionRef,
        subject: frozenset[VersionRef],
    ) -> JsonValue:
        """The annotations of the set a person picked for an annotations input of a Run on
        `subject` (#230), read in its place before the step runs. Refuses a set the content
        version doesn't hold (`RESOURCE_NOT_FOUND`) and one that doesn't fit, with its fit
        (`INVALID_VALUE`)."""
        sets = await self._annotation_sets(content_version, subject)
        choice = next((found for found in sets if found.reference == reference), None)
        if choice is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "The content version holds no such annotation set.",
                details={"reference": str(reference)},
            )
        if choice.fit is not AnnotationSetFit.FITS:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "The annotation set does not fit this Run.",
                details={
                    "reference": str(reference),
                    "rule": "annotation_set",
                    "fit": choice.fit.value,
                },
            )
        content = (await self._process_items.open_artifact(reference)).content
        return content.get("annotations", []) if isinstance(content, dict) else []

    async def _annotation_sets(
        self, content_version: CollectionVersionRef, subject: frozenset[VersionRef]
    ) -> list[AnnotationSetChoice]:
        """Each `dmw-annotation-set/1` artifact at the content version, in item order, with its
        fit for a Run on `subject`: the one rule the pool and a picked set share. Of the sets
        that fit made from one source, only the newest does (R7); the others are superseded."""
        found: list[AnnotationSetChoice] = []
        async for reference in self._project_content.iter_item_references(
            content_version, ProjectItemKind.ARTIFACT
        ):
            basis = annotation_set_basis(await self._process_items.open_artifact(reference))
            if basis is None:
                continue
            if not await self._process_items.is_reviewed(reference, ProjectItemKind.ARTIFACT):
                fit = AnnotationSetFit.NOT_ACCEPTED
            else:
                fit = await self.label_list_fit(content_version, reference, basis.label_list)
            if fit is AnnotationSetFit.FITS and not documents_fit(basis, subject):
                fit = AnnotationSetFit.OTHER_DOCUMENTS
            found.append(AnnotationSetChoice(reference, basis, fit))
        fitting: list[tuple[VersionRef, _Source]] = [
            (
                choice.reference,
                tuple(sorted({str(item.item_id) for item in choice.basis.documents})),
            )
            for choice in found
            if choice.fit is AnnotationSetFit.FITS
        ]
        newest = set(await self._newest_per_source(content_version, fitting))
        return [
            choice
            if choice.fit is not AnnotationSetFit.FITS or choice.reference in newest
            else replace(choice, fit=AnnotationSetFit.SUPERSEDED)
            for choice in found
        ]

    async def _newest_per_source(
        self, content_version: CollectionVersionRef, found: list[tuple[VersionRef, _Source]]
    ) -> list[VersionRef]:
        """Of compatible examples made from one source, only the one last changed latest
        (R7); the rest in order. One without a source is its own. One without label history
        here, a library's, is kept: its own project decides (built provisionally)."""
        sources = [source for _, source in found if source is not None]
        if len(sources) == len(set(sources)):
            return [reference for reference, _ in found]
        index = await self._labels.index(content_version.collection_id)
        positions: dict[VersionRef, int] = {}
        for reference, _ in found:
            changed = last_change(index, reference.item_id, content_version.commit)
            if changed is not None:
                positions[reference] = _position(index, changed)
        newest: dict[tuple[str, ...], VersionRef] = {}
        for reference, source in found:
            if source is None or reference not in positions:
                continue
            best = newest.get(source)
            if best is None or positions[reference] >= positions[best]:
                newest[source] = reference
        return [
            reference
            for reference, source in found
            if source is None or reference not in positions or newest[source] == reference
        ]

    async def eligible(
        self, content_version: CollectionVersionRef, example: FewShotExampleVersion
    ) -> bool:
        if example.content.expected_violations:
            return False
        if await self._ontology.retired_terms_in(content_version, example.content.output_turtle):
            return False
        return await self._renewed(content_version, example.reference.item_id)

    async def label_list_fit(
        self,
        content_version: CollectionVersionRef,
        annotation_set: VersionRef,
        label_list: VersionRef,
    ) -> AnnotationSetFit:
        """An accepted annotation set counts when it was made with the label list version the
        content version holds (Q-43: examples are bound to the exact versions) and its last
        change is not older than the cut-off. Built provisionally, awaiting acceptance (G3)."""
        bound = await in_worker_thread(
            lambda: searched_modules(self._context, content_version).stored_item(
                (ProjectItemKind.LABEL_LIST,), label_list.item_id
            )
        )
        if bound != label_list:
            return AnnotationSetFit.OTHER_LABEL_LIST
        if not await self._renewed(content_version, annotation_set.item_id):
            return AnnotationSetFit.BEFORE_CUT_OFF
        return AnnotationSetFit.FITS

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


@dataclass(frozen=True, slots=True)
class AnnotationSetChoice:
    """An annotation set at a content version, what it was made from, and its fit."""

    reference: VersionRef
    basis: AnnotationSetBasis
    fit: AnnotationSetFit


_NO_SUBJECT: Final[frozenset[VersionRef]] = frozenset()


type _Source = tuple[str, ...] | None
"""What an example was made from: its document items (and segment path); `None` for none."""


def _example_source(source: str | None) -> _Source:
    """A few-shot example's `source`, a `SegmentRef` or a `VersionRef`, by document item."""
    if source is None:
        return None
    if "#" in source:
        segment = SegmentRef.parse(source)
        return (str(segment.document.item_id), str(segment.segment_path))
    return (str(VersionRef.parse(source).item_id),)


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
