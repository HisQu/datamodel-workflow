"""A project whose contributor imports documents without asking, for `just sandbox walk`
(permission usability audit E4; IM-PROJECTS, IM-DOCUMENTS).

    python -m tests.e2e.import_self_service_world --sandbox-stage

Stages, against the started app: Ada Curator as the first administrator, once the DMW library
is installed; her project "Letters of Sonstwo", which runs the library's "Ingest text documents",
with one corpus that holds one document she imported and that has no upload source yet; Konrad
Quellenfeld as its contributor and Clara Muster as its reader. The page `import` is the project's
Documents → Import. Fictional people and texts only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING
from urllib.parse import quote

from dmw.accounts import ProjectRole
from tests.api.threads_setup import SEGMENTATION
from tests.e2e.sandbox_cast import ADA, CLARA, KONRAD
from tests.e2e.sandbox_seed import (
    Membership,
    Seed,
    approved_member,
    first_administrator,
    signed_in,
    staged_over_api,
    text_at,
)

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.seeding import DmwApiClient


def _stage(api: DmwApiClient, setup_token: str) -> Seed:
    ada = first_administrator(api, ADA, setup_token)
    administrator = signed_in(api, ada)
    administrator.wait_for_dmw_library()
    project = text_at(
        administrator.json("POST", "/projects", json_body={"name": "Letters of Sonstwo"}), "id"
    )
    corpus = text_at(
        administrator.json(
            "POST",
            f"/projects/{project}/corpora",
            json_body={"name": "Letters", "segmentation": SEGMENTATION},
        ),
        "corpus_id",
    )
    letter: JsonValue = {"key": "1/1", "text": "Ortwin Fabelmann, cleric, asks.", "metadata": {}}
    administrator.json(
        "POST",
        f"/corpora/{corpus}/imports",
        json_body={
            "mode": "upsert",
            "expected_version": None,
            "segmentation": None,
            "documents": [letter],
        },
    )
    konrad = approved_member(administrator, KONRAD, Membership(project, ProjectRole.CONTRIBUTOR))
    clara = approved_member(administrator, CLARA, Membership(project, ProjectRole.READER))
    pages = {
        "import": f"/p/{quote(project, safe='@')}/documents/import",
        "documents": f"/p/{quote(project, safe='@')}/documents",
        # A page that loads part of itself on demand (the Workflow editor's graph), for the error walk.
        "new-workflow": f"/p/{quote(project, safe='@')}/workflows/new/workflow",
        # What the form reads to tell DMW's import Workflow: its `from_basis` and `runs_in_project`.
        "workflows-api": f"/api/projects/{quote(project, safe='@')}/content/workflows?query=Ingest",
    }
    return Seed({"administrator": ada, "contributor": konrad, "reader": clara}, pages)


if __name__ == "__main__":
    sys.exit(staged_over_api(_stage))
