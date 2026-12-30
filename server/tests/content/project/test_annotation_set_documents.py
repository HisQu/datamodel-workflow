"""Spec: content.md, "Provided interface", `document_annotations.documents_of_set`: the documents
an annotation set names are the holding project's own, whichever project reads the set. Any other
gets the refusal of a document that does not exist, naming only the reference, before one of the
set's documents is opened. Both readers of a set's text keep it: the few-shot examples of a prompt
and the unit text a tool reads. Real services over real repositories, records in memory; fictional
content only."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.bindings import ModuleKind
from dmw.content.public.corpus import CorpusImportRequest, ImportMode
from dmw.content.public.process import (
    ANNOTATION_SET_SCHEMA,
    ArtifactContent,
    FewShotExamplesSelector,
    PinnedExamples,
    PinnedItemSelector,
)
from dmw.content.public.project import CreateItem, ProjectItemKind
from dmw.content.versioning.pygit2_store import Pygit2VersionStore, Pygit2VersionStoreProvider
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId
from dmw.kernel.refs import VersionRef
from dmw.threads.frozen_scopes.resolution import item_text
from dmw.threads.preparation.few_shot_examples import AnnotationSetExample, FewShotExampleReader
from tests.content.fictional_corpora import FLAT_RECORDS, FLAT_SEGMENTATION
from tests.content.fictional_definitions import LABELS, new_reference
from tests.content.process.test_project_libraries import AUTHOR, bindings_artifact, merged

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from dmw.content import ContentModule
    from dmw.kernel.ids import CollectionId
    from dmw.kernel.refs import GitObjectId

UNUSED: Final = "e" * 40
SET_NAME: Final = "Fictional annotations"
FIRST_TEXT, SECOND_TEXT = (record.text for record in FLAT_RECORDS)


@dataclass(frozen=True, slots=True)
class Holding:
    """A project with a corpus of two documents and a label list."""

    project: ProjectId
    corpus: CollectionId
    first: str
    second: str
    labels: str


async def _holding(content: ContentModule, module: ModuleKind = ModuleKind.PROJECT) -> Holding:
    project = ProjectId.generate()
    if module is ModuleKind.LIBRARY:
        await merged(content, project, [CreateItem(bindings_artifact(module))])
    view = await merged(content, project, [CreateItem(LABELS)])
    corpus = await content.corpora.create_corpus(
        project_id=project, name="Notes", segmentation=FLAT_SEGMENTATION, actor=AUTHOR
    )
    corpus_id = corpus.record.collection_id
    filled = await content.corpora.import_documents(
        corpus_id=corpus_id,
        request=CorpusImportRequest(
            records=FLAT_RECORDS, mode=ImportMode.UPSERT, segmentation=None
        ),
        expected_version=None,
        actor=AUTHOR,
    )
    listing = await content.corpora.list_documents(filled.version, offset=0, limit=10)
    documents = {entry.key: str(entry.reference) for entry in listing.documents}
    first, second = (documents[record.key] for record in FLAT_RECORDS)
    labels = new_reference(view, ProjectItemKind.LABEL_LIST, LABELS.name)
    return Holding(project, corpus_id, first, second, labels)


async def _set_over(content: ContentModule, holder: Holding, *documents: str) -> VersionRef:
    """An annotation set merged into the holder's content that names these documents."""
    artifact = ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": SET_NAME,
            "media_type": "application/json",
            "schema": ANNOTATION_SET_SCHEMA,
            "derived_from": [],
            "content": {
                "document": documents[0],
                "documents": list(documents) if len(documents) > 1 else [],
                "label_list": holder.labels,
                "annotations": [],
            },
        }
    )
    view = await merged(content, holder.project, [CreateItem(artifact)])
    return VersionRef.parse(new_reference(view, ProjectItemKind.ARTIFACT, SET_NAME))


async def _as_example(content: ContentModule, project: ProjectId, reference: VersionRef) -> str:
    """The set's source text as an example in a prompt of a Run of `project`."""
    selector = FewShotExamplesSelector(
        kind="few_shot_examples",
        version=1,
        examples=PinnedExamples(
            source="items", items=(PinnedItemSelector(version=str(reference)),)
        ),
        maximum_examples=1,
        include_notes=False,
    )
    version = await content.project_content.latest_version(project)
    (example,) = await FewShotExampleReader(content).examples(version, selector, None)
    assert isinstance(example, AnnotationSetExample)
    return example.source_text


async def _as_unit(content: ContentModule, _project: ProjectId, reference: VersionRef) -> str:
    """The set's text as a unit a tool reads."""
    return await item_text(content, reference)


