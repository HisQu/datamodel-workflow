"""Staging world for the DMW process ontology real-LLM rehearsal walk.

    python -m tests.e2e.dmw_process_ontology_rehearsal_world --sandbox-stage

Seeds a fresh disposable sandbox stack with:
1. Ada Lovelace (fictional administrator/curator);
2. The project "DMW process ontology", seeded directly from `seed/dmw-process-ontology`
   (including its seeded Workflow "Improve the ontology", with no API staging).

Writes `accounts.json` and `pages.json` into `SANDBOX_SEED_OUT`. Fictional people only.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final
from urllib.parse import quote

from dmw.kernel.json_forms import compact_json_text
from dmw.seeding import read_process_seed, seed_processes
from tests.e2e.sandbox_cast import ADA
from tests.e2e.sandbox_seed import Seed, first_administrator, signed_in, staged_over_api

if TYPE_CHECKING:
    from dmw.seeding import DmwApiClient

PROJECT_NAME: Final = "DMW process ontology"
DEVELOPMENT_SEED: Final = Path(__file__).resolve().parents[2] / "seed" / "dmw-process-ontology"
IMPROVE_ONTOLOGY_WORKFLOW_ID: Final = "01a26ba6-3f90-71fc-8d80-150b20b4ed7a"


def _stage(api: DmwApiClient, setup_token: str) -> Seed:
    ada = first_administrator(api, ADA, setup_token)
    administrator = signed_in(api, ada)
    administrator.wait_for_dmw_library()
    user = administrator.log_in(ada.person.email, ada.password)
    project_id = seed_processes(
        administrator,
        read_process_seed(DEVELOPMENT_SEED),
        project_name=PROJECT_NAME,
        user=user,
    ).project_id
    workflow_ref = administrator.item_reference(project_id, IMPROVE_ONTOLOGY_WORKFLOW_ID)
    if workflow_ref is None:
        message = f"Seeded workflow {IMPROVE_ONTOLOGY_WORKFLOW_ID} not found in {project_id}"
        raise AssertionError(message)
    address = f"/p/{quote(project_id, safe='@')}"
    pages = {
        "project-workflows": f"{address}/workflows",
        "improve-ontology": f"{address}/workflows/{quote(workflow_ref, safe='@')}",
        "project-data-model": f"{address}/data-model",
    }
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the pages
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_over_api(_stage))
