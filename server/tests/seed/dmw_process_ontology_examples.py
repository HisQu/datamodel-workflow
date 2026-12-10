"""The few-shot examples DMW's own writers write from fictional inputs: the DMW process ontology
project's two, so the examples a release publishes state what DMW writes (ontology-examples,
the orchestrator's brief of 8 Dec 2026), and the DMW library's process test data, so its process
questions have fixed data to answer on (X-05; library-kinds, the orchestrator's brief of 10 Dec
2026).

- `instance.json` is the process graph (`process_graph.py`) of the item files in
  `seed/dmw-process-ontology/example-items`: a Workflow, what it pins, the project's bindings,
  a deprecated tool and a draft variant. Built-in tools are left out; none is used.
- `run.json` is the provenance (`provenance.py`) of one result of a run of that Workflow: an
  agent turn in the run of its step "tag", part of the Thread. The named graph is left out.
- The library's `process-test-data.json` is the process graph of the item files in
  `seed/library/example-items`: a Workflow and a more specific kind of it, a tool that calls an
  embedding model, a step that reads an artifact, and one that proposes ontology changes with
  a deprecated prompt.

Everything is fictional. After a writer or an input changes, write them again:

    uv run python -m tests.seed.dmw_process_ontology_examples
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

from rdflib import Graph

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.ontology_releases.release_header import ReleaseHeader
from dmw.content.ontology_releases.release_modules import ReleaseParts, release_parts
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.graph.item_classes import PROCESS_ITEM_KINDS
from dmw.content.process.graph.process_graph import ProcessGraphInput, process_graph
from dmw.content.process.graph.vocabulary import DMWP, PROCESS_NAMESPACE, PROCESS_ONTOLOGY
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.data import AgentGeneration, ExtractionFacts, RecordedPlacement, RecordedRoute
from dmw.data.knowledge.domain.facts import InstanceDataFacts
from dmw.data.knowledge.graphs.identifiers import KnowledgeIris
from dmw.data.knowledge.graphs.provenance import provenance_quads
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.json_forms.readable import readable_json_bytes
from dmw.kernel.rdf import canonical_n_triples
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from tests.seed.seed_files import declared_item_id, item_file_codec

SEED: Final = Path(__file__).resolve().parents[2] / "seed" / "dmw-process-ontology"
INPUTS: Final = SEED / "example-items"
EXAMPLES: Final = SEED / "items" / "few-shot-examples"
LIBRARY: Final = SEED.parent / "library"
LIBRARY_INPUTS: Final = LIBRARY / "example-items"
LIBRARY_TEST_DATA: Final = LIBRARY / "items" / "few-shot-examples" / "process-test-data.json"
IRIS: Final = KnowledgeIris("https://dmw.example.org")
VERSIONS: Final = {
    "tag-place-names.json": "2",
    "tag-latin-place-names.json": "1",
    "split-the-scan.json": "1",
    "tag-place-names-step.json": "4",
    "mark-place-names.md": "3",
    "split-letters.py": "1",
    "split-old.mjs": "3",
    "old-place-names.md": "5",
    "bindings.json": "7",
}
"""Each input file and its version, a digit repeated as the commit, so IRIs stay readable."""
LIBRARY_VERSIONS: Final = {
    "index-place-names.py": "1",
    "index-the-place-names.json": "2",
    "propose-place-classes-first.md": "3",
    "propose-place-classes.md": "4",
    "propose-place-classes.json": "5",
    "place-gazetteer.md": "6",
    "propose-place-classes-workflow.json": "7",
    "propose-place-classes-for-charters.json": "8",
    "check-the-place-classes.json": "9",
    "propose-and-check-place-classes.json": "a",
    "place-gazetteer-draft.md": "b",
}
PROJECT: Final = "01a257cc-b63f-7335-bd94-309d6e8b1699"
CURATOR: Final = "01a257cc-b63f-7335-bd94-309c4c1d20b0"
CONTENT_VERSION: Final = f"01a257cc-b63f-7335-bd94-309ef238b43f@{'c' * 40}"
THREAD: Final = "01a257cc-b63f-7335-bd94-309b93fd8b88"
TURN: Final = "01a257cc-b63f-7335-bd94-309faefeb944"
LETTER: Final = f"01a257cc-b63f-7335-bd94-30a0f1e2d3c4@{'9' * 40}"
"""The document the run worked on: one letter of the book."""
AT: Final = datetime(2026, 10, 28, 8, 0, tzinfo=UTC)
PREFIXES: Final = {
    "dcterms": "http://purl.org/dc/terms/",
    "dmwp": PROCESS_NAMESPACE,
    "dmwt": "https://w3id.org/hisqu/dmw/terms#",
    "owl": "http://www.w3.org/2002/07/owl#",
    "p-plan": "http://purl.org/net/p-plan#",
    "prov": "http://www.w3.org/ns/prov#",
    "schema": "https://schema.org/",
    "wfdesc": "http://purl.org/wf4ever/wfdesc#",
    "xsd": "http://www.w3.org/2001/XMLSchema#",
}


def _versions(
    inputs: Path = INPUTS, numbered: dict[str, str] = VERSIONS
) -> tuple[ProcessItemVersion, ...]:
    codec = item_file_codec()
    versions = []
    for name, digit in numbered.items():
        content = (inputs / name).read_bytes()
        reference = VersionRef.parse(f"{declared_item_id(content)}@{digit * 40}")
        version = codec.item_version(reference, content)
        assert isinstance(version, ProcessItemVersion), name
        versions.append(version)
    return tuple(versions)


def instance_graph() -> Graph:
    """What the process graph writer writes for the example items."""
    return _process_graph(_versions())


def library_test_data_graph() -> Graph:
    """What the process graph writer writes for the library's example items."""
    return _process_graph(_versions(LIBRARY_INPUTS, LIBRARY_VERSIONS))


