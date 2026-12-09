"""A curator's import of a newer upstream version pins new files and retires the items they
replace in the same change set (built provisionally 2026-12-09): a new worked example takes its
input from the corpus entry it names, a new shapes graph its file, and a replaced example leaves
the project with its pin; the next import follows the new files, keeping a curator's edit beside
them (an example's name, a shapes graph's inference), and a step selects every pinned example by
the tag naming its repository. All data is fictional; the
upstream is a local repository."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest
from rdflib import Graph, URIRef

from dmw.content.project.item_contents import FewShotExampleContent, ShapesContent
from dmw.content.project.item_files import read_item_file
from dmw.content.public.corpus import CorpusImportRequest, ImportMode
from dmw.content.public.process import ArtifactContent
from dmw.content.public.project import CreateItem, ReplaceItem
from dmw.content.public.reviews import pin_changes
from dmw.content.term_alignment.upstream_modules import UPSTREAM_MODULES_SCHEMA, UpstreamModules
from dmw.kernel.checks import InferenceMode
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
    from collections.abc import Awaitable, Callable, Sequence

    from dmw.content import ContentModule
    from dmw.content.git_host.upstream_reads import UpstreamFiles, UpstreamReads
    from dmw.content.project.item_contents import AnyItemContent
    from dmw.content.public.project import ChangeSetView
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.kernel.refs import CollectionVersionRef

pytestmark = pytest.mark.asyncio


class ConnectionLockedReads:
    """Reads as a private repository's are: module A's lock for the connection is taken by
    each lease and held while the read keeps what it fetched (`UpstreamCredentials.publishing`),
    and it is not reentrant, so a read started inside another's `keep` waits forever."""

    def __init__(self, reads: UpstreamReads) -> None:
        self._reads = reads
        self._lock = asyncio.Lock()

    async def read[KeptT](
        self,
        *,
        project_id: ProjectId,
        person: UserId | None,
        remote: str,
        ref: str,
        paths: Sequence[str],
        keep: Callable[[UpstreamFiles], Awaitable[KeptT]],
        stop: asyncio.Event | None = None,
    ) -> KeptT:
        async with self._lock:  # the lease
            pass

        async def published(files: UpstreamFiles) -> KeptT:
            async with self._lock:
                return await keep(files)

        return await self._reads.read(
            project_id=project_id,
            person=person,
            remote=remote,
            ref=ref,
            paths=paths,
            keep=published,
            stop=stop,
        )


EXAMPLE_PATH: Final = "src/mockup/run.ttl"
SHAPES_PATH: Final = "src/shapes/extraction.ttl"
EXAMPLE: Final = (
    "# A fictional run, written as its curators write Turtle, not as DMW stores it.\n"
    "@prefix run: <https://example.invalid/fictional/run#> .\n"
    "@prefix c: <https://example.invalid/> .\n"
    "\n"
    "run:claim a c:C ;\n"
    '    c:says "a fictional claim" ;\n'
    "    c:about run:other .\n"
)
SHAPES: Final = (
    "@prefix sh: <http://www.w3.org/ns/shacl#> .\n"
    "@prefix s: <https://example.invalid/shapes#> .\n"
    "\n"
    "s:S a sh:NodeShape ;\n"
    "    sh:targetClass s:C .\n"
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
    content_module: ContentModule, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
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
    (tag,) = example.tags
    assert tag.startswith("upstream:"), "the tag names the repository"
    assert "NodeShape" in shapes.turtle
    await _merge(content_module, view)
    merged_version = await content_module.project_content.latest_version(project)
    selected = await content_module.examples.eligible_examples(merged_version, frozenset({tag}))
    assert [str(reference.item_id) for reference in selected] == [example_id], (
        "a step selects every example pinned from the repository by its tag"
    )
    shapes_id = next(key for key, item in items.items() if isinstance(item, ShapesContent))
    await merged(
        content_module,
        project,
        [
            ReplaceItem(
                ItemId.parse(example_id),
                example.model_copy(update={"name": "A curator's name for the run"}),
            ),
            ReplaceItem(
                ItemId.parse(shapes_id),
                shapes.model_copy(update={"inference": InferenceMode.OWL_2_RL}),
            ),
        ],
    )

    upstream.commit(
        "main",
        {
            EXAMPLE_PATH: EXAMPLE.replace("claim", "claim2").encode(),
            SHAPES_PATH: SHAPES.replace("s:C", "s:D").encode(),
        },
    )
    imports = content_module.upstream_imports
    monkeypatch.setattr(imports, "_reads", ConnectionLockedReads(imports._reads))  # noqa: SLF001
    followed = await asyncio.wait_for(_followed(content_module, project), timeout=60)
    monkeypatch.undo()

    assert followed is not None, "an edit beside the files never blocks the next import"
    moved = await _written(content_module, followed)
    moved_example, moved_shapes = moved[example_id], moved[shapes_id]
    assert isinstance(moved_example, FewShotExampleContent)
    assert isinstance(moved_shapes, ShapesContent)
    assert "claim2" in moved_example.output_turtle
    assert moved_example.input_text == entry.document.text, "the input stays as made"
    assert moved_example.name == "A curator's name for the run", "the edit is kept"
    targets = set(Graph().parse(data=moved_shapes.turtle, format="turtle").objects())
    assert URIRef("https://example.invalid/shapes#D") in targets, "the new file is taken"
    assert moved_shapes.inference is InferenceMode.OWL_2_RL, "the curator's inference is kept"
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
