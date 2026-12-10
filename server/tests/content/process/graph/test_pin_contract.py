"""The process graph pins what a run reads (audit D1, D2; built provisionally, awaiting
acceptance): every exact version `structured_references` gives a run is the object of a
`dmwp:pins` sub-property from its definition's node or one of its parts, and a pin of the
wrong kind of item version makes the graph inconsistent (D5). A shape or question asks
`dmwp:pins` over the closure and never hand-lists a subset of its sub-properties (Neon A3);
today's exceptions are in `hand_listed_pins_baseline.toml`, which only shrinks. Fictional
seed only."""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest
from rdflib import Graph, URIRef
from rdflib.namespace import RDFS

import dmw.content.process.graph as graph_package
from dmw.content.process.datatypes.base_types import BaseType
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.definition_references import ReferencePurpose, structured_references
from dmw.content.process.graph.item_triples import item_version_quads
from dmw.content.process.graph.ontology_core import PACKAGED_CORE
from dmw.content.process.graph.pin_triples import default_pin_statements
from dmw.content.process.graph.process_graph import change_context
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.steps import AgentStepDefinition, StepContent
from dmw.content.process.tools import ToolContent
from dmw.content.project.check_requests import GraphChecks, process_check_request
from dmw.data import build_check_engine
from dmw.kernel.checks import CONSISTENCY_CHECK_ID, CheckStatus, RdfGraphSource
from dmw.kernel.rdf import Iri
from dmw.kernel.refs import VersionRef
from tests.content.process.graph.pin_cases import (
    maintained_artifact,
    proposing_a_successor,
    with_a_default,
)
from tests.content.process.graph.process_graph_inputs import (
    CONTENT_VERSION,
    IRIS,
    fictional_versions,
    graph_of,
    seed_versions,
)
from tests.content.process.graph.process_shape_cases import library_versions, new_version

if TYPE_CHECKING:
    from dmw.content.domain.project_items import ProcessItemVersion
    from dmw.kernel.config import DmwSettings

_ONTOLOGY: Final = Path(graph_package.__file__).parent / "dmw-process.ttl"
_SEED: Final = Path(__file__).resolve().parents[4] / "seed"
_HAND_LISTED_BASELINE: Final = Path(__file__).with_name("hand_listed_pins_baseline.toml")
_PATH_TOKEN: Final = re.compile(r"[^\s{}.;,\"]*\|[^\s{}.;,\"]*")
_FIRST_TERM: Final = re.compile(r"dmwp:(\w+)")


def _pin_properties() -> frozenset[str]:
    ontology = Graph().parse(_ONTOLOGY, format="turtle")
    pins = URIRef(DMWP.term("pins").value)
    return frozenset(str(term) for term in ontology.transitive_subjects(RDFS.subPropertyOf, pins))


def _query_texts(path: Path) -> list[str]:
    if path.suffix != ".json":
        return [path.read_text(encoding="utf-8")]
    record = json.loads(path.read_text(encoding="utf-8"))
    return [value for value in record.values() if isinstance(value, str)]


def _hand_listed_pins(text: str, pin_names: frozenset[str]) -> set[str]:
    """The pin sub-properties that start the branches of one property-path alternation, for
    every alternation that starts two or more branches with one."""
    listed: set[str] = set()
    for token in _PATH_TOKEN.findall(re.sub(r"\s*\|\s*", "|", text)):
        starts = {
            match.group(1)
            for branch in token.split("|")
            if (match := _FIRST_TERM.search(branch)) and match.group(1) in pin_names
        }
        if len(starts) > 1:
            listed |= starts
    return listed


def _hand_listed_by_file() -> dict[str, set[str]]:
    pin_names = frozenset(name.rsplit("#", 1)[1] for name in _pin_properties())
    found: dict[str, set[str]] = {}
    for folder in ("competency-questions", "shapes"):
        for path in sorted(_SEED.glob(f"*/items/{folder}/*")):
            for text in _query_texts(path):
                if listed := _hand_listed_pins(text, pin_names):
                    found.setdefault(path.name, set()).update(listed)
    return found


def _hand_listed_baseline() -> dict[str, str]:
    record = tomllib.loads(_HAND_LISTED_BASELINE.read_text(encoding="utf-8"))
    return {str(entry["name"]): str(entry["reason"]) for entry in record.get("file", ())}


