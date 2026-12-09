"""A curator's import of a newer upstream version pins new files and retires the items they
replace in the same change set (built provisionally 2026-12-09): a new worked example takes its
input from the corpus entry it names, a new shapes graph its file, and a replaced example leaves
the project with its pin; the next import follows the new files, keeping a curator's edit beside
the file, and a skill finds every pinned example by its tag. All data is fictional; the
upstream is a local repository."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.project.item_contents import FewShotExampleContent, ShapesContent
from dmw.content.project.item_files import read_item_file
from dmw.content.public.corpus import CorpusImportRequest, ImportMode
from dmw.content.public.process import ArtifactContent
from dmw.content.public.project import CreateItem, ProjectItemKind, ReplaceItem
from dmw.content.public.reviews import pin_changes
from dmw.content.term_alignment.upstream_items import UPSTREAM_EXAMPLE_TAG
from dmw.content.term_alignment.upstream_modules import UPSTREAM_MODULES_SCHEMA, UpstreamModules
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId
from tests.content.fictional_corpora import REGISTER_RECORDS, REGISTER_SEGMENTATION
from tests.content.process.test_project_libraries import merged
from tests.content.term_alignment.upstream_follow_support import (
    PATH,
    PERSON,
    _followed,
    _merge,
    _pinned_project,
    settings,  # noqa: F401 - the fixture that allows a local upstream
)
from tests.source_control.git_harness import GitUpstream

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.project.item_contents import AnyItemContent
    from dmw.content.public.project import ChangeSetView
    from dmw.kernel.ids import ProjectId
    from dmw.kernel.refs import CollectionVersionRef

pytestmark = pytest.mark.asyncio

EXAMPLE_PATH: Final = "src/mockup/run.ttl"
SHAPES_PATH: Final = "src/shapes/extraction.ttl"
EXAMPLE: Final = "<https://example.invalid/fictional/run#claim> a <https://example.invalid/C> .\n"
SHAPES: Final = (
    "@prefix sh: <http://www.w3.org/ns/shacl#> .\n"
    "<https://example.invalid/shapes#S> a sh:NodeShape .\n"
)


async def _corpus(content: ContentModule, project: ProjectId) -> CollectionVersionRef:
    corpus = await content.corpora.create_corpus(
        project_id=project,
        name="Fictional register",
        segmentation=REGISTER_SEGMENTATION,
        actor=PERSON,
    )
    imported = await content.corpora.import_documents(
        corpus_id=corpus.record.collection_id,
        request=CorpusImportRequest(
            records=REGISTER_RECORDS, mode=ImportMode.REPLACE_ALL, segmentation=None
        ),
        expected_version=None,
        actor=PERSON,
    )
    return imported.version


async def _old_example(content: ContentModule, project: ProjectId) -> ItemId:
    item = ItemId.generate()
    old = FewShotExampleContent(
        kind="few_shot_example",
        name="A constructed fictional vita",
        input_text="Fictional entry.",
        source=None,
        output_turtle="",
        notes="",
        tags=(),
    )
    await merged(content, project, [CreateItem(old, item_id=item)])
    return item


async def _import(
    content: ContentModule,
    project: ProjectId,
    upstream: GitUpstream,
    corpus: CollectionVersionRef,
    *,
    added: str,
    retired: str,
) -> ChangeSetView | None:
    version = await content.project_content.latest_version(project)
    return await content.upstream_imports.proposed_update(
        project,
        version,
        f"{Path(upstream.remote).as_uri()} main",
        actor=PERSON,
        person=PERSON,
        changes=pin_changes(added, retired),
        corpus=corpus,
    )


async def _written(content: ContentModule, view: ChangeSetView) -> dict[str, AnyItemContent]:
    """The items the change set writes, by item ID; a removed item maps to nothing."""
    return {
        str(item.item_id): read_item_file(await content.project_content.item_file(item.new)).content
        for item in view.diff.items
        if item.new is not None
    }


async def test_new_files_are_pinned_and_replaced_items_retired_in_one_change_set(
    content_module: ContentModule, tmp_path: Path
) -> None:
    upstream = GitUpstream(tmp_path / "upstream")
    project, _module = await _pinned_project(content_module, upstream)
    corpus = await _corpus(content_module, project)
    old = await _old_example(content_module, project)
    entry = await content_module.corpora.find_document_by_key(corpus, "1/3")
    assert entry is not None
    upstream.commit("main", {EXAMPLE_PATH: EXAMPLE.encode(), SHAPES_PATH: SHAPES.encode()})

    view = await _import(
        content_module,
        project,
        upstream,
        corpus,
        added=f"{EXAMPLE_PATH} as example for 1/3\n{SHAPES_PATH} as shapes",
        retired=str(old),
    )

    assert view is not None
    removed = [item for item in view.diff.items if item.new is None]
    assert [str(item.item_id) for item in removed] == [str(old)], "the old example retires"
    items = await _written(content_module, view)
    ((example_id, example),) = [
        (key, item) for key, item in items.items() if isinstance(item, FewShotExampleContent)
    ]
    (shapes,) = [item for item in items.values() if isinstance(item, ShapesContent)]
    assert example.output_turtle.strip()
    assert example.input_text == entry.document.text
    assert example.source == str(entry.reference), "the input is the entry it names"
    assert example.tags == (UPSTREAM_EXAMPLE_TAG,)
    assert "NodeShape" in shapes.turtle
    await _merge(content_module, view)
    merged_version = await content_module.project_content.latest_version(project)
    hits = await content_module.process_discovery.find(
        merged_version, UPSTREAM_EXAMPLE_TAG, kinds=[ProjectItemKind.FEW_SHOT_EXAMPLE]
    )
    assert [str(hit.item.reference.item_id) for hit in hits] == [example_id], (
        "a skill finds every pinned example by its tag"
    )
    renamed = example.model_copy(update={"name": "A curator's name for the run"})
    await merged(content_module, project, [ReplaceItem(ItemId.parse(example_id), renamed)])

    upstream.commit("main", {EXAMPLE_PATH: EXAMPLE.replace("claim", "claim2").encode()})
    followed = await _followed(content_module, project)

    assert followed is not None, "the next import follows the newly pinned file"
    (moved,) = [
        item
        for item in (await _written(content_module, followed)).values()
        if isinstance(item, FewShotExampleContent)
    ]
    assert "claim2" in moved.output_turtle
    assert moved.input_text == entry.document.text, "the input stays as the import made it"
    assert moved.name == renamed.name, "an edit beside the file neither blocks nor is lost"
    await _merge(content_module, followed)

    upstream.commit("main", {SHAPES_PATH: SHAPES.replace("#S", "#T").encode()})
    retiring = await _import(
        content_module, project, upstream, corpus, added="", retired=example_id
    )

    assert retiring is not None
    pins = [
        item
        for item in (await _written(content_module, retiring)).values()
        if isinstance(item, ArtifactContent) and item.schema_name == UPSTREAM_MODULES_SCHEMA
    ]
    (modules,) = [UpstreamModules.model_validate(item.content).modules for item in pins]
    assert example_id not in {pin.module for pin in modules}, "a retired item loses its pin"
    assert EXAMPLE_PATH not in {pin.path for pin in modules}


@pytest.mark.parametrize(
    ("added", "retired", "message"),
    [
        ("", "019a0000-0000-7000-8000-000000000099", "holds no item"),
        (f"{EXAMPLE_PATH} as example for 9/999", "", "holds no entry 9/999"),
        (f"{PATH} as module", "", f"follow {PATH} already"),
    ],
)
async def test_an_import_naming_what_it_cannot_change_is_refused_naming_the_cause(
    content_module: ContentModule, tmp_path: Path, added: str, retired: str, message: str
) -> None:
    upstream = GitUpstream(tmp_path / "upstream")
    project, _module = await _pinned_project(content_module, upstream)
    corpus = await _corpus(content_module, project)
    upstream.commit("main", {EXAMPLE_PATH: EXAMPLE.encode()})

    with pytest.raises(DmwError, match=message):
        await _import(content_module, project, upstream, corpus, added=added, retired=retired)
