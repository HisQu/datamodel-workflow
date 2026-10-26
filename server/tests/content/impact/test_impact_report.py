"""M3-3: the impact report of a corpus change set classifies what rests on the changed text."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.domain.change_sets import ChangeSetOrigin
from dmw.content.domain.project_items import FewShotExampleVersion
from dmw.content.public.corpus import CorpusImportRecord, CorpusImportRequest, ImportMode
from dmw.content.public.project import FewShotExampleContent
from dmw.content.services.corpus.impact import Dependent, FewShotDependents
from dmw.content.versioning.pygit2_store import Pygit2VersionStore
from dmw.kernel.anchor_impact import AnchorImpact
from dmw.kernel.ids import ItemId, ProjectId, UserId
from dmw.kernel.refs import GitObjectId, SegmentPath, SegmentRef, VersionRef
from tests.content.corpus.test_corpus_segment_changes import NEW_TEXT, OLD_TEXT, PROVENANCE
from tests.content.fictional_corpora import REGISTER_SEGMENTATION

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Sequence

    from dmw.content import ContentModule
    from dmw.content.public.reviews import ImpactDecision
    from dmw.content.public.services import ImpactReport

pytestmark = pytest.mark.asyncio

PROJECT = ProjectId.generate()
ACTOR = UserId.generate()


class _FakeSource:
    """Dependents of a fictional module, built from the old document the test imported."""

    def __init__(self) -> None:
        self.dependents: list[Dependent] = []
        self.asked_about: frozenset[VersionRef] = frozenset()

    async def dependents_of(
        self, project_id: ProjectId, documents: frozenset[VersionRef]
    ) -> list[Dependent]:
        assert project_id == PROJECT
        self.asked_about = documents
        return self.dependents

    async def apply(self, decisions: Sequence[ImpactDecision], report: ImpactReport) -> None:
        pass


async def test_anchors_on_changed_text_are_classified_and_untouched_documents_are_absent(
    content_module: ContentModule,
) -> None:
    corpora = content_module.corpora
    overview = await corpora.create_corpus(
        project_id=PROJECT, name="Register", segmentation=REGISTER_SEGMENTATION, actor=ACTOR
    )
    corpus_id = overview.record.collection_id
    await corpora.import_documents(
        corpus_id=corpus_id,
        actor=ACTOR,
        expected_version=None,
        request=CorpusImportRequest(
            (
                CorpusImportRecord(key="changes", text=OLD_TEXT),
                CorpusImportRecord(key="untouched", text="Another register.\n1. Kept."),
            ),
            ImportMode.REPLACE_ALL,
            None,
        ),
    )
    view = await content_module.corpus_change_sets.propose_import(
        corpus_id=corpus_id,
        actor=ACTOR,
        title="Fictional update",
        request=CorpusImportRequest(
            (
                CorpusImportRecord(key="changes", text=NEW_TEXT),
                CorpusImportRecord(key="untouched", text="Another register.\n1. Kept."),
            ),
            ImportMode.REPLACE_ALL,
            None,
        ),
        origin=ChangeSetOrigin(()),
        provenance=PROVENANCE,
    )
    assert view is not None
    (changed,) = [d for d in view.documents if d.key == "changes"]
    assert changed.old_reference is not None

    def segment(path: str) -> SegmentRef:
        return SegmentRef(changed.old_reference, SegmentPath.parse(path))  # type: ignore[arg-type]

    source = _FakeSource()
    source.dependents = [
        Dependent("data", "result", "r-changed", segment("subentry.1"), "Granted."),
        Dependent("data", "result", "r-unchanged", segment("subentry.2"), "Unchanged."),
        Dependent("threads", "thread_subject", "t-whole", changed.old_reference, "2. Unchanged."),
        Dependent("data", "result", "r-no-quote", segment("subentry.1"), None),
    ]
    content_module.impact.add_source(source)

    report = await content_module.impact.report(view.record.change_set_id)

    assert source.asked_about == {changed.old_reference}, "only changed documents are asked about"
    by_identifier = {f.dependent.identifier: f.impact for f in report.findings}
    assert by_identifier == {
        "r-changed": AnchorImpact.CHANGED,
        "r-unchanged": AnchorImpact.UNCHANGED,
        "t-whole": AnchorImpact.MOVED,
        "r-no-quote": AnchorImpact.CHANGED,
    }
    assert report.counts[AnchorImpact.CHANGED] == 2
    assert {f.dependent.identifier for f in report.needs_review} == {"r-changed", "r-no-quote"}
    assert report.documents_changed == 1
    assert report.head == view.head


class _FakeProjectContent:
    """Just enough of the project content service for module B's few-shot dependents."""

    def __init__(self, examples: dict[VersionRef, FewShotExampleContent]) -> None:
        self._examples = examples

    async def find_project_content(self, project_id: ProjectId) -> object:  # noqa: ARG002
        return object()

    async def latest_version(self, project_id: ProjectId) -> object:  # noqa: ARG002
        return object()

    async def iter_item_references(
        self,
        version: object,  # noqa: ARG002
        kind: object,  # noqa: ARG002
    ) -> AsyncIterator[VersionRef]:
        for reference in self._examples:
            yield reference

    async def open_item(self, reference: VersionRef) -> FewShotExampleVersion:
        return FewShotExampleVersion(reference, self._examples[reference])


