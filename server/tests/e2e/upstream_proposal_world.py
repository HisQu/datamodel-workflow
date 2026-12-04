"""A world for `just sandbox walk` of "Data modelling, proposed upstream" (M6; Johannes, 3 Dec:
"Draft PR now"; scripts/sandbox_runner/walks/upstream-proposal.json).

    python -m tests.e2e.upstream_proposal_world --sandbox-stage

The seeded library pinned by a project (`library_project.py`), and one Run of the Workflow with
the fake connector and no LLM, as its end-to-end test runs it: Modelling mode as the part
`model`, merged in its review, then `propose_upstream`, which acts on the review its part
exports. The project pins no upstream module, so the Run ends with nothing proposed. Ada
Fictional administers the project and hosts the Run. Fictional people and texts only.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

from dmw.kernel.json_forms import compact_json_text
from tests.api.library_extraction import seed_library
from tests.api.routes.data.test_instance_data_routes import MODEL
from tests.api.threads_setup import build_api_world
from tests.e2e.acceptance_demo import completed
from tests.e2e.library_modelling_steps import model_through_the_review
from tests.e2e.library_project import current_connector, pinned_project
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.e2e.test_library_upstream_proposal_runs import UPSTREAM_PROPOSAL

if TYPE_CHECKING:
    from fastapi.testclient import TestClient


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client, model=MODEL)
    ada = administrator(world)
    project = pinned_project(world, seed_library(world))
    demo = project.demo
    with (
        tempfile.TemporaryDirectory(prefix="dmw-walk-upstream-proposal-") as folder,
        current_connector(world) as connector,
    ):
        thread = project.start(UPSTREAM_PROPOSAL, "Model Ortwin's entry for upstream")
        model_through_the_review(demo, connector, thread, Path(folder), prefix="model.")
        completed(demo, thread)
    pages = {"run": f"/threads/{thread}"}
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the Run
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
