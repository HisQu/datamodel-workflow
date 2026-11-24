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

from tests.api.threads_setup import SEGMENTATION
from tests.e2e.sandbox_seed import (
    ADA,
    CLARA,
    KONRAD,
    Membership,
    Seed,
    approved_member,
    first_administrator,
    signed_in,
    staged_over_api,
    text_at,
)

if TYPE_CHECKING:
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
    letter = {"key": "1/1", "text": "Ortwin Fabelmann, cleric, asks.", "metadata": {}}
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
    konrad = approved_member(administrator, KONRAD, Membership(project, "contributor"))
    clara = approved_member(administrator, CLARA, Membership(project, "reader"))
    pages = {"import": f"/p/{quote(project, safe='@')}/documents/import"}
    return Seed({"administrator": ada, "contributor": konrad, "reader": clara}, pages)


if __name__ == "__main__":
    sys.exit(staged_over_api(_stage))
