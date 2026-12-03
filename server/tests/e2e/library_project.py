"""A project that pins the DMW library as the live server's projects do (ADR-0021, PG-5), for
the end-to-end runs of every library Workflow (`test_library_*_runs.py`). The library is the
shipped items, seeded once per session (`seeded_library`). The project's bindings pin its latest
version, name the Workflows it runs and give each role the library's items read one of the
project's own fictional items. A Run starts a library Workflow version unchanged, on the
project's one entry, with the fake connector speaking every feature the server does. Fictional
data only."""

from __future__ import annotations

import hashlib
import json
from contextlib import contextmanager
from dataclasses import dataclass
from functools import cache
from typing import TYPE_CHECKING, Final

import pyoxigraph

from dmw.content.process.steps import StepContent
from dmw.content.process.tool_steps import BuiltinToolRef, ToolStepDefinition
from dmw.content.process.tools import ToolContent
from dmw.content.process.workflows import StepUse, WorkflowContent
from dmw.kernel.refs import VersionRef
from dmw.seeding import DmwApiClient
from dmw.threads.preparation.step_catalogue.catalogue import BUILTIN_TOOLS
from dmw.threads.protocol.features import SERVER_FEATURES
from tests.api.connector_runs import stage_file_sets
from tests.api.library_extraction import (
    LIBRARY,
    OwnItem,
    connected_connector,
    finish_tool,
    merge_reviewed,
    pin_library,
    prompt_item,
)
from tests.api.routes.data.test_instance_data_routes import MODEL
from tests.content.ontology_releases.test_prepare_release import TARGET
from tests.e2e.acceptance_demo import Demo, as_object, requested, start_run
from tests.fictional_ontologies import FICTIONAL_NAMESPACE
from tests.seed.annual_reports_files import definitions_of, loaded_items
from tests.seed.seed_files import SKOS, run_seed_tool
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport
from tests.support import at, each
from tests.threads.fictional_threads import LABELS
from tests.threads.tool_run_support import run_of

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from pydantic import JsonValue
    from starlette.testclient import TestClient, WebSocketTestSession

    from dmw.content.process.definition_files import ProcessContent
    from tests.api.threads_setup import ApiWorld

LIBRARY_ITEMS: Final = LIBRARY / "items"
ABBREVIATION: Final = ("cleric.", "clericus")
"""The project's one abbreviation, as the entry writes it and written out."""
REGISTER_ONTOLOGY: Final = "http://example.invalid/register"
RELEASE_VERSION: Final = "1.0.0"


def _own_id(number: int) -> str:
    """A stable fictional item ID, apart from the extraction world's."""
    return f"019a0000-0000-7000-8000-{100 + number:012d}"


def own_item(role: str, number: int, content: dict[str, JsonValue]) -> OwnItem:
    return OwnItem(role, _own_id(number), content)


def _artifact(name: str, schema: str, content: JsonValue) -> dict[str, JsonValue]:
    media_type = "text/markdown" if schema == "markdown" else "application/json"
    return {
        "kind": "artifact",
        "name": name,
        "description": f"{name} of the invented register.",
        "derived_from": [],
        "media_type": media_type,
        "schema": schema,
        "content": content,
    }


def _starter(file_name: str) -> dict[str, JsonValue]:
    """A copy of a library artifact a new project starts from (F16), as the API takes it."""
    stored = json.loads((LIBRARY_ITEMS / "artifacts" / file_name).read_text(encoding="utf-8"))
    assert isinstance(stored, dict)
    return _artifact(str(stored["name"]), str(stored["schema"]), stored["content"])


