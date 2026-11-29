"""The annual-report starter's known figure in four data model versions, for the sandbox's walk
of its readiness (I-216; IM-DATA-MODEL).

    python -m tests.e2e.known_figure_world --sandbox-stage

Stages, through every real module, with no LLM: Ada Fictional's project "Fictional annual
reports", seeded as `dmw-seed-processes --with-prepared` with Fabelwerk's research chapter in
its corpus; then the known figure, 640 million EUR for 2025, quoted from that chapter in the
four versions of `tests.seed.known_figure_versions`. Pages: each version's Data model page,
by the version's name. Fictional company, people and figures only.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import quote

from dmw.api.resources import ApplicationResources
from dmw.kernel.ids import ProjectId, UserId
from tests.api.threads_setup import build_api_world
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.e2e.test_annual_reports_extraction import _seed_reports
from tests.seed.known_figure_versions import PASSAGE, merge_known_figure_versions

if TYPE_CHECKING:
    from fastapi.testclient import TestClient


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    ada = administrator(world)
    with tempfile.TemporaryDirectory(prefix="dmw-stage-") as folder:
        demo = _seed_reports(world, Path(folder))
    resources = client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    assert client.portal is not None
    versions = client.portal.call(
        merge_known_figure_versions,
        resources.content,
        ProjectId.parse(demo.project_id),
        f"{demo.entry}#{PASSAGE}",
        UserId.parse(ada.user_id),
    )
    project = quote(demo.project_id, safe="@")
    pages = {
        version.value: f"/p/{project}/data-model/{at.commit}" for version, at in versions.items()
    }
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
