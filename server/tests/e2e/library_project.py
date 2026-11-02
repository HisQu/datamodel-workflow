"""A project that pins the DMW library as the live server's projects do (ADR-0021, PG-5), for
the end-to-end runs of every library Workflow (`test_library_*_runs.py`). The library is the
shipped items, seeded once per session (`seeded_library`). The project's bindings pin its latest
version, name the Workflows it runs and give each role the library's items read one of the
project's own fictional items. A Run starts a library Workflow version unchanged, on the
project's one entry, with the fake connector speaking every feature the server does. Fictional
data only."""

from __future__ import annotations

import json
from contextlib import contextmanager
from dataclasses import dataclass
from functools import cache
from typing import TYPE_CHECKING, Final

from dmw.content.process.steps import StepContent
from dmw.content.process.tool_steps import ToolStepDefinition
from dmw.content.process.tools import ToolContent
from dmw.content.process.workflows import StepUse, WorkflowContent
from dmw.kernel.refs import VersionRef
from dmw.seeding import DmwApiClient
from dmw.threads.protocol.features import SERVER_FEATURES
from tests.api.library_extraction import (
    LIBRARY,
    OwnItem,
    connected_connector,
    pin_library,
    prompt_item,
)
from tests.content.ontology_releases.test_prepare_release import TARGET
from tests.e2e.acceptance_demo import Demo, start_run
from tests.fictional_ontologies import FICTIONAL_NAMESPACE
from tests.seed.annual_reports_files import definitions_of, loaded_items
from tests.seed.seed_files import SKOS
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport
from tests.support import at, each

if TYPE_CHECKING:
    from collections.abc import Iterator

    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from dmw.content.process.definition_files import ProcessContent
    from tests.api.threads_setup import ApiWorld

LIBRARY_ITEMS: Final = LIBRARY / "items"
EXCLUDED: Final = {
    "01a15806-d722-75c5-a78e-28bd1345ea08": (
        "Extraction mode: extract knowledge, the annotation-based extraction: spec row E2 "
        "(docs/components/v1-workflow-as-processes.md) and plan H14-CS-3 "
        "(docs/demo/rg/v1-parity.md) replace it with M3-4's \"Extraction: extract instance "
        'data"; its retirement is a package of its own'
    ),
}
"""Library Workflows no test here runs, with why."""
ABBREVIATION: Final = ("cleric.", "clericus")
"""The project's one abbreviation, as the entry writes it and written out."""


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
    own_item(
        "segmentation_rules",
        6,
        json.loads((LIBRARY_ITEMS / "artifacts" / "segmentation-rules.json").read_text("utf-8"))
        | {"derived_from": []},
    ),
    own_item(
        "publication_target",
        7,
        _artifact("Publication", "dmw-ontology-publication/1", TARGET),
    ),
)
"""What the library's items read, by role, as a project starts from its own items: the
segmentation rules as the library's starter, the publication target a dry run."""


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
    output's kind by its name, as the tool's reviewed header declares them."""
    definition = step_definition(workflow_item, step_key).definition
    assert isinstance(definition, ToolStepDefinition)
    tool = _definitions()[str(VersionRef.parse(definition.tool).item_id)]
    assert isinstance(tool, ToolContent)
    return {name: output.kind.value for name, output in tool.outputs.items()}


@dataclass(frozen=True, slots=True)
class PinnedProject:
    """The world's project, bound to the seeded library; `demo` runs its Runs."""

    demo: Demo
    library_id: str

    def library_reference(self, item_id: str) -> str:
        """A library item's version in the pinned library version."""
        found = self.demo.api.item_reference(self.library_id, item_id)
        assert found is not None, item_id
        return found

    def own(self, role: str) -> str:
        """The version of the project's own item a role names, at its latest model version."""
        (item,) = (item for item in OWN_ITEMS if item.role == role)
        return self.demo.reference(item.item_id)

    def start(self, workflow_item: str, title: str, **input_values: JsonValue) -> str:
        """A Run of the library Workflow on the entry, with the start's `input_values`."""
        return start_run(
            self.demo, self.library_reference(workflow_item), title, input_values=input_values
        )


def pinned_project(world: ApiWorld, library_id: str) -> PinnedProject:
    """Bind the world's project to the seeded library: its own items for the roles, its label
    list and fictional model for `label_list` and `released_module`, and every library
    Workflow but those `EXCLUDED`."""
    api = DmwApiClient(TestClientTransport(world.client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    held = world.client.get(
        f"/api/projects/{world.project_id}/content/items", headers=world.headers
    )
    assert held.status_code == 200, held.text

    def only(kind: str) -> str:
        (item_id,) = (
            str(at(item, "item_id"))
            for item in each(held.json(), "items")
            if at(item, "kind") == kind
        )
        return item_id

    unbound: list[JsonValue] = [
        {"operation": "create", "item_id": item.item_id, "content": item.content}
        for item in (VOCABULARY, EXAMPLE)
    ]
    bindings = pin_library(
        world,
        library_id,
        OWN_ITEMS,
        workflows=[item for item in library_workflows() if item not in EXCLUDED],
        bound={"label_list": only("label_list"), "released_module": only("ontology_module")},
        edits=unbound,
    )
    demo = Demo(
        world, api, world.project_id, str(bindings["corpus_version"]), str(bindings["subject"])
    )
    return PinnedProject(demo, library_id)


@contextmanager
def current_connector(world: ApiWorld) -> Iterator[WebSocketTestSession]:
    """The host's fake connector, speaking every feature the server does, as a current one."""
    with connected_connector(world, sorted(SERVER_FEATURES)) as connector:
        yield connector
