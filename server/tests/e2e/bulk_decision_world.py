"""A batch's results waiting at their acceptance steps, for the walk of their decision together
(#100 cut 2; the orchestrator, 19 Nov 20:25), staged for `just sandbox walk`.

    python -m tests.e2e.bulk_decision_world --sandbox-stage

Stages, through every real module and a fake connector, with no LLM, once per language:
- a Run of the same Workflow that marked the batch's first entry before it: its proposal is
  older, so accepting the batch's result there would close it, and the bulk read leaves that
  one out, saying why;
- "batch-en" / "batch-de": a batch over four fictional entries that leaves reviews for the end,
  each Run waiting at its acceptance step with its agent's marks;
- "alone-en" / "alone-de": the call that decides the last of them on its own screen's key; the
  walk makes it just before the curator's decision together reaches the server (`drop` with
  `first`), so that decision finds it decided and leaves it open, and its answer is lost, so the
  curator tries again.
The stage's administrator, Ada Fictional, hosts every Run. Fictional people and texts only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Final

from dmw.kernel.json_forms import compact_json_text
from tests.api.routes.threads.test_threads_routes import _tool
from tests.api.threads_setup import (
    _ok,
    accept_turn,
    build_api_world,
    connected_connector,
    message,
    receive_until,
)
from tests.e2e.run_actions_world import ANNOTATIONS
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.e2e.skip_states_world import ACCEPT_STEP, _ChangeSet, _workflow, items_until
from tests.support import at, facts_of
from tests.threads.batch_support import REVIEW_OUTPUT_STEP
from tests.threads.fictional_threads import finished_payload

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.api.threads_setup import ApiWorld

ENTRIES: Final = {
    "en": (
        ("1/2", "Ortwin Fabelmann, notary.\n1. Buys a house in Sonstwo; sealed."),
        ("1/3", "Ortwin Fabelmann, canon.\n1. Leaves a vineyard in Sonstwo; recorded."),
        ("1/4", "Ortwin Fabelmann, scribe.\n1. Copies a charter in Sonstwo; paid."),
    ),
    "de": (
        ("2/1", "Ortwin Fabelmann, vicar.\n1. Asks for a chapel in Sonstwo; granted."),
        ("2/2", "Ortwin Fabelmann, dean.\n1. Sells a mill in Sonstwo; sealed."),
        ("2/3", "Ortwin Fabelmann, cantor.\n1. Founds a school in Sonstwo; recorded."),
        ("2/4", "Ortwin Fabelmann, sexton.\n1. Mends a bell in Sonstwo; paid."),
    ),
}
"""Each language's batch covers its own entries; the English one also the world's own, 1/1."""


def _imported(world: ApiWorld) -> tuple[str, dict[str, str]]:
    """The corpus with every entry added: its version, and each entry's reference by key."""
    bindings = at(facts_of(world.thread_body), "bindings")
    corpus_version = str(at(bindings, "corpus_version"))
    corpus_id, _, _ = corpus_version.partition("@")
    imported = _ok(
        world.client.post(
            f"/api/corpora/{corpus_id}/imports",
            json={
                "mode": "upsert",
                "expected_version": corpus_version,
                "segmentation": None,
                "documents": [
                    {"key": key, "text": text, "metadata": {}}
                    for entries in ENTRIES.values()
                    for key, text in entries
                ],
            },
            headers=world.headers,
        )
    )
    version = str(imported["version"])
    listing = _ok(
        world.client.get(
            f"/api/corpora/{corpus_id}/versions/{version.split('@')[1]}/documents",
            headers=world.headers,
        )
    )
    documents = listing["documents"]
    assert isinstance(documents, list)
    return version, {str(at(each, "key")): str(at(each, "reference")) for each in documents}


def _marks(world: ApiWorld, connector: WebSocketTestSession) -> None:
    """The next agent turn marks its entry's person and place and finishes."""
    start = receive_until(connector, "turn.start")["payload"]
    assert isinstance(start, dict)
    accept_turn(connector, start)
    submitted = _tool(
        world,
        str(at(start, "mcp", "token")),
        "submit_annotations",
        {
            "annotations": [
                {"segment_path": path, "quote": words, "label": label}
                for path, words, label in ANNOTATIONS
            ]
        },
    )
    assert submitted["isError"] is False, submitted
    connector.send_text(message("turn.finished", finished_payload(str(start["turn_id"]))))
    receive_until(connector, "turn.finished.ack")