def _pins_of(version: ProcessItemVersion, pin_properties: frozenset[str]) -> set[tuple[str, str]]:
    """Each `(holder, pinned version)` the version's own triples and its defaults' pins state."""
    statements = [
        (quad.subject, quad.predicate, quad.object) for quad in item_version_quads(version, IRIS)
    ]
    statements.extend(default_pin_statements([version], IRIS, core_types()))
    return {
        (subject.value, target.value)
        for subject, predicate, target in statements
        if predicate.value in pin_properties and isinstance(target, Iri)
    }


def test_every_exact_version_a_run_reads_is_pinned_by_its_definition() -> None:
    # Spec: audit D2: one owner for "what pins what"; the run's reading and the graph agree.
    seed = seed_versions()
    fictional = fictional_versions()
    versions = [
        *seed,
        *library_versions(),
        *fictional,
        with_a_default(seed, BaseType.ITEM_VERSION),
        maintained_artifact(seed),
        proposing_a_successor([*seed, *fictional]),
    ]
    pin_properties = _pin_properties()
    types = core_types()
    unpinned: list[str] = []
    read = 0
    for version in versions:
        subject = IRIS.item_version(version.reference).value
        pins = _pins_of(version, pin_properties)
        for path, text in structured_references(
            version.content, {}, purpose=ReferencePurpose.RUN, types=types
        ):
            read += 1
            target = IRIS.item_version(VersionRef.parse(text)).value
            if not any(
                holder == subject or holder.startswith(f"{subject}/")
                for holder, pinned in pins
                if pinned == target
            ):
                unpinned.append(f"{version.reference} {path}")

    assert read > 0
    assert unpinned == []


def test_a_default_a_run_reads_as_text_pins_nothing() -> None:
    # Spec: a declared default names a version only where its input takes an item (ADR-0032
    # D8): a text input whose default looks like a reference pins nothing.
    seed = seed_versions()
    step = with_a_default(seed, BaseType.STRING)
    assert isinstance(step.content, StepContent)
    inputs = step.content.definition.declared_inputs
    assert inputs is not None
    default = inputs[0].default
    assert isinstance(default, str)
    looks_pinned = IRIS.item_version(VersionRef.parse(default)).value

    assert [
        pinned for _holder, pinned in _pins_of(step, _pin_properties()) if pinned == looks_pinned
    ] == []


@pytest.mark.asyncio
async def test_a_pin_of_the_wrong_kind_of_item_version_is_inconsistent(
    settings: DmwSettings,
) -> None:
    # Spec: audit D5: the kinds of item version are disjoint, so a step whose prompt names a
    # tool version contradicts the range of dmwp:usesPrompt.
    seed = seed_versions()
    tool = next(version for version in seed if isinstance(version.content, ToolContent))
    step = next(
        version
        for version in seed
        if isinstance(version.content, StepContent)
        and isinstance(version.content.definition, AgentStepDefinition)
    )
    assert isinstance(step.content, StepContent)
    definition = step.content.definition.model_copy(update={"prompt": str(tool.reference)})
    wrong = new_version(step.content.model_copy(update={"definition": definition}))
    graph = graph_of([tool, wrong])
    no_checks = GraphChecks(shapes_checks=(), competency_question_checks=())
    model = (RdfGraphSource(PACKAGED_CORE.reference, PACKAGED_CORE.vocabulary.turtle),)
    engine = build_check_engine(settings.data.checks)
    engine.start()
    try:
        report = await engine.run_checks(
            process_check_request(
                no_checks, model, graph, change_context({}, CONTENT_VERSION, IRIS)
            )
        )
    finally:
        await engine.stop()

    consistency = next(
        result for result in report.results if result.check_id == CONSISTENCY_CHECK_ID
    )
    assert consistency.status is CheckStatus.FAILED
    tool_iri = IRIS.item_version(tool.reference).value
    assert any(tool_iri in f"{finding.focus} {finding.message}" for finding in consistency.findings)


def test_no_shape_or_question_hand_lists_a_subset_of_the_pins() -> None:
    # Spec: Neon A3: a new pin sub-property reaches every shape and question through
    # dmwp:pins; an alternation of two or more of them misses the ones it does not name.
    baseline = _hand_listed_baseline()
    found = _hand_listed_by_file()

    assert {name: sorted(listed) for name, listed in found.items() if name not in baseline} == {}


def test_the_hand_listed_pins_baseline_only_shrinks() -> None:
    # Spec: checks start as ratchets: a fixed or removed file leaves the baseline.
    baseline = _hand_listed_baseline()
    found = _hand_listed_by_file()

    assert sorted(name for name in baseline if name not in found) == []
    assert [name for name, reason in baseline.items() if not reason.strip()] == []
