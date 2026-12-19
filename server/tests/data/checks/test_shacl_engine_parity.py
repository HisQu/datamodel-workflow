"""The differential test of the SHACL engines (checks.md, SHACL engines): every shapes set
in the seeds, on the seeds' own data graphs and on thinned copies that make the shapes
find something, gives the same results on pySHACL with rdflib, pySHACL with Oxigraph and
rudof. Any difference fails.

Shapes sets: the library's process shapes (PS-1 to PS-13) on the process graphs of the seeds
whose graphs give findings (the library's and the text corpus's give none and take as long);
the term alignment shapes (AL-1 to AL-5) on the RG model with the historians' taxonomy
and a change context; the petitions and intangibles shapes on their ontologies and
examples; "RG core shapes" from the RG history on the old RG core and its examples.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from functools import cache, partial
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest
from rdflib import OWL, RDF, Graph

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.graph.item_classes import PROCESS_ITEM_KINDS
from dmw.content.process.graph.process_graph import (
    LibraryGraphInput,
    ProcessGraphInput,
    process_graph,
)
from dmw.content.process.graph.vocabulary import DMWP
from dmw.data.checks.dataset.ports import ShaclResult
from dmw.kernel.checks import ContextGraph, InferenceMode, RdfGraphSource
from dmw.kernel.config import ShaclEngineName
from dmw.kernel.dmw_terms import (
    CHANGE_CONTEXT_GRAPH,
    DMW_TERMS_TURTLE,
    NEW_TERM,
    REFERENCE_VOCABULARIES_GRAPH,
    TRIGGER_PROPERTY,
)
from dmw.kernel.ids import CollectionId, ProjectId, UserId
from dmw.kernel.instance_iris import InstanceIris
from dmw.kernel.refs import CollectionVersionRef, GitObjectId
from tests.data.shacl_parity import (
    differences,
    engine_outcomes,
    finding_count,
    outcome_of,
    parity_graphs,
    shapes_check,
    thinned,
)
from tests.seed.annual_reports_files import loaded_items

if TYPE_CHECKING:
    from collections.abc import Callable

SEEDS: Final = Path(__file__).resolve().parents[3] / "seed"
LIBRARY: Final = SEEDS / "library" / "items"
RG: Final = SEEDS / "rg"
SKOS_ALT_LABEL: Final = "http://www.w3.org/2004/02/skos/core#altLabel"
IRIS: Final = InstanceIris("http://dmw.test/id")
CURATOR: Final = UserId.generate()
PROCESS_SEEDS: Final = {
    "library": ((LIBRARY,), False),
    "processes": ((SEEDS / "processes" / "items",), True),
    "annual-reports": (
        (SEEDS / "annual-reports" / "items", SEEDS / "annual-reports" / "prepared"),
        True,
    ),
    "text-corpus": ((SEEDS / "text-corpus" / "items",), True),
    "rg": ((RG / "items", RG / "rg-derived" / "items"), True),
}


@dataclass(frozen=True, slots=True)
class ParityCase:
    shapes: bytes
    inference: InferenceMode
    model: tuple[RdfGraphSource, ...]
    context: tuple[ContextGraph, ...] = ()


def _file(path: Path) -> RdfGraphSource:
    return RdfGraphSource(name=path.name, turtle=path.read_bytes())


def _process_versions(*layers: Path) -> tuple[ProcessItemVersion, ...]:
    return tuple(
        item.version
        for item in loaded_items(*layers)
        if isinstance(item.version, ProcessItemVersion) and item.kind in PROCESS_ITEM_KINDS
    )


def _process_case(seed: str, every: int | None) -> ParityCase:
    layers, pins_library = PROCESS_SEEDS[seed]
    curators = {kind: frozenset({CURATOR}) for kind in PROCESS_ITEM_KINDS}
    library = LibraryGraphInput(
        project_id=ProjectId.generate(),
        content_version=CollectionVersionRef(CollectionId.generate(), GitObjectId("b" * 40)),
        versions=_process_versions(LIBRARY),
        curators=curators,
    )
    graph = RdfGraphSource(
        name=f"{seed} process graph",
        turtle=process_graph(
            ProcessGraphInput(
                content_version=CollectionVersionRef(
                    CollectionId.generate(), GitObjectId("a" * 40)
                ),
                project_id=ProjectId.generate(),
                versions=_process_versions(*layers),
                types=core_types(),
                curators=curators,
                libraries=(library,) if pins_library else (),
            ),
            IRIS,
        ),
    )
    return ParityCase(
        shapes=(LIBRARY / "shapes" / "dmw-process-shapes.ttl").read_bytes(),
        inference=InferenceMode.NONE,
        model=(
            RdfGraphSource(name="dmw-process", turtle=DMWP.turtle),
            graph if every is None else thinned(graph, every),
        ),
    )


def _few_shot_outputs(directory: Path) -> tuple[RdfGraphSource, ...]:
    return tuple(
        RdfGraphSource(
            name=path.name, turtle=json.loads(path.read_bytes())["output_turtle"].encode()
        )
        for path in sorted(directory.glob("*.json"))
    )


def _examples_case(shapes: Path, ontology: Path, examples: Path, every: int | None) -> ParityCase:
    outputs = _few_shot_outputs(examples)
    if every is not None:
        outputs = tuple(thinned(output, every) for output in outputs)
    return ParityCase(shapes.read_bytes(), InferenceMode.NONE, (_file(ontology), *outputs))


def _petitions_case(every: int | None) -> ParityCase:
    items = SEEDS / "processes" / "items"
    return _examples_case(
        items / "shapes" / "petitions-shapes.ttl",
        items / "ontology-modules" / "petitions-core.ttl",
        items / "few-shot-examples",
        every,
    )


def _intangibles_case(every: int | None) -> ParityCase:
    prepared = SEEDS / "annual-reports" / "prepared"
    return _examples_case(
        prepared / "shapes" / "intangibles-shapes.ttl",
        prepared / "ontology-modules" / "intangibles-core.ttl",
        prepared / "few-shot-examples",
        every,
    )


@cache
def _rg_core_history() -> dict[str, tuple[str, bytes]]:
    """Each item of the first RG history file at its last version: kind and bytes."""
    history = json.loads((RG / "rg-derived" / "history" / "01-2b8326c0d4ba.json").read_bytes())
    current: dict[str, tuple[str, bytes]] = {}
    for change_set in history["change_sets"]:
        for item in change_set["items"]:
            if item["operation"] == "remove":
                current.pop(item["item_id"], None)
            else:
                current[item["item_id"]] = (item["kind"], item["file"].encode())
    return current


def _rg_core_case(inference: InferenceMode, every: int | None) -> ParityCase:
    items = _rg_core_history()
    (shapes,) = (content for kind, content in items.values() if kind == "shapes")
    modules = tuple(
        RdfGraphSource(name=item_id, turtle=content)
        for item_id, (kind, content) in sorted(items.items())
        if kind == "ontology_module"
    )
    examples = tuple(
        RdfGraphSource(name=item_id, turtle=json.loads(content)["output_turtle"].encode())
        for item_id, (kind, content) in sorted(items.items())
        if kind == "few_shot_example"
    )
    if every is not None:
        examples = tuple(thinned(example, every) for example in examples)
    return ParityCase(shapes, inference, (*modules, *examples))


def _taxonomy_turtle() -> bytes:
    text = (RG / "rg-derived" / "items" / "artifacts" / "historians-taxonomy.md").read_text(
        encoding="utf-8"
    )
    block = text.split("````turtle\n", 1)[1].split("\n````", 1)[0]
    return block.encode()


def _alignment_case(new_term_modules: tuple[str, ...]) -> ParityCase:
    """The RG model; the terms of `new_term_modules` count as new in the change context."""
    modules = sorted((RG / "rg-derived" / "items" / "ontology-modules").glob("*.ttl"))
    reference = json.loads(
        (RG / "rg-derived" / "items" / "artifacts" / "reference-vocabularies.json").read_bytes()
    )
    (vocabulary,) = reference["content"]["vocabularies"]
    triggers = "".join(
        f"<{iri}> a <{TRIGGER_PROPERTY}> .\n" for iri in vocabulary["trigger_properties"]
    )
    new_terms = Graph(bind_namespaces="none")
    for module in modules:
        if module.stem.removeprefix("upstream-") in new_term_modules:
            new_terms.parse(module, format="turtle")
    declared = sorted(
        {
            str(term)
            for kind in (OWL.Class, OWL.ObjectProperty, OWL.DatatypeProperty)
            for term in new_terms.subjects(RDF.type, kind)
            if not str(term).startswith("_")
        }
    )
    change = "".join(f"<{term}> a <{NEW_TERM}> .\n" for term in declared)
    change += f"<{SKOS_ALT_LABEL}> a <{TRIGGER_PROPERTY}> .\n"
    return ParityCase(
        shapes=(LIBRARY / "shapes" / "dmw-term-alignment-shapes.ttl").read_bytes(),
        inference=InferenceMode.NONE,
        model=(
            RdfGraphSource(name="DMW terms vocabulary", turtle=DMW_TERMS_TURTLE),
            *(_file(module) for module in modules),
        ),
        context=(
            ContextGraph(
                REFERENCE_VOCABULARIES_GRAPH,
                (
                    RdfGraphSource(name="historians' taxonomy", turtle=_taxonomy_turtle()),
                    RdfGraphSource(name="trigger properties", turtle=triggers.encode()),
                ),
            ),
            ContextGraph(
                CHANGE_CONTEXT_GRAPH, (RdfGraphSource(name="change", turtle=change.encode()),)
            ),
        ),
    )


def _quality_case(every: int | None) -> ParityCase:
    """The DMW process ontology project's quality shapes on DMW's two ontologies."""
    model = (
        RdfGraphSource(name="dmw-process", turtle=DMWP.turtle),
        RdfGraphSource(name="DMW terms vocabulary", turtle=DMW_TERMS_TURTLE),
    )
    return ParityCase(
        shapes=(
            SEEDS / "dmw-process-ontology" / "items" / "shapes" / "ontology-quality-shapes.ttl"
        ).read_bytes(),
        inference=InferenceMode.NONE,
        model=model if every is None else tuple(thinned(source, every) for source in model),
    )


CASES: Final[dict[str, Callable[[], ParityCase]]] = {
    **{
        f"process shapes on {seed}": partial(_process_case, seed, None)
        for seed in ("processes", "annual-reports", "rg")
    },
    "process shapes on rg, thinned 1/3": lambda: _process_case("rg", 3),
    "petitions shapes": lambda: _petitions_case(None),
    "petitions shapes, thinned 1/4": lambda: _petitions_case(4),
    "intangibles shapes": lambda: _intangibles_case(None),
    "intangibles shapes, thinned 1/3": lambda: _intangibles_case(3),
    "RG core shapes, OWL 2 RL": lambda: _rg_core_case(InferenceMode.OWL_2_RL, None),
    "RG core shapes, OWL 2 RL, thinned 1/3": lambda: _rg_core_case(InferenceMode.OWL_2_RL, 3),
    "RG core shapes, as written, thinned 1/5": lambda: _rg_core_case(InferenceMode.NONE, 5),
    "alignment shapes on the RG model": lambda: _alignment_case(("rgo-geo", "rgo-core")),
    "ontology quality shapes on DMW's ontologies": lambda: _quality_case(None),
    "ontology quality shapes on DMW's ontologies, thinned 1/4": lambda: _quality_case(4),
}


@pytest.mark.parametrize("case_name", sorted(CASES))
def test_every_shacl_engine_gives_the_same_results(case_name: str) -> None:
    case = CASES[case_name]()
    with parity_graphs(case.model, case.context) as graphs:
        outcomes = engine_outcomes(shapes_check(case.shapes, case.inference), graphs)

    assert differences(outcomes) == []
    assert all(outcome.cannot_run is None for outcome in outcomes.values())
    assert outcomes[ShaclEngineName.PYSHACL_RDFLIB].note == ""
    if "thinned" in case_name:
        assert finding_count(outcomes) > 0


LABEL_MISSING: Final = ShaclResult(
    focus="<https://fictional.example/item>",
    path_iri="<https://fictional.example/label>",
    path_text="<https://fictional.example/label>",
    value=None,
    component="http://www.w3.org/ns/shacl#MinCountConstraintComponent",
    severity="http://www.w3.org/ns/shacl#Violation",
    messages=("An item needs a label.",),
    involved_asserted=None,
    focus_is_held=False,
)


@pytest.mark.parametrize(
    "changed",
    [
        pytest.param(replace(LABEL_MISSING, focus="<https://fictional.example/other>"), id="focus"),
        pytest.param(
            replace(LABEL_MISSING, path_text="(<https://fictional.example/label>)"), id="path"
        ),
        pytest.param(replace(LABEL_MISSING, value='"x"'), id="value"),
        pytest.param(
            replace(LABEL_MISSING, severity="http://www.w3.org/ns/shacl#Warning"), id="severity"
        ),
        pytest.param(replace(LABEL_MISSING, messages=("Another message.",)), id="messages"),
    ],
)
def test_a_result_that_differs_from_the_reference_is_a_difference(changed: ShaclResult) -> None:
    """The differential test fails on any difference in one engine's results (checks.md, SHACL
    engines): a row changed in one field is reported both ways."""
    reference = outcome_of((LABEL_MISSING,), "")
    outcomes = {
        ShaclEngineName.PYSHACL_RDFLIB: reference,
        ShaclEngineName.PYSHACL_OXIGRAPH: outcome_of((changed,), ""),
        ShaclEngineName.RUDOF: reference,
    }

    found = differences(outcomes)

    assert len(found) == 2
    assert found[0].startswith(f"{ShaclEngineName.PYSHACL_OXIGRAPH} only: ")
    assert found[1].startswith(f"{ShaclEngineName.PYSHACL_OXIGRAPH} lacks: ")


def test_results_alike_but_findings_apart_are_a_difference() -> None:
    """The rows compare as the reference's, but the finding DMW builds differs (here whether
    its involved triple is asserted): reported, as checks.md's differential test asks."""
    focus, path, value = (
        "<https://fictional.example/item>",
        "<https://fictional.example/label>",
        '"x"',
    )
    asserted = replace(LABEL_MISSING, path_iri=path, value=value, involved_asserted=True)
    inferred = replace(asserted, involved_asserted=False)
    outcomes = {
        ShaclEngineName.PYSHACL_RDFLIB: outcome_of((asserted,), ""),
        ShaclEngineName.PYSHACL_OXIGRAPH: outcome_of((inferred,), ""),
        ShaclEngineName.RUDOF: outcome_of((asserted,), ""),
    }

    assert differences(outcomes) == [
        f"{ShaclEngineName.PYSHACL_OXIGRAPH}: same results, different findings"
    ]
    assert outcomes[ShaclEngineName.PYSHACL_RDFLIB].findings[0].involved_triples[0].n_triples == (
        f"{focus} {path} {value} ."
    )