def _earlier_marks(
    world: ApiWorld,
    connector: WebSocketTestSession,
    *,
    language: str,
    workflow: str,
    content_version: str,
    corpus_version: str,
    subject: str,
) -> None:
    """A Run of the same Workflow marks `subject` first; its review then waits."""
    facts = facts_of(world.thread_body)
    bindings = facts["bindings"]
    assert isinstance(bindings, dict)
    started = _ok(
        world.client.post(
            f"/api/projects/{world.project_id}/threads",
            json={
                "title": f"Mark the entry first ({language})",
                "workflow": workflow,
                "bindings": {
                    **bindings,
                    "subject": subject,
                    "corpus_version": corpus_version,
                    "content_version": content_version,
                },
                "settings": facts["settings"],
                "client_request_id": f"earlier-{language}",
            },
            headers=world.headers,
        ),
        201,
    )
    thread_id = str(started["thread_id"])
    _ok(
        world.client.post(
            f"/api/threads/{thread_id}/attach",
            json={"connector_id": world.connector_id},
            headers=world.headers,
        )
    )
    _marks(world, connector)
    _ok(world.client.post(f"/api/threads/{thread_id}/detach", headers=world.headers))


def _batch(
    world: ApiWorld,
    connector: WebSocketTestSession,
    *,
    language: str,
    workflow: str,
    content_version: str,
    corpus_version: str,
    keys: list[str],
) -> str:
    """A batch over `keys` that leaves reviews for the end; each Run's agent marks its entry,
    and its acceptance step waits."""
    facts = facts_of(world.thread_body)
    planned = _ok(
        world.client.post(
            f"/api/projects/{world.project_id}/batches",
            json={
                "title": f"Mark the fictional entries ({language})",
                "workflow": workflow,
                "content_version": content_version,
                "corpus_version": corpus_version,
                "scope": {"documents": keys},
                "settings": {
                    "concurrency": 1,
                    "human_steps": "skip",
                    "change_sets": {"mode": "per_item"},
                },
                "thread_settings": facts["settings"],
                "connector_id": world.connector_id,
                "client_request_id": f"bulk-batch-{language}",
            },
            headers=world.headers,
        ),
        201,
    )
    batch_id = str(planned["batch_id"])
    _ok(world.client.post(f"/api/batches/{batch_id}/start", headers=world.headers))
    for _ in keys:
        _marks(world, connector)
    _all_waiting(world, batch_id, len(keys))
    return batch_id


def _all_waiting(world: ApiWorld, batch_id: str, count: int) -> None:
    def waiting(items: list[JsonValue]) -> bool | None:
        states = [at(item, "state") for item in items]
        return True if states.count("waiting_for_human") == count else None

    items_until(world, batch_id, waiting, "Every Run's waiting at its acceptance")


def _decided_alone(world: ApiWorld, batch_id: str) -> str:
    """The call that decides the batch's last result that may go with the others, as its own
    screen does (`answer_key`), as JSON text for the walk's `request`."""
    read = _ok(world.client.get(f"/api/batches/{batch_id}/acceptances", headers=world.headers))
    results = read["results"]
    assert isinstance(results, list)
    together = [each for each in results if at(each, "bulk_refusal") is None]
    assert len(together) >= 3, read
    last = together[-1]
    entry = at(last, "request_entry")
    return compact_json_text(
        {
            "method": "POST",
            "path": f"/api/threads/{at(last, 'thread_id')}/human-inputs",
            "body": {
                "answers_entry": entry,
                "choice": "accept",
                "client_request_id": f"result-{entry}-accept",
            },
        }
    )


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    ada = administrator(world)
    client.cookies.clear()
    change_set = _ChangeSet(client, world)
    (annotate,) = change_set.refs("step")
    review = change_set.create("step", REVIEW_OUTPUT_STEP.model_dump(mode="json"))
    accept = change_set.create("step", ACCEPT_STEP.model_dump(mode="json"))
    workflow = change_set.create(
        "workflow",
        _workflow(
            "Annotate, review and accept",
            [
                ("annotate", annotate, {}),
                ("review", review, {"annotations": {"from_step": "annotate", "part": "result"}}),
                ("accept", accept, {"result": {"from_step": "review", "part": "result"}}),
            ],
        ),
    )
    content_version = change_set.version()
    corpus_version, references = _imported(world)
    keys = {
        "en": ["1/1", *(key for key, _ in ENTRIES["en"])],
        "de": [key for key, _ in ENTRIES["de"]],
    }
    pages: dict[str, str] = {}
    with connected_connector(world) as connector:
        for language, listed in keys.items():
            _earlier_marks(
                world,
                connector,
                language=language,
                workflow=workflow,
                content_version=content_version,
                corpus_version=corpus_version,
                subject=references[listed[0]],
            )
            batch_id = _batch(
                world,
                connector,
                language=language,
                workflow=workflow,
                content_version=content_version,
                corpus_version=corpus_version,
                keys=listed,
            )
            pages[f"batch-{language}"] = f"/batches/{batch_id}"
            pages[f"alone-{language}"] = _decided_alone(world, batch_id)
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the batches
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