def _process_graph(versions: tuple[ProcessItemVersion, ...]) -> Graph:
    text = process_graph(
        ProcessGraphInput(
            content_version=CollectionVersionRef.parse(CONTENT_VERSION),
            project_id=ProjectId.parse(PROJECT),
            versions=versions,
            types=core_types(),
            curators={kind: frozenset({UserId.parse(CURATOR)}) for kind in PROCESS_ITEM_KINDS},
        ),
        IRIS,
    )
    return Graph().parse(data=text.decode(), format="nt")


def run_graph() -> Graph:
    """What the provenance writer writes for the result of the run of "tag"."""
    workflow = _pinned("tag-place-names.json")
    facts = ExtractionFacts(
        project_id=PROJECT,
        thread_id=THREAD,
        output_entry=7,
        recorded_at=AT,
        document=LETTER,
        instance_data=InstanceDataFacts(model=CONTENT_VERSION, statements=()),
        generation=AgentGeneration(
            kind="agent_turn",
            turn_id=TURN,
            request_entry=5,
            result_entry=8,
            step_key="tag",
            workflow=workflow,
            step=_pinned("tag-place-names-step.json"),
            prompt=_pinned("mark-place-names.md"),
            content_version=CONTENT_VERSION,
            corpus_version=None,
            subject=LETTER,
            references_read=(),
            input_entries=(),
            input_digest="sha256-jcs:" + "a" * 64,
            route=RecordedRoute(kind="agent", name="coding-agent", requested_model=None),
            ran=None,
            host=CURATOR,
            connector_id=None,
            requested_by=None,
            covered_message_authors=(),
            requested_at=AT,
            started_at=AT,
            finished_at=AT.replace(minute=4),
            server_version="0.1.0",
            placement=RecordedPlacement(workflow=workflow, key="tag"),
        ),
    )
    text = canonical_n_triples(provenance_quads(facts, IRIS))
    return Graph().parse(data=text.decode(), format="nt")


def _pinned(name: str) -> str:
    return f"{declared_item_id((INPUTS / name).read_bytes())}@{VERSIONS[name] * 40}"


HEADERS: Final = {
    EXAMPLES / "instance.json": (
        f"# A fictional process graph in dmw-process {DMWP.version}, as DMW's process graph\n"
        "# writer writes it for the item files in seed/dmw-process-ontology/example-items:\n"
        '# project "Letters of Anna", Workflow "Tag place names". Each node has its most\n'
        "# specific DMW class only; the OWL 2 RL closure derives the rest.\n"
        "# Every name is invented.\n"
    ),
    EXAMPLES / "run.json": (
        f"# A fictional run's provenance in dmw-process {DMWP.version}, as DMW's provenance\n"
        '# writer writes it for one result of the run of the step "tag" of "Tag place names":\n'
        "# the agent turn, the run of the step it is part of, and the Thread. PROV-O and P-Plan;\n"
        "# no local run classes. Every name is invented.\n"
    ),
    LIBRARY_TEST_DATA: (
        f"# Fictional process test data in dmw-process {DMWP.version}, as DMW's process graph\n"
        "# writer writes it for the item files in seed/library/example-items: the Workflow\n"
        '# "Propose place classes", a more specific kind of it, and what they pin. The library\'s\n'
        "# process questions are asked over it. Every name is invented.\n"
    ),
}
WRITERS: Final = {
    EXAMPLES / "instance.json": instance_graph,
    EXAMPLES / "run.json": run_graph,
    LIBRARY_TEST_DATA: library_test_data_graph,
}


RELEASE_STAND_IN: Final = ReleaseHeader(
    ontology_iri=PROCESS_ONTOLOGY,
    version_iri=f"{PROCESS_ONTOLOGY}/0.0.0-test",
    version="0.0.0-test",
    title="DMW process ontology",
    change_notes=(),
)
"""The development file names no version IRI (W-12); a release's parts need one."""


def released_parts() -> ReleaseParts:
    """The shipped file's core and modules, as a release of it writes them."""
    triples = OxigraphRdfSyntax().parse_turtle(DMWP.turtle, maximum_triples=10_000).triples
    return release_parts(triples, RELEASE_STAND_IN)


def turtle(graph: Graph, header: str) -> str:
    for prefix, namespace in PREFIXES.items():
        graph.bind(prefix, namespace)
    return header + "\n" + graph.serialize(format="turtle")


def write_examples() -> None:
    for path, writer in WRITERS.items():
        example = json.loads(path.read_bytes())
        example["output_turtle"] = turtle(writer(), HEADERS[path])
        path.write_bytes(readable_json_bytes(example))


if __name__ == "__main__":
    write_examples()