def _example(source: str | None) -> FewShotExampleContent:
    return FewShotExampleContent(
        kind="few_shot_example",
        name="Fictional example",
        input_text="Granted.",
        source=source,
        output_turtle="",
        notes="",
        tags=(),
    )


async def test_few_shot_examples_that_name_a_changed_document_are_its_dependents() -> None:
    item = ItemId.generate()
    old_document = VersionRef(item, GitObjectId.parse("1" * 40))
    other_document = VersionRef(ItemId.generate(), GitObjectId.parse("2" * 40))
    segment = SegmentRef(old_document, SegmentPath.parse("subentry.1"))
    examples = {
        VersionRef(ItemId.generate(), GitObjectId.parse("3" * 40)): _example(str(segment)),
        VersionRef(ItemId.generate(), GitObjectId.parse("4" * 40)): _example(str(old_document)),
        VersionRef(ItemId.generate(), GitObjectId.parse("5" * 40)): _example(str(other_document)),
        VersionRef(ItemId.generate(), GitObjectId.parse("6" * 40)): _example(None),
    }
    source = FewShotDependents(_FakeProjectContent(examples), None, None)  # type: ignore[arg-type]

    found = await source.dependents_of(PROJECT, frozenset({old_document}))

    assert sorted(str(d.anchor) for d in found) == sorted([str(segment), str(old_document)])
    assert {(d.module, d.kind, d.quote) for d in found} == {
        ("content", "few_shot_example", "Granted.")
    }


async def test_impact_scan_does_not_read_bodies_of_unreferenced_import_documents(
    content_module: ContentModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Spec: M3-9-C6 needs a full-corpus scan bounded by metadata and affected anchors."""
    overview = await content_module.corpora.create_corpus(
        project_id=PROJECT,
        name="Fictional large import",
        actor=ACTOR,
        segmentation=REGISTER_SEGMENTATION,
    )
    corpus_id = overview.record.collection_id
    await content_module.corpora.import_documents(
        corpus_id=corpus_id,
        actor=ACTOR,
        expected_version=None,
        request=CorpusImportRequest(
            (CorpusImportRecord(key="old", text="Before."),), ImportMode.UPSERT, None
        ),
    )
    view = await content_module.corpus_change_sets.propose_import(
        corpus_id=corpus_id,
        actor=ACTOR,
        title="Fictional replacement",
        request=CorpusImportRequest(
            tuple(CorpusImportRecord(key=f"new-{i}", text=f"Fictional {i}.") for i in range(1001)),
            ImportMode.REPLACE_ALL,
            None,
        ),
        origin=ChangeSetOrigin(()),
        provenance=PROVENANCE,
    )
    assert view is not None
    reads = 0
    original = Pygit2VersionStore.read_blob

    def counted(store: Pygit2VersionStore, blob: GitObjectId) -> bytes | None:
        nonlocal reads
        reads += 1
        return original(store, blob)

    monkeypatch.setattr(Pygit2VersionStore, "read_blob", counted)
    source = _FakeSource()
    content_module.impact.add_source(source)
    report = await content_module.impact.report(view.record.change_set_id)
    assert report.documents_changed == 1, "additions cannot invalidate existing anchors"
    assert len(source.asked_about) == 1
    assert report.findings == ()
    assert reads <= 3, "only the review's first row and two manifests need bodies"
