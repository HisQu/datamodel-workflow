"""RG's demo examples (`server/seed/rg/rg-derived/rg-demo-examples`), Johannes 3 Nov 13:53: "it is
sufficient for now (I know it is a shortcut) to just hard code those examples for a set of demo
workflows. For the demo workflows, use always these three examples."

A seed loaded into the existing RG project: Daniel Motz's three worked vitae as few-shot example
items, a step derived from the library's "Extract instance data from the entry" whose agent
reads them on demand through RG's skill (18:44, "not hard dump"), and the demo Workflows that
run it. The ranked path through the corpus index stays as the library has it. No RG text is in
this file.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Final

import pyoxigraph
from rdflib import RDF, Graph, Namespace

from dmw.content.domain.project_items import FewShotExampleVersion, ProcessItemVersion
from dmw.content.process.definition_rules import (
    DefinitionContext,
    EditedDefinition,
    ResolvedItem,
    require_valid_definitions,
)
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.refs import VersionRef
from dmw.seeding import read_process_seed
from dmw.seeding.process_seed import git_blob_id
from dmw.threads.preparation.step_catalogue.catalogue import ThreadsStepCatalogue
from tests.seed.annual_reports_files import definitions_of, loaded_items
from tests.seed.seed_files import content_defaults, item_file_codec

if TYPE_CHECKING:
    from dmw.content.project.item_contents import FewShotExampleContent

SEEDS: Final = Path(__file__).resolve().parents[2] / "seed"
DEMO: Final = SEEDS / "rg" / "rg-derived" / "rg-demo-examples"
DEMO_ITEMS: Final = DEMO / "items"
RG_LAYERS: Final = (SEEDS / "rg" / "items", SEEDS / "rg" / "rg-derived" / "items")
LIBRARY_ITEMS: Final = SEEDS / "library" / "items"
DANIELS_VITAE: Final = ("RG III 01482", "RG VI 02029", "RG IX 00185")
OA_EXACT: Final = pyoxigraph.NamedNode("http://www.w3.org/ns/oa#exact")
RDF_TYPE: Final = pyoxigraph.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
MODEL_NAMESPACES: Final = (
    "https://hisqu.de/fco#",
    "https://hisqu.de/fcx#",
    "https://hisqu.de/rgo#",
    "http://www.w3.org/2006/time#",
)
"""Daniel's stack and OWL-Time, in which FCX's date records are written (fcx:dateRecord)."""
OA: Final = Namespace("http://www.w3.org/ns/oa#")
FCO: Final = Namespace("https://hisqu.de/fco#")
C4O: Final = Namespace("http://purl.org/spar/c4o/")


def _examples() -> dict[VersionRef, FewShotExampleContent]:
    return {
        item.version.reference: item.version.content
        for item in loaded_items(DEMO_ITEMS)
        if isinstance(item.version, FewShotExampleVersion)
    }


def _workflow(layer: Path, item_id: str | None = None) -> WorkflowContent:
    [flow] = [
        content
        for reference, content in definitions_of(loaded_items(layer)).items()
        if isinstance(content, WorkflowContent)
        and (item_id is None or str(reference.item_id) == item_id)
    ]
    return flow


def test_the_seed_only_adds_items_to_rg() -> None:
    seed = read_process_seed(DEMO)
    assert [layer.name for layer in seed.layers] == ["items"]
    assert (seed.corpus, seed.history, seed.libraries, seed.retired) == (None, (), (), ())
    assert {item.kind for item in seed.items} == {
        ProjectItemKind.ARTIFACT,
        ProjectItemKind.FEW_SHOT_EXAMPLE,
        ProjectItemKind.PROMPT,
        ProjectItemKind.SKILL,
        ProjectItemKind.STEP,
        ProjectItemKind.WORKFLOW,
    }
    others = {item.version.reference.item_id for item in loaded_items(LIBRARY_ITEMS, *RG_LAYERS)}
    assert not {item.file.item_id for item in seed.items} & others


def test_each_item_is_stored_as_written_so_the_pins_to_it_resolve() -> None:
    codec = item_file_codec()
    items = loaded_items(DEMO_ITEMS)
    assert len(items) == len(DANIELS_VITAE) + 11, (
        "three examples, the extraction step, its skill, Demo 1's propose and review steps,"
        " two Workflows, the extraction profile's skill, reference, Workflow, step and the"
        " step's agent instructions"
    )
    for item in items:
        assert isinstance(item.version, FewShotExampleVersion | ProcessItemVersion)
        stored = codec.serialise(item.version.reference.item_id, item.version.content)
        assert stored == item.path.read_bytes(), item.path.name


def test_each_example_uses_only_the_bound_model_and_quotes_its_input() -> None:
    declared = {
        quad.subject.value
        for layer in RG_LAYERS
        for module in (layer / "ontology-modules").glob("*.ttl")
        for quad in pyoxigraph.parse(module.read_bytes(), format=pyoxigraph.RdfFormat.TURTLE)
        if isinstance(quad.subject, pyoxigraph.NamedNode)
    }
    for content in _examples().values():
        graph = list(
            pyoxigraph.parse(content.output_turtle.encode(), format=pyoxigraph.RdfFormat.TURTLE)
        )
        terms = {quad.predicate for quad in graph} | {quad.object for quad in graph}
        undeclared = {
            term.value
            for term in terms
            if isinstance(term, pyoxigraph.NamedNode)
            and term.value.startswith(MODEL_NAMESPACES)
            and term.value not in declared
        }
        assert not undeclared, (content.name, sorted(undeclared))
        assert not [quad for quad in graph if "example.org" in str(quad)], content.name
        quotes = [quad.object.value for quad in graph if quad.predicate == OA_EXACT]
        assert quotes, content.name
        assert [quote for quote in quotes if quote not in content.input_text] == [], content.name


def test_each_example_anchors_its_quotes_and_groups_its_attestations() -> None:
    """RG's conventions (modelling-conventions.md, Entities): each quote beside a 0-based
    position over its fragment's text, and an entity evidence set per attested entity."""
    for content in _examples().values():
        graph = Graph().parse(data=content.output_turtle, format="turtle")
        targets = list(graph.subjects(RDF.type, OA.SpecificResource))
        assert targets, content.name
        for target in targets:
            fragment = str(graph.value(graph.value(target, OA.hasSource), C4O.hasContent))
            selectors = list(graph.objects(target, OA.hasSelector))
            [quote] = [s for s in selectors if (s, RDF.type, OA.TextQuoteSelector) in graph]
            [position] = [s for s in selectors if (s, RDF.type, OA.TextPositionSelector) in graph]
            start, end = (int(str(graph.value(position, edge))) for edge in (OA.start, OA.end))
            assert fragment[start:end] == str(graph.value(quote, OA.exact)), content.name
        grouped = set(graph.objects(None, FCO.hasEvidenceAttestation))
        attested = set(graph.subjects(RDF.type, FCO.EntityAttestation))
        assert attested <= grouped, (content.name, sorted(map(str, attested - grouped)))