VOCABULARY: Final = own_item(
    "",
    9,
    _artifact(
        "Fictional taxonomy",
        "markdown",
        "# Fictional taxonomy\n\n```turtle\n"
        f"@prefix skos: <{SKOS}> .\n"
        '<http://example.invalid/taxonomy/cleric> a skos:Concept ; skos:prefLabel "cleric"@en .\n'
        "```\n",
    ),
)
"""The reference vocabulary the descriptor names; no role of its own."""
EXAMPLE: Final = own_item(
    "",
    10,
    {
        "kind": "few_shot_example",
        "name": "Ortwin Fabelmann",
        "input_text": "Ortwin Fabelmann, cleric.",
        "source": None,
        "output_turtle": (
            f"@prefix ex: <{FICTIONAL_NAMESPACE}> .\n"
            '<http://dmw.example.invalid/id/ortwin> a ex:Person ; ex:name "Ortwin Fabelmann" .\n'
        ),
        "notes": "",
        "tags": ["modelling"],
        "expected_violations": None,
    },
)
"""The project's one accepted example for modelling, which "Select similar examples" ranks."""
OWN_ITEMS: Final = (
    own_item("label_list", 12, LABELS.model_dump(mode="json")),
    prompt_item(
        "corpus_description",
        _own_id(1),
        "Fictional register",
        "An invented register of clerics: one entry per cleric, a head and numbered subentries.",
    ),
    own_item(
        "annotation_guideline",
        2,
        _artifact("Annotation guideline", "markdown", "# Annotation guideline\n\nMark names.\n"),
    ),
    own_item(
        "abbreviation_table",
        3,
        _artifact(
            "Fictional abbreviations",
            "dmw-abbreviation-table/1",
            {
                "entries": [{"abbreviation": ABBREVIATION[0], "expansion": ABBREVIATION[1]}],
                "case_sensitive": True,
                "source": "Fictional test",
            },
        ),
    ),
    own_item(
        "term_properties",
        4,
        _artifact(
            "Term properties",
            "dmw-term-properties/1",
            {
                "roles": {
                    "trigger": [f"{SKOS}altLabel"],
                    "example": [f"{SKOS}example"],
                    "note": [f"{SKOS}scopeNote"],
                }
            },
        ),
    ),
    own_item(
        "reference_vocabularies",
        5,
        _artifact(
            "Reference vocabularies",
            "dmw-reference-vocabularies/1",
            {"vocabularies": [{"name": "Fictional taxonomy", "artifact": VOCABULARY.item_id}]},
        ),
    ),
    own_item("segmentation_rules", 6, _starter("segmentation-rules.json")),
    own_item(
        "ontology_conventions",
        11,
        _artifact(
            "Modelling conventions",
            "markdown",
            "# Modelling conventions\n\nReuse the project's terms; name new ones in English.\n",
        ),
    ),
    own_item(
        "publication_target",
        7,
        _artifact("Publication", "dmw-ontology-publication/1", TARGET),
    ),
    own_item(
        "released_module",
        8,
        {
            "kind": "ontology_module",
            "name": "Fictional register ontology",
            "turtle": (
                "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
                "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
                f"@prefix skos: <{SKOS}> .\n"
                "@prefix dmwt: <https://w3id.org/hisqu/dmw/terms#> .\n"
                f"@prefix ex: <{FICTIONAL_NAMESPACE}> .\n"
                f"<{REGISTER_ONTOLOGY}> a owl:Ontology ;\n"
                f"    owl:versionIRI <{REGISTER_ONTOLOGY}/{RELEASE_VERSION}> ;\n"
                f'    owl:versionInfo "{RELEASE_VERSION}" ;\n'
                '    rdfs:label "Fictional register ontology"@en ;\n'
                f'    skos:changeNote "{RELEASE_VERSION}: benefices."@en .\n'
                'ex:Benefice a owl:Class ; rdfs:label "Benefice"@en ;\n'
                '    dmwt:noReferenceMatch "The fictional taxonomy names no benefices."@en .\n'
            ),
        },
    ),
)
"""What the library's items read, by role, as a project starts from its own items: the
segmentation rules as the library's starter, the publication target a dry run, and the
project's own ontology module, which says its release's version."""


def library_workflows() -> dict[str, str]:
    """Every Workflow the library ships, by item ID, with its file's name."""
    return {
        json.loads(path.read_text(encoding="utf-8"))["item_id"]: path.stem
        for path in sorted((LIBRARY_ITEMS / "workflows").glob("*.json"))
    }


@cache
def _definitions() -> dict[str, ProcessContent]:
    """The library's process items as shipped, by item ID."""
    return {
        str(reference.item_id): content
        for reference, content in definitions_of(loaded_items(LIBRARY_ITEMS)).items()
    }


def step_definition(workflow_item: str, step_key: str) -> StepContent:
    """The shipped step a library Workflow uses as `step_key`."""
    workflow = _definitions()[workflow_item]
    assert isinstance(workflow, WorkflowContent)
    (use,) = (use for use in workflow.steps if isinstance(use, StepUse) and use.key == step_key)
    step = _definitions()[str(VersionRef.parse(use.step).item_id)]
    assert isinstance(step, StepContent)
    return step


