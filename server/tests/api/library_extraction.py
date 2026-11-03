"""The pinned library extraction world: a fake connector, the seeded fictional library bound
to a project, and its extraction thread. Used by the API tests of the seeded library and by
the end-to-end runs of every library Workflow (tests/e2e/library_project.py)."""

from __future__ import annotations

import base64
from contextlib import contextmanager
from dataclasses import dataclass, replace
from functools import cache
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.definition_files import PROCESS_CONTENT_TYPES, lifecycle_field
from dmw.content.process.definition_references import ReferencePurpose, structured_references
from dmw.content.process.lifecycle import lifecycle_transition_problem
from dmw.content.public.project import read_item_file
from dmw.kernel.checks import CheckStatus
from dmw.kernel.json_forms.rfc8785 import jcs_digest
from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from dmw.seeding.process_seed import git_blob_id
from dmw.seeding.review_reads import WITHOUT_BLOCKS, nested_value, review_path
from dmw.seeding.saved_runs import ReplayedChangeSet
from dmw.threads.protocol.tool_turns import TOOL_RUNS_FEATURE
from tests.api.routes.data.test_instance_data_routes import (
    MODEL,
    _ok,
)
from tests.api.threads_setup import SERVER_ORIGIN, SUBPROTOCOL, message, receive_until
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport
from tests.support import at, each, facts_of
from tests.threads.fictional_threads import capability_report, finished_payload

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from dmw.seeding import ProcessSeed
    from dmw.seeding.change_set_history import ChangeSetHistory
    from dmw.seeding.process_seed import SeedItem
    from dmw.seeding.saved_runs import ReplayedItem
    from tests.api.threads_setup import ApiWorld

LIBRARY = Path(__file__).resolve().parents[2] / "seed" / "library"
WORKFLOW = "01a15e6f-3a8e-702a-97f7-3ac811a95a50"
"""The extraction these tests run: "Extraction: extract instance data", a small four-step
extraction (prepare, extract, review, accept) that exercises the engine. It is a test fixture,
not a shipped Workflow: F158 (Johannes, 3 Nov) retires it from the library for its successor,
covered by tests/e2e/test_library_redesign_knowledge_runs.py. Once the library's items no
longer hold it, `current_library` takes its last version from the library's history, as a
fresh install's replay made it, and keeps it out of the test library's `retired`."""


@contextmanager
def connected_connector(
    world: ApiWorld, features: Sequence[str] = (TOOL_RUNS_FEATURE,)
) -> Iterator[WebSocketTestSession]:
    """The fake connector supports both tool turns and agent turns, and speaks `features`; a
    current connector speaks every feature the server does (`SERVER_FEATURES`)."""
    with world.client.websocket_connect(
        "/api/connectors/live", subprotocols=[SUBPROTOCOL]
    ) as socket:
        challenge = socket.receive_json()
        nonce = challenge["payload"]["nonce"]
        signature = world.private_key.sign(
            f"dmw-connector-auth/1\n{SERVER_ORIGIN}\n{world.connector_id}\n{nonce}".encode()
        )
        socket.send_text(
            message(
                "auth.response",
                {
                    "connector_id": world.connector_id,
                    "signature": base64.urlsafe_b64encode(signature).rstrip(b"=").decode(),
                    "connector_version": "0.0.1-fictional",
                    "protocol_versions": [1],
                    "features": list(features),
                },
            )
        )
        assert socket.receive_json()["type"] == "connection.welcome"
        socket.send_text(
            message(
                "connector.hello",
                {
                    "report": capability_report(),
                    "running_turns": [],
                    "live_agent_sessions": [],
                    "pending_result_turn_ids": [],
                },
            )
        )
        # With `workspaces/1`, the server tells it of the host's workspaces first.
        receive_until(socket, "connector.hello.ack")
        yield socket


def prepare(
    socket: WebSocketTestSession, start: dict[str, JsonValue], expanded: JsonValue = None
) -> None:
    """The connector finishes the expand tool's turn with `expanded`; without it, with the
    units unchanged, the answer of an empty abbreviation table."""
    units = at(start, "tool", "inputs", "units", "value") if expanded is None else expanded
    assert isinstance(units, list)
    finish_tool(socket, start, {"expanded": ("text_units", units)})


def upload_output(
    world: ApiWorld, start: dict[str, JsonValue], output: str, content: bytes
) -> JsonValue:
    """The connector uploads the bulk of a tool turn's output `output` (P-7: a corpus import's
    documents, an HTML page) to the turn's upload URL; the file as the server keeps it,
    `{sha256, size_bytes}`, for the output's value."""
    uploaded = world.client.put(
        f"{at(start, 'output_upload', 'url')}/{output}",
        content=content,
        headers={"Authorization": f"Bearer {at(start, 'output_upload', 'token')}"},
    )
    return _ok(uploaded)


