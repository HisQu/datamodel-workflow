"""The move to the DMW process ontology 1.0.0 through DMW's own versioning, end to end over
MongoDB (V13, V15, V21): a project on release 2 gets one system change, "Process ontology
1.0.0", in which every item that named an old term gets its next version and every pin of
a replaced version moves; its open change sets move with it; a second run changes nothing;
a project whose content needs judgement is held with its items named, refusing Thread
starts and merges until a repair that edits only those items merges, and the hold is read
from its stored content, so it holds before any run, after one and after a restart; a
library held deeper in the pinned closure holds the project; and the installation replays
the library's history into its own project, leaving a library that needs no system change.
Fictional projects and items only."""

from __future__ import annotations

import json
from contextlib import contextmanager
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from dmw.api.dmw_library import installation_standing
from dmw.content.domain.change_sets import ChangeSetState
from dmw.content.upgrades.process_ontology_1.preflight import UpgradeState, needs_next_version
from dmw.content.upgrades.process_ontology_1.upgrade import SYSTEM_CHANGE_TITLE
from dmw.entry_point import build_application
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ChangeSetId, ProjectId, UserId
from dmw.kernel.refs import GitObjectId
from dmw.seeding import DmwApiClient, SeedingFailedError
from dmw.seeding.loader_change_sets import merge_loader_change_set
from tests.api.test_dmw_library import _wait_for
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.content.upgrades.release_2 import (
    HELD_SHAPES_ID,
    INPUT_VARIABLES_OF_DEFINITIONS,
    QUESTION_FILE,
    QUESTION_ID,
    RELEASE_2_SHAPES,
    SHAPES_ID,
    STEP_FILE,
    STEP_ID,
    WORKFLOW_ID,
    WORKFLOW_STEPS_ONLY,
    content_of,
    shapes,
    workflow_file,
)
from tests.seed.seed_files import item_file_codec
from tests.seeding.in_process import (
    CURATOR_EMAIL,
    PASSWORD,
    TestClientTransport,
    running_application,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

    from pydantic import JsonValue

    from dmw.api.resources import ApplicationResources
    from dmw.content.domain.change_sets import ChangeSetRecord
    from dmw.content.public.services import PinAdmission
    from dmw.content.upgrades.process_ontology_1.preflight import ProjectPreflight
    from dmw.content.upgrades.process_ontology_1.upgrade import ProcessOntologyUpgrade

pytestmark = pytest.mark.mongo_integration

LIBRARY_SEED: Final = Path(__file__).resolve().parents[3] / "seed" / "library"
_LIBRARY_INSTALLED_WITHIN: Final = 300.0
"""Seconds the shipped library, history included, takes at most to install."""


async def _admit(_libraries: frozenset[ProjectId]) -> None:
    """Every pin is admitted: these fictional projects pin no library."""


async def _admit_every_pin(_project: ProjectId) -> PinAdmission:
    return _admit


def _upgrade(client: TestClient) -> ProcessOntologyUpgrade:
    resources: ApplicationResources = client.app_state["application_resources"]
    return resources.content.process_ontology


@contextmanager
def _stored_by_a_release_2_server(client: TestClient) -> Iterator[None]:
    """Merges as a release 2 server made them: without this server's hold, which would
    refuse them, since content in release 2's terms is not current."""
    resources: ApplicationResources = client.app_state["application_resources"]

    async def admit_every_merge(_record: ChangeSetRecord) -> None:
        return None

    resources.content.change_sets.admit_merges_with(admit_every_merge)
    try:
        yield
    finally:
        resources.content.change_sets.admit_merges_with(
            resources.content.process_ontology.require_mergeable
        )


def _runs(client: TestClient, project_id: str, actor: str) -> dict[ProjectId, ProjectPreflight]:
    """An installation run over the project, as the installation: the state of each project
    it moved or found current or held; one it could not move is absent."""
    assert client.portal is not None
    return client.portal.call(
        partial(
            _upgrade(client).upgrade_installation,
            [ProjectId.parse(project_id)],
            actor=UserId.parse(actor),
            admission=_admit_every_pin,
            standing=installation_standing,
        )
    )


def _run(client: TestClient, project_id: str, actor: str) -> ProjectPreflight:
    return _runs(client, project_id, actor)[ProjectId.parse(project_id)]


def _merged(api: DmwApiClient, project_id: str, title: str, edits: list[JsonValue]) -> str:
    proposed = api.propose_change_set(project_id, title, edits)
    return merge_loader_change_set(api, proposed.change_set.change_set_id, title)


def _project(api: DmwApiClient, name: str) -> str:
    """A new project; its creator curates every kind."""
    return api.create_project(name).id


def _release_2_project(api: DmwApiClient, client: TestClient) -> str:
    """A step whose prose names old terms, a Workflow pinning it, a shape and a question in
    release 2's terms."""
    project_id = _project(api, "Fictional release 2")
    with _stored_by_a_release_2_server(client):
        _release_2_items(api, project_id)
    return project_id


def _release_2_items(api: DmwApiClient, project_id: str) -> None:
    _merged(
        api,
        project_id,
        "Fictional release 2 items",
        [
            {"operation": "create", "item_id": STEP_ID, "content": content_of(STEP_FILE)},
            {
                "operation": "create",
                "item_id": SHAPES_ID,
                "content": shapes("Fictional step uses", RELEASE_2_SHAPES),
            },
            {
                "operation": "create",
                "item_id": QUESTION_ID,
                "content": content_of(QUESTION_FILE),
            },
        ],
    )
    step = api.item_reference(project_id, STEP_ID)
    assert step is not None
    _merged(
        api,
        project_id,
        "Fictional Workflow",
        [
            {
                "operation": "create",
                "item_id": WORKFLOW_ID,
                "content": content_of(workflow_file(step)),
            }
        ],
    )


def _stale_items(api: DmwApiClient, project_id: str, version: str) -> list[str]:
    """The items at a version (`<collection>@<commit>`, or a commit) that need a next one."""
    codec = item_file_codec()
    return [
        entry.item_id
        for entry in api.items(project_id, version.rsplit("@", 1)[-1])
        if needs_next_version(api.item_file(entry.reference), codec)
    ]


def _latest(api: DmwApiClient, project_id: str) -> str:
    return api.project_content(project_id).latest_version


def test_a_release_2_project_moves_in_one_system_change(client: TestClient) -> None:
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    project_id = _release_2_project(api, client)
    assert _stale_items(api, project_id, _latest(api, project_id))
    # An open change set on the earlier basis, editing the step.
    step = api.item_reference(project_id, STEP_ID)
    assert step is not None
    edited = {**STEP_FILE, "instructions": "Say which dmwp:Port is missing."}
    open_change = api.propose_change_set(
        project_id,
        "Fictional open edit",
        [
            {
                "operation": "replace",
                "item_id": STEP_ID,
                "content": content_of(edited),
                "based_on": step.split("@", 1)[1],
            }
        ],
    )

    moved = _run(client, project_id, user.id)

    assert moved.state is UpgradeState.CURRENT
    latest = _latest(api, project_id)
    assert _stale_items(api, project_id, latest) == []
    merged = api.change_sets(project_id, state="merged")
    assert [change.title for change in merged].count(SYSTEM_CHANGE_TITLE) == 1
    # The Workflow pins the step's next version, made in the same change.
    workflow = api.item_reference(project_id, WORKFLOW_ID)
    assert workflow is not None
    pinned = json.loads(api.item_file(workflow))["steps"][0]["step"]
    assert pinned == api.item_reference(project_id, STEP_ID)
    assert pinned != step
    # The open change set got the same rewrite of the item it changed; the items it leaves
    # as they were come from `main` when it merges.
    review = api.review(open_change.change_set.change_set_id)
    assert review.review.head != open_change.head
    changed = [item.new for item in review.review.items]
    assert [item.item_id for item in review.review.items] == [STEP_ID]
    codec = item_file_codec()
    assert not any(needs_next_version(api.item_file(str(new)), codec) for new in changed)

    # The review's merge admitted it, and holds the installation's decision.
    system = next(change for change in merged if change.title == SYSTEM_CHANGE_TITLE)
    assert [
        (decision["kind"], decision["reviewer"])
        for decision in _decisions(api, system.change_set_id)
    ] == [("merge", user.id)]

    # A second run finds nothing to do.
    assert _run(client, project_id, user.id).state is UpgradeState.CURRENT
    again = api.change_sets(project_id, state="merged")
    assert [change.title for change in again].count(SYSTEM_CHANGE_TITLE) == 1
    assert _latest(api, project_id) == latest


def _decisions(api: DmwApiClient, change_set_id: str) -> list[dict[str, JsonValue]]:
    """The review decisions on the change set, newest first."""
    review = api.json("GET", f"/content/change-sets/{change_set_id}/review")
    assert isinstance(review, dict)
    decisions = review["decisions"]
    assert isinstance(decisions, list)
    return [decision for decision in decisions if isinstance(decision, dict)]


def _stored_as_it_is(
    client: TestClient, api: DmwApiClient, project_id: str, actor: str, edits: list[JsonValue]
) -> None:
    """Items as a release 2 server stored them, whatever its checks found: merged by the
    change-set primitive, which no review admits now."""
    resources: ApplicationResources = client.app_state["application_resources"]
    assert client.portal is not None
    proposed = api.propose_change_set(project_id, "Fictional stored items", edits)
    with _stored_by_a_release_2_server(client):
        client.portal.call(
            partial(
                resources.content.change_sets.merge_change_set,
                ChangeSetId.parse(proposed.change_set.change_set_id),
                reviewed_head=GitObjectId.parse(proposed.head),
                actor=UserId.parse(actor),
                reason="Fictional stored items",
            )
        )


INCONSISTENT_MODULE: Final = """@prefix ex: <https://example.invalid/letters#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
ex:Monk a owl:Class . ex:Monastery a owl:Class .
ex:Monk owl:disjointWith ex:Monastery .
ex:gerold a ex:Monk , ex:Monastery .
"""
_FAILING_QUESTION: Final[JsonValue] = {
    "kind": "competency_question",
    "question": "Is there a fictional abbey?",
    "sparql": "ASK { <https://example.invalid/letters#Abbey> ?p ?o }",
    "expected_result": {"kind": "boolean", "value": True},
    "example_answer": "Yes: the abbey of the fictional letters.",
    "tags": ["fictional"],
}


@pytest.mark.parametrize(
    "blocker",
    [
        {"operation": "create", "content": _FAILING_QUESTION},
        {
            "operation": "create",
            "content": {
                "kind": "ontology_module",
                "name": "Letters",
                "turtle": INCONSISTENT_MODULE,
            },
        },
    ],
    ids=["unacknowledged-failing-check", "inconsistent-model"],
)
def test_a_system_change_its_review_refuses_stays_open_with_its_findings(
    client: TestClient, blocker: JsonValue
) -> None:
    """The review's merge rules hold for the installation too: a check that fails needs a
    curator's acknowledgement, and an inconsistent data model never merges. The system
    change stays open for its curators, and the project waits for it."""
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    project_id = _project(api, "Fictional project under review")
    step: JsonValue = {"operation": "create", "item_id": STEP_ID, "content": content_of(STEP_FILE)}
    _stored_as_it_is(client, api, project_id, user.id, [step, blocker])
    before = _latest(api, project_id)

    assert ProjectId.parse(project_id) not in _runs(client, project_id, user.id)

    assert _latest(api, project_id) == before
    system = [
        change
        for change in api.change_sets(project_id, state="open")
        if change.title == SYSTEM_CHANGE_TITLE
    ]
    assert len(system) == 1
    assert api.review(system[0].change_set_id).open_findings.failing_check_ids
    assert _decisions(api, system[0].change_set_id) == []
    assert client.portal is not None
    with pytest.raises(DmwError, match="waiting for its move"):
        client.portal.call(_upgrade(client).require_runnable, ProjectId.parse(project_id))


CITATION_ID: Final = "019a1111-0000-7000-8000-000000000021"
DERIVED_ID: Final = "019a1111-0000-7000-8000-000000000022"


def test_a_version_named_in_prose_or_an_artifact_stays_as_it_is(client: TestClient) -> None:
    """PG-5: the system change moves the pins a definition's structured fields name, an
    artifact's `derived_from` among them, so the project is current afterwards. A
    description and a value an artifact records that name the replaced version keep it; that
    artifact gets no next version."""
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    project_id = _project(api, "Fictional citations")
    with _stored_by_a_release_2_server(client):
        _merged(
            api,
            project_id,
            "Fictional step",
            [{"operation": "create", "item_id": STEP_ID, "content": content_of(STEP_FILE)}],
        )
        step = api.item_reference(project_id, STEP_ID)
        assert step is not None
        citation: JsonValue = {
            "kind": "artifact",
            "name": "Fictional citation",
            "description": "Cites a step version.",
            "media_type": "application/json",
            "schema": "fictional-citation/1",
            "derived_from": [],
            "content": {"citation": step},
        }
        _merged(
            api,
            project_id,
            "Fictional Workflow and citation",
            [
                {
                    "operation": "create",
                    "item_id": WORKFLOW_ID,
                    "content": content_of({**workflow_file(step), "description": step}),
                },
                {"operation": "create", "item_id": CITATION_ID, "content": citation},
                {
                    "operation": "create",
                    "item_id": DERIVED_ID,
                    "content": {**citation, "name": "Fictional notes", "derived_from": [step]},
                },
            ],
        )
    cited = api.item_reference(project_id, CITATION_ID)

    assert _run(client, project_id, user.id).state is UpgradeState.CURRENT

    workflow = api.item_reference(project_id, WORKFLOW_ID)
    assert workflow is not None
    moved = json.loads(api.item_file(workflow))
    assert moved["steps"][0]["step"] == api.item_reference(project_id, STEP_ID) != step
    assert moved["description"] == step
    assert api.item_reference(project_id, CITATION_ID) == cited
    derived = api.item_reference(project_id, DERIVED_ID)
    assert derived is not None
    assert json.loads(api.item_file(derived))["derived_from"] == [
        api.item_reference(project_id, STEP_ID)
    ]


def test_a_project_that_needs_judgement_is_held_until_its_repair_merges(
    client: TestClient,
) -> None:
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    project_id = _project(api, "Fictional held project")
    with _stored_by_a_release_2_server(client):
        _merged(
            api,
            project_id,
            "Fictional release 2 items",
            [
                {
                    "operation": "create",
                    "item_id": HELD_SHAPES_ID,
                    "content": shapes("Fictional step inputs", INPUT_VARIABLES_OF_DEFINITIONS),
                },
                {
                    "operation": "create",
                    "item_id": QUESTION_ID,
                    "content": content_of(QUESTION_FILE),
                },
            ],
        )
    before = _latest(api, project_id)
    assert client.portal is not None
    # Held by its stored content alone, before any run has looked at it.
    with pytest.raises(DmwError, match="held for the DMW process ontology"):
        client.portal.call(_upgrade(client).require_runnable, ProjectId.parse(project_id))

    held = _run(client, project_id, user.id)

    assert held.state is UpgradeState.HELD
    assert [str(finding.location.item_id) for finding in held.findings] == [HELD_SHAPES_ID]
    assert _latest(api, project_id) == before
    with pytest.raises(DmwError) as refused:
        client.portal.call(_upgrade(client).require_runnable, ProjectId.parse(project_id))
    assert refused.value.details["rule"] == "process_ontology_upgrade"
    assert "Fictional step inputs" in str(refused.value.details["items"])
    # A change set that edits anything else does not merge.
    with pytest.raises(SeedingFailedError, match="held for the DMW process ontology"):
        _merged(
            api,
            project_id,
            "Fictional other edit",
            [
                {
                    "operation": "create",
                    "content": {"kind": "prompt", "name": "Fictional prompt", "text": "Hi.\n"},
                }
            ],
        )
    # The repair edits only the named item; the upgrade then runs again.
    shapes_now = api.item_reference(project_id, HELD_SHAPES_ID)
    assert shapes_now is not None
    _merged(
        api,
        project_id,
        "Fictional repair",
        [
            {
                "operation": "replace",
                "item_id": HELD_SHAPES_ID,
                "content": shapes("Fictional step inputs", WORKFLOW_STEPS_ONLY),
                "based_on": shapes_now.split("@", 1)[1],
            }
        ],
    )
    assert _stale_items(api, project_id, _latest(api, project_id)) == []
    merged = [change.title for change in api.change_sets(project_id, state="merged")]
    assert merged.count(SYSTEM_CHANGE_TITLE) == 1
    client.portal.call(_upgrade(client).require_runnable, ProjectId.parse(project_id))


def _refused(api: DmwApiClient, change_set_id: str) -> None:
    with pytest.raises(SeedingFailedError, match="held for the DMW process ontology"):
        merge_loader_change_set(api, change_set_id, "Fictional other edit")


def test_an_unrelated_merge_in_a_held_project_is_refused_at_every_start(tmp_path: Path) -> None:
    """The merge hold is read from the stored content: the same unrelated merge is refused
    before any run, after one, and once the server has started again without one."""
    settings = mongo_test_settings(tmp_path)
    try:
        with running_application(tmp_path, restartable=settings) as client:
            api = DmwApiClient(TestClientTransport(client))
            user = api.log_in(CURATOR_EMAIL, PASSWORD)
            project_id = _project(api, "Fictional held project")
            with _stored_by_a_release_2_server(client):
                _merged(
                    api,
                    project_id,
                    "Fictional release 2 items",
                    [
                        {
                            "operation": "create",
                            "item_id": HELD_SHAPES_ID,
                            "content": shapes(
                                "Fictional step inputs", INPUT_VARIABLES_OF_DEFINITIONS
                            ),
                        }
                    ],
                )
            unrelated = api.propose_change_set(
                project_id,
                "Fictional other edit",
                [
                    {
                        "operation": "create",
                        "content": {"kind": "prompt", "name": "Fictional prompt", "text": "Hi.\n"},
                    }
                ],
            ).change_set.change_set_id

            _refused(api, unrelated)
            assert _run(client, project_id, user.id).state is UpgradeState.HELD
            _refused(api, unrelated)

        with TestClient(create_app(settings)) as restarted:
            api = DmwApiClient(TestClientTransport(restarted))
            api.log_in(CURATOR_EMAIL, PASSWORD)
            _refused(api, unrelated)
    finally:
        release_test_database(settings)


def test_a_pin_of_an_older_version_in_old_terms_holds_the_project(client: TestClient) -> None:
    """AR-01's reachable references: the latest files name only 1.0.0's terms, but the
    Workflow still pins the step's earlier version, which a run would read."""
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    project_id = _project(api, "Fictional older pin")
    with _stored_by_a_release_2_server(client):
        _merged(
            api,
            project_id,
            "Fictional step",
            [{"operation": "create", "item_id": STEP_ID, "content": content_of(STEP_FILE)}],
        )
        older = api.item_reference(project_id, STEP_ID)
        assert older is not None
        _merged(
            api,
            project_id,
            "Fictional Workflow and step",
            [
                {
                    "operation": "create",
                    "item_id": WORKFLOW_ID,
                    "content": content_of(workflow_file(older)),
                },
                {
                    "operation": "replace",
                    "item_id": STEP_ID,
                    "content": content_of({**STEP_FILE, "instructions": "Name the input."}),
                    "based_on": older.split("@", 1)[1],
                },
            ],
        )
    assert _stale_items(api, project_id, _latest(api, project_id)) == []
    assert client.portal is not None

    with pytest.raises(DmwError, match="held for the DMW process ontology"):
        client.portal.call(_upgrade(client).require_runnable, ProjectId.parse(project_id))
    held = _run(client, project_id, user.id)
    assert held.state is UpgradeState.HELD
    assert [str(finding.location.item_id) for finding in held.findings] == [WORKFLOW_ID]


def _bindings(module: str, libraries: dict[str, JsonValue]) -> JsonValue:
    return {
        "kind": "artifact",
        "name": "Project bindings",
        "description": "The fictional project's libraries.",
        "media_type": "application/json",
        "schema": "dmw-bindings/1",
        "derived_from": [],
        "content": {"module": module, "libraries": libraries},
    }


def _pinning(api: DmwApiClient, name: str, module: str, libraries: dict[str, JsonValue]) -> str:
    """A new project whose bindings pin these library versions."""
    project_id = _project(api, name)
    _merged(
        api,
        project_id,
        f"{name} bindings",
        [{"operation": "create", "content": _bindings(module, libraries)}],
    )
    return project_id


def _repair_inputs(api: DmwApiClient, project_id: str) -> None:
    """The curators' repair of `INPUT_VARIABLES_OF_DEFINITIONS`."""
    held = api.item_reference(project_id, HELD_SHAPES_ID)
    assert held is not None
    _merged(
        api,
        project_id,
        "Fictional repair",
        [
            {
                "operation": "replace",
                "item_id": HELD_SHAPES_ID,
                "content": shapes("Fictional step inputs", WORKFLOW_STEPS_ONLY),
                "based_on": held.split("@", 1)[1],
            }
        ],
    )


def test_a_library_reached_through_another_holds_by_the_one_pinned(client: TestClient) -> None:
    """The project P pins the library A, which pins the library B; only B names old terms.
    P is held while its closure is not current, named by its pin of A, and moves once A has
    moved; P never pins B itself."""
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    library_b = _project(api, "Fictional library B")
    with _stored_by_a_release_2_server(client):
        _merged(
            api,
            library_b,
            "Fictional release 2 items",
            [
                {"operation": "create", "content": _bindings("library", {})},
                {
                    "operation": "create",
                    "item_id": HELD_SHAPES_ID,
                    "content": shapes("Fictional step inputs", INPUT_VARIABLES_OF_DEFINITIONS),
                },
            ],
        )
    old_b = _latest(api, library_b)
    library_a = _pinning(api, "Fictional library A", "library", {library_b: old_b})
    pinned_a = _latest(api, library_a)
    project = _pinning(api, "Fictional project P", "project", {library_a: pinned_a})
    upgrade = _upgrade(client)
    portal = client.portal
    assert portal is not None

    def held_by() -> list[str]:
        found = portal.call(upgrade.preflight, ProjectId.parse(project))
        assert found is not None
        assert found.state is UpgradeState.HELD
        with pytest.raises(DmwError, match="held for the DMW process ontology"):
            portal.call(upgrade.require_runnable, ProjectId.parse(project))
        return [judgement.term for finding in found.findings for judgement in finding.judgements]

    # B is held: P is held, by its pin of A.
    assert held_by() == [pinned_a]
    # B is repaired, but A still pins the old B: P is still held, by its pin of A.
    _repair_inputs(api, library_b)
    assert held_by() == [pinned_a]
    # A moves to the repaired B, then P to that A.
    results = portal.call(
        partial(
            upgrade.upgrade_installation,
            [ProjectId.parse(p) for p in (library_b, library_a, project)],
            actor=UserId.parse(user.id),
            admission=_admit_every_pin,
            standing=installation_standing,
        )
    )
    assert {result.state for result in results.values()} == {UpgradeState.CURRENT}
    portal.call(upgrade.require_runnable, ProjectId.parse(project))
    bindings = next(
        entry.reference
        for entry in api.items(project, _latest(api, project).rsplit("@", 1)[-1])
        if entry.name == "Project bindings"
    )
    assert json.loads(api.item_file(bindings))["content"]["libraries"] == {
        library_a: _latest(api, library_a)
    }


EDIT_STEP_ID: Final = "019a1111-0000-7000-8000-000000000011"
EDIT_WORKFLOW_ID: Final = "019a1111-0000-7000-8000-000000000012"


def _edit_an_item(api: DmwApiClient, project_id: str) -> str:
    """A fictional "Edit an item" Workflow (ADR-0031 D2) in the project; its reference."""
    step: dict[str, JsonValue] = {
        "description": "A person edits one item version.",
        "format": "dmw-step/2",
        "inputs": {"item": {"accepts": ["text"], "required": False}},
        "instructions": "Edit the item and save.",
        "item_id": EDIT_STEP_ID,
        "kind": "human",
        "name": "Edit the fictional item",
        "response": {"kind": "propose_change"},
    }
    _merged(
        api,
        project_id,
        "Fictional edit step",
        [{"operation": "create", "item_id": EDIT_STEP_ID, "content": content_of(step)}],
    )
    pinned = api.item_reference(project_id, EDIT_STEP_ID)
    assert pinned is not None
    workflow: dict[str, JsonValue] = {
        "derived_from": None,
        "description": "Edit one item.",
        "exports": {"change_set": {"from_step": "edit", "part": "result"}},
        "format": "dmw-workflow/2",
        "item_id": EDIT_WORKFLOW_ID,
        "name": "Edit a fictional item",
        "purpose": "edit_item",
        "steps": [
            {
                "input_bindings": {},
                "key": "edit",
                "role": "main",
                "start": "on_request",
                "step": pinned,
            }
        ],
        "structure": {"kind": "sequence"},
    }
    _merged(
        api,
        project_id,
        "Fictional edit Workflow",
        [{"operation": "create", "item_id": EDIT_WORKFLOW_ID, "content": content_of(workflow)}],
    )
    reference = api.item_reference(project_id, EDIT_WORKFLOW_ID)
    assert reference is not None
    return reference


def _start(
    api: DmwApiClient, project_id: str, workflow: str, values: dict[str, JsonValue]
) -> JsonValue:
    return api.json(
        "POST",
        f"/projects/{project_id}/threads",
        json_body={
            "title": "Fictional repair",
            "workflow": workflow,
            "bindings": {
                "content_version": _latest(api, project_id),
                "corpus_version": None,
                "subject": None,
            },
            "settings": None,
            "client_request_id": f"fictional-repair-{str(values.get('edit.item', ''))[-8:]}",
            "input_values": values,
        },
    )


def test_a_held_project_starts_only_the_edit_thread_of_a_named_item(client: TestClient) -> None:
    """The repair runs in the app: a held project refuses an ordinary Thread and an edit
    Thread of another item, starts an "Edit an item" Thread of a named item, and the
    repair's merge releases it."""
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    project_id = _project(api, "Fictional repair in the app")
    with _stored_by_a_release_2_server(client):
        edit_workflow = _edit_an_item(api, project_id)
        _merged(
            api,
            project_id,
            "Fictional release 2 items",
            [
                {
                    "operation": "create",
                    "item_id": HELD_SHAPES_ID,
                    "content": shapes("Fictional step inputs", INPUT_VARIABLES_OF_DEFINITIONS),
                },
            ],
        )
    assert _run(client, project_id, user.id).state is UpgradeState.HELD
    held_shapes = api.item_reference(project_id, HELD_SHAPES_ID)
    edit_step = api.item_reference(project_id, EDIT_STEP_ID)
    assert held_shapes is not None
    assert edit_step is not None

    with pytest.raises(SeedingFailedError, match="only an edit Thread of one of these items"):
        _start(api, project_id, edit_workflow, {})
    with pytest.raises(SeedingFailedError, match="only an edit Thread of one of these items"):
        _start(api, project_id, edit_workflow, {"edit.item": edit_step})
    # By destination, as the web app's "Edit by hand" names it.
    started = _start(api, project_id, edit_workflow, {"edit.item": held_shapes})
    assert isinstance(started, dict)

    # Its repair merges, and the project is current again.
    _merged(
        api,
        project_id,
        "Fictional repair",
        [
            {
                "operation": "replace",
                "item_id": HELD_SHAPES_ID,
                "content": shapes("Fictional step inputs", WORKFLOW_STEPS_ONLY),
                "based_on": held_shapes.split("@", 1)[1],
            }
        ],
    )
    assert client.portal is not None
    client.portal.call(_upgrade(client).require_runnable, ProjectId.parse(project_id))


@pytest.mark.library_seed
def test_the_installation_replays_the_library_history_into_its_own_project(
    tmp_path: Path,
) -> None:
    """The seed load is the library's system change (V21): at a start, the installation
    replays the library's history, which passes through release 2's held states, into the
    DMW project, which only it changes; `items/` brings every item, shapes and questions
    included, to 1.0.0, so it needs no system change."""
    settings = mongo_test_settings(tmp_path)
    server = settings.server.model_copy(update={"dmw_library_seed_directory": LIBRARY_SEED})
    try:
        with TestClient(
            build_application(settings.model_copy(update={"server": server}))
        ) as client:
            resources: ApplicationResources = client.app_state["application_resources"]
            published = resources.dmw_library
            portal = client.portal
            assert published is not None
            assert portal is not None
            library = _wait_for(lambda: published.project, within=_LIBRARY_INSTALLED_WITHIN)
            content = resources.content
            merged = portal.call(
                partial(
                    content.project_change_sets.list_change_sets,
                    library,
                    state=ChangeSetState.MERGED,
                    limit=200,
                )
            )
            assert len(merged) >= len(list((LIBRARY_SEED / "history").glob("*.json")))
            found = portal.call(content.process_ontology.preflight, library)
            assert found is not None
            assert found.state is UpgradeState.CURRENT
    finally:
        release_test_database(settings)