def declared_outputs(workflow_item: str, step_key: str) -> dict[str, str]:
    """What a tool step of a library Workflow says it produces: its tool's outputs, each
    output's kind by its name, as the tool's reviewed header declares them, or a built-in
    tool's interface (`BUILTIN_TOOLS`)."""
    definition = step_definition(workflow_item, step_key).definition
    assert isinstance(definition, ToolStepDefinition)
    if definition.tool.startswith("builtin:"):
        builtin = BUILTIN_TOOLS[BuiltinToolRef.parse(definition.tool)]
        return {name: kind.value for name, kind in builtin.outputs.items()}
    tool = _definitions()[str(VersionRef.parse(definition.tool).item_id)]
    assert isinstance(tool, ToolContent)
    return {name: output.kind.value for name, output in tool.outputs.items()}


def run_output_kinds(demo: Demo, start: dict[str, JsonValue]) -> dict[str, str]:
    """Each output's kind of the run `start` sent, by its name, as the server recorded the run
    (`tool_turn_requested`): the connector is sent no kind (`tool_runs/2`), so a fake that
    makes outputs of the declared kinds reads them where the server keeps them."""
    request = requested(
        demo, str(at(start, "thread_id")), "tool_turn_requested", str(at(start, "step_key"))
    )
    outputs = at(request, "run", "outputs")
    assert isinstance(outputs, dict)
    return {name: str(kind) for name, kind in outputs.items()}


def run_shipped_tool(
    client: TestClient,
    connector: WebSocketTestSession,
    start: dict[str, JsonValue],
    tool_file: str,
    folder: Path,
) -> dict[str, JsonValue]:
    """The connector runs the tool the server sent, which is the library's shipped `tool_file`
    byte for byte, as a run of `tool_runs/2`: the server's `request.json` as it is, and each
    file set staged and checked through the run's `file_read` access (`connector_runs.py`); it
    finishes the turn with what the tool wrote, whose kinds the server applies; what it
    wrote."""
    run = run_of(start)
    items = LIBRARY_ITEMS
    shipped = (items / "tools" / tool_file).read_text(encoding="utf-8")
    assert run.tool.text == shipped, "the pinned library tool, unchanged"
    assert not run.workspace_files, "no library tool reads the host's workspace"
    staged = stage_file_sets(client, start, folder)
    written = run_seed_tool(
        tool_file, {}, folder, items, request_text=run.request.text, file_sets=staged
    )
    assert set(written) == set(run.outputs), "every declared output, and nothing else"
    finish_tool(connector, start, written)
    return written


def recorded_kinds(outputs: dict[str, dict[str, JsonValue]]) -> dict[str, str]:
    """Each output a step recorded, its kind by its name (`step_outputs`): a value's kind, or
    `change_set` for the change set a proposing step opened."""
    return {
        name: str(output.get("value_kind") or at(output, "output_kind"))
        for name, output in outputs.items()
    }


def rdf_triples(turtle: str) -> set[tuple[str, str, str]]:
    """The triples of a Turtle text without blank nodes, to compare stored canonical Turtle
    with what was proposed."""
    return {
        (str(triple.subject), str(triple.predicate), str(triple.object))
        for triple in pyoxigraph.parse(turtle, pyoxigraph.RdfFormat.TURTLE)
    }


@dataclass(frozen=True, slots=True)
class PinnedProject:
    """The world's project, bound to the seeded library; `demo` runs its Runs."""

    demo: Demo
    library_id: str
    roles: dict[str, str]
    """The project's own item each role names, by role."""

    def library_reference(self, item_id: str) -> str:
        """A library item's version in the pinned library version."""
        found = self.demo.api.item_reference(self.library_id, item_id)
        assert found is not None, item_id
        return found

    def own(self, role: str) -> str:
        """The version of the project's own item a role names, at its latest model version."""
        return self.demo.reference(self.roles[role])

    def start(self, workflow_item: str, title: str, **input_values: JsonValue) -> str:
        """A Run of the library Workflow on the entry, with the start's `input_values`."""
        return start_run(
            self.demo, self.library_reference(workflow_item), title, input_values=input_values
        )