def finish_tool(
    socket: WebSocketTestSession,
    start: dict[str, JsonValue],
    outputs: Mapping[str, tuple[str, JsonValue]],
) -> None:
    """The connector accepts a tool turn and finishes it with `outputs`, each output's kind
    and value by its name, as the tool wrote them, in the runtime and with the embedding model
    the turn asked for; then the server's ack."""
    assert at(start, "route", "kind") == "tool_runtime"
    turn: dict[str, JsonValue] = {"turn_id": start["turn_id"], "attempt": start["attempt"]}
    socket.send_text(message("turn.accepted", turn))
    written: dict[str, JsonValue] = {
        name: {"kind": kind, "value": value, "digest": jcs_digest(value)}
        for name, (kind, value) in outputs.items()
    }
    runtime: dict[str, JsonValue] = {
        "runtime": str(at(start, "route", "runtime")),
        "runtime_version": "24.3.0",
        "sdk_version": "1.0.0",
    }
    tool = at(start, "tool")
    assert isinstance(tool, dict)
    if (model := tool.get("model")) is not None:
        runtime["model"] = model
    socket.send_text(
        message(
            "turn.finished",
            {
                **turn,
                "outcome": "completed",
                "tool_run": {
                    "runtime": runtime,
                    "run_digest": str(at(start, "tool", "run_digest")),
                    "memoized": False,
                    "outputs": written,
                    "usage": finished_payload(str(start["turn_id"]))["usage"],
                },
                "provider_contact": "none",
                "problem": None,
                "started_at": "2026-10-20T09:00:00.000Z",
                "finished_at": "2026-10-20T09:00:01.000Z",
            },
        )
    )
    receive_until(socket, "turn.finished.ack")