def _library_history() -> dict[VersionRef, ProcessItemVersion]:
    """Every definition version the library's history builds: a pin to an earlier library
    version resolves on a server (PG-5), so a project's item that pins one stays valid when
    the library moves on (library-kinds, 10 Dec: the project's content is not changed)."""
    codec = item_file_codec()
    found: dict[VersionRef, ProcessItemVersion] = {}
    for history in read_process_seed(LIBRARY_ITEMS.parent).history:
        for change_set in history.change_sets:
            for items in (change_set.items, *(revision.items for revision in change_set.revisions)):
                for item in items:
                    if item.file is None:
                        continue
                    content = item.file.encode()
                    reference = VersionRef.parse(f"{item.item_id}@{git_blob_id(content)}")
                    version = codec.item_version(reference, content)
                    if isinstance(version, ProcessItemVersion):
                        found[reference] = version
    return found


def test_definitions_pass_the_cross_item_checks_with_rg_and_the_library() -> None:
    items = loaded_items(LIBRARY_ITEMS, *RG_LAYERS, DEMO_ITEMS)
    history = _library_history()
    contents = {
        **{reference: version.content for reference, version in history.items()},
        **definitions_of(items),
    }
    kinds = {
        **{reference: version.kind for reference, version in history.items()},
        **{item.version.reference: item.version.kind for item in items},
    }
    edited = [
        EditedDefinition(edit_index=index, item_id=reference.item_id, content=content)
        for index, (reference, content) in enumerate(
            definitions_of(loaded_items(DEMO_ITEMS)).items()
        )
    ]
    existing = {(item.version.kind, item.version.reference.item_id) for item in items}

    def resolve(reference: VersionRef) -> ResolvedItem | None:
        kind = kinds.get(reference)
        return None if kind is None else ResolvedItem(kind=kind, definition=contents.get(reference))

    require_valid_definitions(
        edited,
        DefinitionContext(
            resolve=resolve,
            item_exists=lambda kind, item_id: (kind, item_id) in existing,
            catalogue=ThreadsStepCatalogue(),
            maximum_workflow_depth=content_defaults()["maximum_workflow_depth"],
        ),
    )