def pinned_project(world: ApiWorld, library_id: str) -> PinnedProject:
    """The world's project with its fictional model, then bound to the seeded library: its own
    items for the roles, and every library Workflow. The world's own
    Workflow and its model stay in their open change set (`publish_workflow`), so the model
    is merged first, as a project holds its model before it binds the library's roles: in
    the binding change set it would be new terms, which the alignment shapes ask to map to
    the reference vocabularies bound there (AL-1)."""
    api = DmwApiClient(TestClientTransport(world.client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    model: list[JsonValue] = [
        {"operation": "create", "content": item.model_dump(mode="json")} for item in MODEL
    ]
    merge_reviewed(world, "The fictional register's model", model)
    unbound: list[JsonValue] = [
        {"operation": "create", "item_id": item.item_id, "content": item.content}
        for item in (VOCABULARY, EXAMPLE)
    ]
    bindings = pin_library(
        world,
        library_id,
        OWN_ITEMS,
        workflows=list(library_workflows()),
        edits=unbound,
    )
    demo = Demo(
        world, api, world.project_id, str(bindings["corpus_version"]), str(bindings["subject"])
    )
    return PinnedProject(demo, library_id, {item.role: item.item_id for item in OWN_ITEMS})


@contextmanager
def current_connector(world: ApiWorld) -> Iterator[WebSocketTestSession]:
    """The host's fake connector, speaking every feature the server does, as a current one."""
    with connected_connector(world, sorted(SERVER_FEATURES)) as connector:
        yield connector


def upstream_pin(item_id: str, remote: str, commit: str, path: str, turtle: str) -> JsonValue:
    """A pin of a module to an upstream file, following `main`, as a first import writes it."""
    return {
        "module": item_id,
        "repository": remote,
        "commit": commit,
        "path": path,
        "sha256": hashlib.sha256(turtle.encode()).hexdigest(),
        "licence": "CC BY 4.0",
        "ref": "main",
    }


def pin_upstream_modules(
    project: PinnedProject,
    pins_id: str,
    pins: JsonValue,
    modules: dict[str, str],
    module_name: str = "Upstream",
) -> None:
    """A curator adds the upstream files as modules named `module_name` with their pins, binds
    the pins to `upstream_modules`, then records each stored item's hash in its pin, as a first
    import leaves them."""
    demo = project.demo
    (reference,) = (
        str(at(item, "reference"))
        for item in each(demo.get(f"/projects/{demo.project_id}/content/items"), "items")
        if at(item, "name") == "Fictional bindings"
    )
    bindings = as_object(at(demo.get(f"/content/items/{reference}"), "definition"))
    roles = {**as_object(at(bindings, "content", "roles")), "upstream_modules": pins_id}
    edits: list[JsonValue] = [
        {
            "operation": "create",
            "item_id": item_id,
            "content": {"kind": "ontology_module", "name": module_name, "turtle": turtle},
        }
        for item_id, turtle in modules.items()
    ]
    pins_item: JsonValue = {
        "kind": "artifact",
        "name": "Upstream ontology modules",
        "description": "The upstream team's modules, pinned.",
        "derived_from": [],
        "media_type": "application/json",
        "schema": "dmw-upstream-modules/1",
        "content": pins,
    }
    edits += [
        {"operation": "create", "item_id": pins_id, "content": pins_item},
        {
            "operation": "replace",
            "item_id": reference.split("@", 1)[0],
            "content": {**bindings, "content": {**as_object(bindings["content"]), "roles": roles}},
        },
    ]
    merge_reviewed(demo.world, "Pin the upstream modules", edits)

    def item_sha256(item_id: str) -> str:
        stored = at(demo.get(f"/content/items/{demo.reference(item_id)}"), "rdf", "turtle")
        return hashlib.sha256(str(stored).encode()).hexdigest()

    hashed: list[JsonValue] = [
        {**as_object(pin), "item_sha256": item_sha256(str(at(pin, "module")))}
        for pin in each(pins, "modules")
    ]
    hashed_pins: JsonValue = {
        **as_object(pins_item),
        "content": {**as_object(pins), "modules": hashed},
    }
    recorded: JsonValue = {
        "operation": "replace",
        "item_id": pins_id,
        "content": hashed_pins,
        "based_on": demo.reference(pins_id).split("@", 1)[1],
    }
    merge_reviewed(demo.world, "Record the imported items' hashes", [recorded])