def library_thread(world: ApiWorld, library_project_id: str) -> None:
    """Bind the project to the seeded library and start the library extraction thread."""
    bindings = bind_library(world, library_project_id)
    api = DmwApiClient(TestClientTransport(world.client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    world.thread_body = _ok(
        world.client.post(
            f"/api/projects/{world.project_id}/threads",
            headers=world.headers,
            json={
                "title": "Extract the fictional entry",
                "workflow": api.item_reference(library_project_id, WORKFLOW),
                "bindings": bindings,
                "settings": facts_of(world.thread_body)["settings"],
                "client_request_id": "library-extraction",
            },
        ),
        201,
    )


def seed_library(world: ApiWorld) -> str:
    """Seed the current library, the costly part of the world; the library's project ID."""
    api = DmwApiClient(TestClientTransport(world.client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    return seed_processes(
        api, current_library(), project_name="Fictional library", user=user
    ).project_id


def current_library() -> ProcessSeed:
    """The shipped library as a new project can hold it, without the history that made it:
    its items but those no new item may be (deprecated ones, which only a history makes).
    The rest pin one another's current versions (`seed/library/repin.py --check`, run by
    tests/seed/test_library_seed.py), but for the roots repin.py holds (`HELD_ROOTS`): the
    older versions they pin, and what those pin, are replayed first from the history as one
    change set, as a fresh install's history replay makes them. History replay
    is defended by `test_the_installation_replays_the_library_history_into_its_own_project`
    in tests/content/upgrades/test_process_ontology_upgrade.py; first-start/restart by
    tests/api/test_dmw_library_labels.py and tests/api/test_dmw_library_restart.py, sharing
    tests/api/shipped_library.py's starts."""
    seed = read_process_seed(LIBRARY)
    layers = tuple(
        replace(layer, items=tuple(item for item in layer.items if _may_start(item)))
        for layer in seed.layers
    )
    items = tuple(item for layer in layers for item in layer.items)
    held = _held_versions(seed.history, items, _retired_fixtures(seed.history, items))
    retired = tuple(entry for entry in seed.retired if str(entry.item_id) != WORKFLOW)
    return replace(seed, layers=layers, history=held, retired=retired)


@cache
def held_pins() -> Mapping[str, ReplayedItem]:
    """The versions the shipped library's items pin that none of them is, by pin, each as the
    history recorded it: what only the held roots reach (`HELD_ROOTS`), and the fixture
    `WORKFLOW` once the library retired it."""
    seed = read_process_seed(LIBRARY)
    items = tuple(item for layer in seed.layers for item in layer.items if _may_start(item))
    current = {f"{item.file.item_id}@{item.blob}" for item in items}
    needed = _held_items(seed.history, items, _retired_fixtures(seed.history, items))
    return MappingProxyType({pin: item for pin, item in needed.items() if pin not in current})


def _retired_fixtures(
    history: tuple[ChangeSetHistory, ...], items: tuple[SeedItem, ...]
) -> tuple[ReplayedItem, ...]:
    """`WORKFLOW`'s last recorded version, when the library's items no longer hold it."""
    if any(str(item.file.item_id) == WORKFLOW for item in items):
        return ()
    recorded = [
        item
        for past in history
        for change_set in past.change_sets
        for listed in (change_set.items, *(revision.items for revision in change_set.revisions))
        for item in listed
        if item.item_id == WORKFLOW and item.file is not None
    ]
    return tuple(recorded[-1:])


def _held_versions(
    history: tuple[ChangeSetHistory, ...],
    items: tuple[SeedItem, ...],
    fixtures: tuple[ReplayedItem, ...] = (),
) -> tuple[ChangeSetHistory, ...]:
    """The versions `items` and `fixtures` pin that none of them is, what those pin in turn,
    current or not, and the fixtures themselves, each as the history recorded it, in one
    change set; none if every pin is current and there is no fixture."""
    needed = _held_items(history, items, fixtures)
    if not needed:
        return ()
    held = ReplayedChangeSet(
        recorded_change_set_id="held-roots",
        title="The versions the held roots pin",
        merged=True,
        merge_reason="Replayed from the history before items/, as a fresh install does.",
        items=tuple(needed.values()),
    )
    return (history[-1].model_copy(update={"change_sets": (held,)}),)


def _held_items(
    history: tuple[ChangeSetHistory, ...],
    items: tuple[SeedItem, ...],
    fixtures: tuple[ReplayedItem, ...] = (),
) -> dict[str, ReplayedItem]:
    """The versions `items` pin that none of them is, and every version those pin in turn, by
    pin; each fixture, and everything it pins, as older versions. A current version an older
    one pins is in it too: the change set is replayed before items/ makes the current ones, so
    what it pins must be in it (as a fresh install's history built it before them)."""
    recorded = {
        f"{item.item_id}@{git_blob_id(item.file.encode())}": item
        for past in history
        for change_set in past.change_sets
        for listed in (change_set.items, *(revision.items for revision in change_set.revisions))
        for item in listed
        if item.file is not None
    }
    current = {f"{item.file.item_id}@{item.blob}" for item in items}
    pending = [(item.file.content, False) for item in items if item.stored_as_written]
    needed: dict[str, ReplayedItem] = {}
    for fixture in fixtures:
        assert fixture.file is not None
        needed[f"{fixture.item_id}@{git_blob_id(fixture.file.encode())}"] = fixture
        pending.append((read_item_file(fixture.file.encode()).content, True))
    while pending:
        content, older = pending.pop()
        for _path, pin in structured_references(
            content, {}, purpose=ReferencePurpose.EVERY, types=core_types()
        ):
            if pin in needed or pin not in recorded or (pin in current and not older):
                continue
            needed[pin] = recorded[pin]
            pending.append((read_item_file(str(recorded[pin].file).encode()).content, True))
    return needed


def _may_start(item: SeedItem) -> bool:
    content = item.file.content
    if not isinstance(content, PROCESS_CONTENT_TYPES):
        return True
    return lifecycle_transition_problem(None, lifecycle_field(content)) is None


def bind_library(world: ApiWorld, library_project_id: str) -> dict[str, JsonValue]:
    """Bind the project to the seeded library, with the fictional model and the extraction's
    roles; the world's Thread bindings at the bound content."""
    model: list[JsonValue] = [
        {"operation": "create", "content": item.model_dump(mode="json")} for item in MODEL
    ]
    return pin_library(
        world, library_project_id, EXTRACTION_ITEMS, workflows=(WORKFLOW,), edits=model
    )


@dataclass(frozen=True, slots=True)
class OwnItem:
    """An item of the project's own that the bindings give a role: its stable fictional ID,
    which keeps the bindings readable, and its content as the API takes it."""

    role: str
    item_id: str
    content: dict[str, JsonValue]


def prompt_item(role: str, item_id: str, name: str, text: str) -> OwnItem:
    return OwnItem(
        role, item_id, {"kind": "prompt", "name": name, "text": text, "description": text}
    )


EXTRACTION_ITEMS: Final = (
    prompt_item(
        "corpus_description",
        "019a0000-0000-7000-8000-000000000001",
        "Fictional register",
        "An invented register of clerics.",
    ),
    prompt_item(
        "annotation_guideline",
        "019a0000-0000-7000-8000-000000000002",
        "Fictional extraction guideline",
        "Extract only explicit facts.",
    ),
    prompt_item(
        "ontology_conventions",
        "019a0000-0000-7000-8000-000000000003",
        "Fictional conventions",
        "Use only the pinned fictional model.",
    ),
    OwnItem(
        "abbreviation_table",
        "019a0000-0000-7000-8000-000000000004",
        {
            "kind": "artifact",
            "name": "Fictional abbreviations",
            "description": "Empty fictional abbreviation table.",
            "derived_from": [],
            "media_type": "application/json",
            "schema": "dmw-abbreviation-table/1",
            "content": {"entries": [], "case_sensitive": True, "source": "Fictional test"},
        },
    ),
)
"""What the library's extraction reads, by role."""


def pin_library(
    world: ApiWorld,
    library_project_id: str,
    own: Sequence[OwnItem],
    *,
    workflows: Sequence[str],
    bound: Mapping[str, str] | None = None,
    edits: Sequence[JsonValue] = (),
) -> dict[str, JsonValue]:
    """A reviewed change set that creates `own` and the project's bindings: they pin the
    library's latest version, give each role its item of `own` or of `bound` (items the project
    holds already, by ID), and name the library `workflows` the project runs; with `edits`
    before them. The world's Thread bindings at the content it merged."""
    client = world.client
    api = DmwApiClient(TestClientTransport(client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    library_version = api.project_content(library_project_id).latest_version
    roles: dict[str, JsonValue] = {**(bound or {}), **{item.role: item.item_id for item in own}}
    created: list[JsonValue] = [
        {"operation": "create", "item_id": item.item_id, "content": item.content} for item in own
    ]
    pins: JsonValue = {
        "operation": "create",
        "content": {
            "kind": "artifact",
            "derived_from": [],
            "name": "Fictional bindings",
            "description": "Binds the library's roles to fictional data.",
            "media_type": "application/json",
            "schema": "dmw-bindings/1",
            "content": {
                "module": "project",
                "libraries": {library_project_id: str(library_version)},
                "roles": roles,
                "workflows": list(workflows),
            },
        },
    }
    # PCQ-5 checks only the project's own Workflows and those its bindings name.
    head = merge_reviewed(world, "Bind the fictional project", [*edits, *created, pins])
    content = _ok(client.get(f"/api/projects/{world.project_id}/content", headers=world.headers))
    bindings = facts_of(world.thread_body)["bindings"]
    assert isinstance(bindings, dict)
    return {**bindings, "content_version": f"{content['collection_id']}@{head}"}


def merge_reviewed(
    world: ApiWorld, title: str, edits: Sequence[JsonValue], *, acknowledging: str | None = None
) -> str:
    """A curator proposes `edits` in the world's project and merges them once the review shows
    no open finding to acknowledge; the head merged. With `acknowledging`, the curator's note,
    they acknowledge the conflicts the review reports (reviews.md R-3), as a change meant to
    alter a used term's meaning needs; a failing or unrunnable check still stops the merge."""
    api = DmwApiClient(TestClientTransport(world.client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    view = _ok(
        world.client.post(
            f"/api/projects/{world.project_id}/content/change-sets",
            headers=world.headers,
            json={"title": title, "edits": list(edits)},
        ),
        201,
    )
    change_set_id = str(at(view, "change_set", "change_set_id"))
    review = api.review(change_set_id)
    findings = review.open_findings
    acknowledgement: JsonValue = None
    if findings.needs_acknowledgement:
        only_conflicts = not findings.failing_check_ids and not findings.not_runnable_check_ids
        if acknowledging is None or not only_conflicts or not findings.conflict_finding_count:
            checked = _ok(
                world.client.get(f"/api/content/change-sets/{change_set_id}", headers=world.headers)
            )
            raise AssertionError(findings, _failing_findings(checked["checks"]))
        seen = api.json("GET", review_path(change_set_id), query=WITHOUT_BLOCKS)
        acknowledgement = {
            "check_run_id": nested_value(seen, "review", "checks", "check_run_id"),
            "conflict_check_id": nested_value(seen, "conflict_check", "conflict_check_id"),
            "note": acknowledging,
        }
    api.merge(
        change_set_id, review.review.head, f"Reviewed: {title}.", acknowledgement=acknowledgement
    )
    return str(view["head"])


def _failing_findings(checks: JsonValue) -> list[str]:
    """What each failing check of a change set's check run found, model and process alike."""
    reports = [checks, at(checks, "process")] if isinstance(checks, dict) else []
    return [
        f"{at(result, 'title')}: {at(finding, 'message')} ({at(finding, 'focus')})"
        for report in reports
        if isinstance(report, dict)
        for result in each(report, "results")
        if at(result, "status") == CheckStatus.FAILED
        for finding in each(result, "findings")
    ]


def extractions(world: ApiWorld) -> list[dict[str, JsonValue]]:
    listing = _ok(
        world.client.get(
            f"/api/projects/{world.project_id}/knowledge-data/extractions", headers=world.headers
        )
    )
    results = []
    for summary in each(listing, "items"):
        thread, number = str(at(summary, "source")).split("#")
        results.append(
            _ok(
                world.client.get(
                    f"/api/knowledge-data/extractions/{thread}/{number}", headers=world.headers
                )
            )
        )
    return results
