"""A fictional vita whose head leads 24 regests, for the walk of finding one regest (#218, #167,
the orchestrator's brief of 28 Nov), staged for `just sandbox walk`.

    python -m tests.e2e.regest_search_world --sandbox-stage

Stages, through every real module and a fake connector, with no LLM, the vita and the one-step
Workflow a Run started on one regest offers. A word of the head finds every regest, more than a
page; only the second regest pays florins and holds a literal `[sic]`, so a Boolean query, a
phrase and a query with a bracket each find it alone. Pages:
- `documents`: the Documents page, whose sidebar searches;
- `regest`: the second regest's own address, as its hit links it.
The stage's administrator, Ada Fictional, hosts it. Fictional people and texts only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Final
from urllib.parse import quote

from dmw.kernel.json_forms import compact_json_text
from tests.api.threads_setup import build_api_world
from tests.e2e.run_inputs_world import _publish_choosing
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.support import facts_of

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

REGESTS: Final = 24
VITA: Final = "\n".join(
    [
        "Hugo Klammer, notary of Irgendwo.",
        "1. Asks for a seal for his letters; granted.",
        "2. Pays [sic] 30 fictional florins for the annates of Nirgendwo.",
        *(f"{number}. Asks for a seal for letter {number}." for number in range(3, REGESTS + 1)),
    ]
)


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client, entry=VITA)
    bindings = facts_of(world.thread_body)["bindings"]
    assert isinstance(bindings, dict)
    document = str(bindings["subject"])
    _publish_choosing(client, world, scope="selection", merged=True)
    pages = {
        "documents": "/documents",
        "regest": f"/documents/{quote(document, safe='@')}#subentry.2",
    }
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the pages
    return Seed({"administrator": administrator(world)}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
