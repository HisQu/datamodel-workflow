"""Spec: the ontology loop's draft pull request (M6; Johannes, 3 Dec: "Draft PR now"). Module B
prepares a reviewed change set's change to a pinned module as the upstream file at the commit
the module was imported from, with only the changed statements replaced; it re-reads the file
on the followed branch and names it as moved when that branch changed it since; the text names
the Run, the change set and its competency questions. All data is fictional; the upstream is
a local repository."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.project import (
    CompetencyQuestionContent,
    CreateItem,
    OntologyModuleContent,
    ReplaceItem,
)
from dmw.content.rdf.canonical_graphs import canonical_graph
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.kernel.errors import DmwError
from tests.content.process.test_project_libraries import AUTHOR
from tests.content.term_alignment.upstream_follow_support import (
    PATH,
    _pinned_project,
    settings,  # noqa: F401 - the fixture that allows a local upstream
)
from tests.source_control.git_harness import GitUpstream
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView, PreparedUpstreamChange
    from dmw.kernel.ids import ItemId, ProjectId

pytestmark = pytest.mark.asyncio

UPSTREAM: Final = """\
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix ex: <https://example.invalid/fictional/core#> .

# The fictional team's offices, kept as they wrote them.
ex:Office a owl:Class ;
    rdfs:label "Office"@en .

ex:Benefice a owl:Class .
"""
CHANGED: Final = UPSTREAM.replace(
    "ex:Benefice a owl:Class .", 'ex:Benefice a owl:Class ;\n    rdfs:label "Benefice"@en .'
)


def _question(text: str) -> CompetencyQuestionContent:
    return CompetencyQuestionContent(
        kind="competency_question",
        question=text,
        sparql=None,
        example_answer=None,
        expected_result=None,
        tags=(),
    )


def _graph(text: str) -> frozenset[object]:
    syntax = OxigraphRdfSyntax()
    return canonical_graph(
        syntax.parse_turtle(text.encode(), maximum_triples=100).triples, syntax
    ).triples


async def _proposed(content: ContentModule, project: ProjectId, module: ItemId) -> ChangeSetView:
    """A change set, open for review, that labels the benefice and asks one question."""
    return await content.project_change_sets.propose_change_set(
        project_id=project,
        title="Label the benefice",
        edits=[
            ReplaceItem(
                module,
                OntologyModuleContent(
                    kind="ontology_module", name="Fictional core", turtle=CHANGED
                ),
            ),
            CreateItem(_question("Which benefices does a source name?")),
        ],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )


async def _prepare(
    content: ContentModule, project: ProjectId, view: ChangeSetView
) -> PreparedUpstreamChange | None:
    return await content.upstream_proposals.prepare(
        project_id=project,
        change_set_id=view.record.change_set_id,
        reviewed_head=str(view.diff.head),
        thread_id="fictional-thread",
        person=None,
    )


async def test_only_the_changed_statement_goes_upstream_cut_from_the_imported_commit(
    content_module: ContentModule, tmp_path: Path
) -> None:
    upstream = GitUpstream(tmp_path / "upstream")
    project, module = await _pinned_project(content_module, upstream, text=UPSTREAM)
    imported = upstream.head("main")
    view = await _proposed(content_module, project, module)

    prepared = await _prepare(content_module, project, view)

    assert prepared is not None
    assert (prepared.base_branch, prepared.base_commit) == ("main", str(imported))
    (file,) = prepared.files
    text = file.content.decode()
    assert (file.path, file.relaid, file.moved) == (PATH, (), False), "a new value moves nothing"
    assert text.startswith(UPSTREAM.split("ex:Benefice", 1)[0]), "untouched text keeps its bytes"
    assert _graph(text) == _graph(CHANGED)
    assert "Label the benefice" in prepared.body
    assert str(view.record.change_set_id) in prepared.body
    assert "fictional-thread" in prepared.body
    assert "Which benefices does a source name?" in prepared.body


async def test_a_file_the_followed_branch_changed_since_the_import_is_named_as_moved(
    content_module: ContentModule, tmp_path: Path
) -> None:
    upstream = GitUpstream(tmp_path / "upstream")
    project, module = await _pinned_project(content_module, upstream, text=UPSTREAM)
    imported = upstream.head("main")
    view = await _proposed(content_module, project, module)
    upstream.commit("main", {PATH: (UPSTREAM + "# moved on\n").encode()})

    prepared = await _prepare(content_module, project, view)

    assert prepared is not None
    assert prepared.moved_paths == (PATH,)
    assert prepared.base_commit == str(imported), "still cut from the imported commit"
    assert "moved since import" in prepared.body


async def test_a_change_set_that_changes_no_pinned_module_proposes_nothing(
    content_module: ContentModule, tmp_path: Path
) -> None:
    upstream = GitUpstream(tmp_path / "upstream")
    project, _module = await _pinned_project(content_module, upstream, text=UPSTREAM)
    view = await content_module.project_change_sets.propose_change_set(
        project_id=project,
        title="Only a question",
        edits=[CreateItem(_question("Which offices exist?"))],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )

    assert await _prepare(content_module, project, view) is None


async def test_a_module_not_derived_from_the_pinned_commits_file_proposes_nothing_upstream(
    content_module: ContentModule, tmp_path: Path
) -> None:
    """A proposal is cut from the pinned commit's file only while the module item is that file
    as imported (the pin's item hash): otherwise the file is the wrong base for the change, as
    for a draft seeded from a newer file than its pin names, until an import aligns them."""
    upstream = GitUpstream(tmp_path / "upstream")
    newer = UPSTREAM + "ex:Chapter a owl:Class .\n"
    project, module = await _pinned_project(content_module, upstream, text=UPSTREAM, held=newer)
    view = await _proposed(content_module, project, module)

    with pytest.raises(DmwError) as refused:
        await _prepare(content_module, project, view)

    assert (refused.value.details or {}).get("rule") == "module_not_imported"