type Reader = Callable[[ContentModule, ProjectId, VersionRef], Awaitable[str]]
EACH_READER: Final = pytest.mark.parametrize("reader", [_as_example, _as_unit])


class Reads:
    """The repositories opened and the blobs read since the last `clear`."""

    def __init__(self, patch: pytest.MonkeyPatch) -> None:
        self.opened: set[CollectionId] = set()
        self.blobs: set[GitObjectId] = set()
        real_open, real_read = Pygit2VersionStoreProvider.open, Pygit2VersionStore.read_blob

        def opening(
            provider: Pygit2VersionStoreProvider, collection_id: CollectionId
        ) -> Pygit2VersionStore:
            self.opened.add(collection_id)
            return real_open(provider, collection_id)

        def reading(store: Pygit2VersionStore, blob: GitObjectId) -> bytes | None:
            self.blobs.add(blob)
            return real_read(store, blob)

        patch.setattr(Pygit2VersionStoreProvider, "open", opening)
        patch.setattr(Pygit2VersionStore, "read_blob", reading)

    def clear(self) -> None:
        self.opened.clear()
        self.blobs.clear()


@pytest.fixture
def reads(monkeypatch: pytest.MonkeyPatch) -> Reads:
    return Reads(monkeypatch)


async def _refusal(reading: Awaitable[str], named: str) -> str:
    with pytest.raises(DmwError) as refused:
        await reading
    assert refused.value.code is ErrorCode.RESOURCE_NOT_FOUND
    assert refused.value.details == {"resource_kind": "item_version", "reference": named}
    return str(refused.value)


@EACH_READER
@pytest.mark.asyncio
async def test_a_set_gives_the_text_of_the_documents_of_its_own_project(
    content_module: ContentModule, reader: Reader
) -> None:
    own = await _holding(content_module)
    alone = await _set_over(content_module, own, own.second)
    several = await _set_over(content_module, own, own.second, own.first)

    assert await reader(content_module, own.project, alone) == SECOND_TEXT
    assert await reader(content_module, own.project, several) == f"{SECOND_TEXT}\n\n{FIRST_TEXT}"

    # The corpus moves on: its latest version has the first document changed and the second removed.
    changed = FLAT_RECORDS[0].model_copy(update={"text": "The first note, rewritten."})
    request = CorpusImportRequest(
        records=(changed,), mode=ImportMode.REPLACE_ALL, segmentation=None
    )
    await content_module.corpora.import_documents(
        corpus_id=own.corpus, request=request, expected_version=None, actor=AUTHOR
    )
    assert await reader(content_module, own.project, several) == f"{SECOND_TEXT}\n\n{FIRST_TEXT}"


@EACH_READER
@pytest.mark.asyncio
async def test_every_document_the_holding_project_does_not_have_gets_one_refusal_unopened(
    content_module: ContentModule, reads: Reads, reader: Reader
) -> None:
    content = content_module
    own, other = await _holding(content), await _holding(content)
    held_in = (await content.project_content.project_content(own.project)).collection_id
    never = f"{ItemId.generate()}@{UNUSED}"
    told: set[str] = set()
    for named in (other.first, never, own.labels, other.labels):
        for documents in ((named,), (own.first, named)):
            reference = await _set_over(content, own, *documents)
            reads.clear()
            told.add(await _refusal(reader(content, own.project, reference), named))
            assert reads.opened == {held_in}
            assert reads.blobs.isdisjoint(VersionRef.parse(each).version for each in documents)
    # Whether the project's own document has a version is read from its own corpus.
    no_version = f"{VersionRef.parse(own.first).item_id}@{UNUSED}"
    reference = await _set_over(content, own, no_version)
    reads.clear()
    told.add(await _refusal(reader(content, own.project, reference), no_version))
    assert reads.opened == {held_in, own.corpus}
    assert len(told) == 1


@EACH_READER
@pytest.mark.asyncio
async def test_a_pinned_librarys_set_is_read_over_the_librarys_documents_only(
    content_module: ContentModule, reads: Reads, reader: Reader
) -> None:
    content = content_module
    own, library = await _holding(content), await _holding(content, ModuleKind.LIBRARY)
    over_its_own = await _set_over(content, library, library.first)
    over_the_readers = await _set_over(content, library, own.first)
    pinned = await content.project_content.latest_version(library.project)
    pin = bindings_artifact(ModuleKind.PROJECT, libraries={str(library.project): str(pinned)})
    await merged(content, own.project, [CreateItem(pin)])

    assert await reader(content, own.project, over_its_own) == FIRST_TEXT
    reads.clear()
    await _refusal(reader(content, own.project, over_the_readers), own.first)
    assert own.corpus not in reads.opened
