"""A reading round whose result was extracted by a guide that has changed since (issue #350 row 1),
staged for `just sandbox walk` (`walks/reading-round-guideline.json`).

    python -m tests.e2e.round_guideline_world --sandbox-stage

`reading_round_world`'s project before its round, with a skill that bundles a long Markdown guide
and a step that pins the skill. Ortwin's first regest has a result of that step; the guide was
rewritten afterwards, so its rule 41 reads otherwise today. Ada opens a round over the result,
which Rita, a Reader, reads. Fictional people and texts only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from dmw.api.resources import ApplicationResources
from dmw.data import AgentGeneration
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.refs import ResultKey
from tests.api.routes.data.instruction_files import ContentAuthor
from tests.api.threads_setup import _ok
from tests.e2e.reading_round_world import prepared
from tests.e2e.sandbox_seed import Seed, staged_in_process, text_at

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

RULE_THEN = "The petitioner is the person who asks, named in the head."
RULE_NOW = "The petitioner is whoever the grace is for."


def _guide(petitioner: str) -> str:
    """Sixty numbered rules in six chapters; rule 41 says who the petitioner is."""
    lines = ["# Extraction guide for the fictional register", ""]
    for number in range(1, 61):
        if number % 10 == 1:
            lines += [f"## Chapter {number // 10 + 1}", ""]
        rule = petitioner if number == 41 else f"Quote the words that say fact {number}, no more."
        lines += [f"**Rule {number}.** {rule} Write it as `ex:rule{number}`.", ""]
    return "\n".join(lines)


def stage(client: TestClient) -> Seed:
    ready = prepared(client)
    world, rita = ready.world, ready.readers["rita"]
    author = ContentAuthor(client, world.headers, world.project_id, ready.administrator.user_id)
    files = author.publish(_guide(RULE_THEN))
    resources = client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    assert client.portal is not None
    extractions = resources.knowledge.extractions
    facts = client.portal.call(extractions.view, ResultKey.parse(ready.first)).facts
    assert isinstance(facts.generation, AgentGeneration)
    given = {
        "step": files.step,
        "content_version": files.content_version,
        "references_read": (*facts.generation.references_read, files.conventions),
    }
    extracted = facts.model_copy(
        update={"output_entry": 21, "generation": facts.generation.model_copy(update=given)}
    )
    client.portal.call(extractions.record, extracted)
    author.rewrite_guide(files, _guide(RULE_NOW))
    opened = _ok(
        client.post(
            f"/api/projects/{world.project_id}/knowledge-data/reading-rounds",
            json={
                "title": "A round with its guide",
                "annotators": [rita.user_id],
                "documents": [{"sources": [str(extracted.key)]}],
                "error_types": ready.error_types,
                "slot_types": ready.slot_types,
            },
            headers=world.headers,
        ),
        201,
    )
    document = f"/documents/reading-rounds/{text_at(opened, 'round_id')}/1"
    pages = {"document": document, "guide": f"/items/{files.guide}"}
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names its pages
    return Seed({"administrator": ready.administrator, "rita": rita}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(stage))
