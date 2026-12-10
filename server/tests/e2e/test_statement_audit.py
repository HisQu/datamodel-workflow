"""The statement audit of the ESWC evaluation (docs/evaluation/statement-audit/): one accepted
statement, produced by a real Run through the server (Extraction (new) on Ortwin's invented
vita, `extracted_world`), traced by SPARQL over the graphs the server serves. Fictional
data only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.accounts.domain.permission_sets import SystemGroup
from dmw.kernel.json_forms import readable_json_bytes
from tests.api.account_signup import signed_in_invitee
from tests.api.library_extraction import extractions
from tests.api.project_groups import curate_kind, project_group_id
from tests.content.reviews.test_shape_blocks import MONKS_HAVE_NAMES, _example
from tests.e2e.library_project import OWN_ITEMS
from tests.e2e.statement_audit import Evidence, collect, evidence_directory
from tests.support import at

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue

    from tests.api.companion_captures_setup import SeededLibrary
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration

CORPUS_DESCRIPTION: Final = next(item for item in OWN_ITEMS if item.role == "corpus_description")
"""The project's corpus description, a prompt the extracting agent reads by its role."""
SECOND_CURATOR: Final = "bo.fictional@example.invalid"


def test_discover_the_graphs_of_the_accepted_vita(
    extracted_world: ApiWorld, seeded_library: SeededLibrary, tmp_path: Path
) -> None:
    world = extracted_world
    records = extractions(world)
    accepted = [
        str(at(record, "source")) for record in records if at(record, "state") == "accepted"
    ]
    out = evidence_directory(tmp_path) / "discover"
    out.mkdir(parents=True, exist_ok=True)
    (out / "extractions.json").write_bytes(readable_json_bytes(records))
    evidence = Evidence()
    try:
        collect(evidence, world, seeded_library.library_project_id, release=accepted)
    finally:
        evidence.save(out, {})
    assert accepted


def test_discover_the_refusals_and_a_reviewed_prompt_change(
    extracted_world: ApiWorld, seeded_library: SeededLibrary, tmp_path: Path
) -> None:
    world = extracted_world
    out = evidence_directory(tmp_path) / "discover-changes"
    out.mkdir(parents=True, exist_ok=True)
    found: dict[str, JsonValue] = {}

    try:
        _make_changes(world, found)
    finally:
        (out / "responses.json").write_bytes(readable_json_bytes(found))
    evidence = Evidence()
    try:
        collect(evidence, world, seeded_library.library_project_id, release=[])
    finally:
        evidence.save(out, {})
    assert at(found, "merge", "status") == 200, found["merge"]


def _make_changes(world: ApiWorld, found: dict[str, JsonValue]) -> None:
    client, ada, project = world.client, world.headers, world.project_id
    # A change that brings a SHACL violation: a shape and an example it rejects.
    shapes_and_example: JsonValue = [
        {
            "operation": "create",
            "content": {"kind": "shapes", "name": "Monks have names", "turtle": MONKS_HAVE_NAMES},
        },
        {
            "operation": "create",
            "content": _example("A nameless monk", "ex:gerold a ex:Monk .").model_dump(mode="json"),
        },
    ]
    change_set, head = _propose(world, ada, "A nameless monk", shapes_and_example)
    refused = client.post(
        f"/api/content/change-sets/{change_set}/merge",
        headers=ada,
        json={"reviewed_head": head, "reason": "Fictional."},
    )
    found["shacl_refusal"] = {"status": refused.status_code, "body": refused.json()}

    # A second curator, and a rule that an administrator's own approval of process work
    # never counts.
    group = project_group_id(client, ada, project, SystemGroup.CONTRIBUTORS)
    bo, bo_id = signed_in_invitee(client, ada, SECOND_CURATOR, "Bo Fictional", [group])
    curate_kind(client, ada, project, bo_id, "prompt")
    rules_path = f"/api/projects/{project}/settings"
    rules = client.get(rules_path, headers=ada).json()["rules"]
    found["rules_before"] = rules
    merge_rules = {
        **rules["merge_rules"],
        "process": {"contributor": "never", "project_administrator": "never"},
    }
    changed = client.put(
        rules_path,
        headers=ada,
        json={"rules": {**rules, "merge_rules": merge_rules}, "reason": "Fictional audit."},
    )
    found["rules_change"] = {"status": changed.status_code, "body": changed.json()}

    content = {**CORPUS_DESCRIPTION.content, "text": "An invented register of clerics, in Latin."}
    replace: JsonValue = [
        {"operation": "replace", "item_id": CORPUS_DESCRIPTION.item_id, "content": content}
    ]
    change_set, head = _propose(world, ada, "Say the language", replace)
    alone = client.post(
        f"/api/content/change-sets/{change_set}/merge",
        headers=ada,
        json={"reviewed_head": head, "reason": "Fictional."},
    )
    found["approval_refusal"] = {"status": alone.status_code, "body": alone.json()}
    approved = client.post(
        f"/api/content/change-sets/{change_set}/decisions",
        headers=bo,
        json={"kind": "approve", "reviewed_head": head, "comment": "Sharper."},
    )
    found["approval"] = {"status": approved.status_code, "body": approved.json()}
    merged = client.post(
        f"/api/content/change-sets/{change_set}/merge",
        headers=ada,
        json={"reviewed_head": head, "reason": "Fictional."},
    )
    found["merge"] = {"status": merged.status_code, "body": merged.json()}


def _propose(
    world: ApiWorld, headers: dict[str, str], title: str, edits: JsonValue
) -> tuple[str, str]:
    proposed = world.client.post(
        f"/api/projects/{world.project_id}/content/change-sets",
        headers=headers,
        json={"title": title, "edits": edits},
    )
    assert proposed.status_code == 201, proposed.text
    body = proposed.json()
    return str(body["change_set"]["change_set_id"]), str(body["head"])
