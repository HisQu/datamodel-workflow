"""Spec: Johannes, 6 Nov: RG statements are ExtractedContent, without view parts.

The targeted D-7 load changes only the checked profile, is idempotent, and refuses
another revision before writing. The old bytes are RG's item of 25 Nov, which the deployed
reader shows (seed/rg/view-profile/README.md), not an assertion about its current reference.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from dmw.content.public.process import AboxView
from dmw.content.public.project import RdfIri, RdfLiteral
from dmw.data import project_regest_turtle
from dmw.seeding import DmwApiClient, SeedingFailedError, read_process_seed, seed_processes
from dmw.seeding.process_seed import git_blob_id
from tests.data.knowledge.test_regest_view import ABOX, PREFIXES, TBOX
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

RG = Path(__file__).resolve().parents[2] / "seed" / "rg"
ITEM = "01a1a52c-5cd0-79f9-abe8-a30d5fd8a645"
BASELINE = "b2d6c877ea731593d17799e655dadd2e8510828c"
# The recorded old revision's own bytes: the seed item moves on (the document view's fields), the
# revision the targeted load replaces does not.
OLD_REVISION = Path(__file__).with_name("rg-abox-view-b2d6c87.json")


def test_rg_profile_gives_words_by_the_attestation_and_not_by_the_evidence_set() -> None:
    # Spec: #256 (orchestrator, 30 Nov 15:14): RG's item names fco:attestsEntity as the link
    # that says whose words a record carries; fco:evidencesEntity ties evidence to claims only.
    view = AboxView.model_validate(
        json.loads((RG / "items/artifacts/abox-view.json").read_bytes())["content"]
    )
    assert view.word_links == ("https://hisqu.de/fco#attestsEntity",)
    assert "https://hisqu.de/fco#evidencesEntity" in view.entity_links


def test_rg_profile_projects_statement_members_sources_and_anchors_without_parts() -> None:
    profile = json.loads((RG / "items/artifacts/abox-view.json").read_bytes())
    view = project_regest_turtle(
        (PREFIXES + ABOX.replace("e:Specific", "<https://hisqu.de/fco#ExtractedContent>")).encode(),
        (PREFIXES + TBOX).encode(),
        AboxView.model_validate(profile["content"]),
        "en",
        maximum_triples=1000,
    )
    assert [(node.key, node.roles) for node in view.nodes] == [
        ("https://example.invalid/s", frozenset({"statement"}))
    ]
    node = view.nodes[0]
    assert node.members[0].subject == RdfIri("https://example.invalid/person")
    value = node.members[0].object
    assert isinstance(value, RdfLiteral)
    assert value.lexical_form == "Ada"
    assert [(source.text, source.start, source.end) for source in view.sources] == [
        ("A\U0001f600 echo echo", 0, 12),
        ("echo echo", 3, 12),
    ]
    assert [(anchor.start, anchor.end, anchor.status) for anchor in node.anchors] == [
        (8, 12, "placed")
    ]


@pytest.mark.mongo_integration
@pytest.mark.parametrize("edited", [False, True], ids=["baseline-and-idempotent", "refuse-edit"])
def test_rg_targeted_profile_load_checks_the_old_revision_before_writes(
    client: TestClient, tmp_path: Path, *, edited: bool
) -> None:
    target = read_process_seed(RG / "view-profile")
    (item,) = target.items
    assert target.layers[0].replaces == {ITEM: BASELINE}
    # The exact pre-change artifact; its independently recorded blob prevents this
    # fixture silently becoming a different old revision.
    old = OLD_REVISION.read_bytes()
    assert git_blob_id(old) == BASELINE
    if edited:
        old = old.replace(b'"RG view profile"', b'"Fictional edited profile"')
    folder = tmp_path / "before"
    artifacts = folder / "items/artifacts"
    artifacts.mkdir(parents=True)
    (artifacts / "view.json").write_bytes(old)
    (folder / "seed.json").write_text('{"format":"dmw-seed/2","items":["items"]}', encoding="utf-8")
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    first = seed_processes(api, read_process_seed(folder), project_name="Fictional RG", user=user)
    before = api.item_reference(first.project_id, ITEM)
    if edited:
        with pytest.raises(SeedingFailedError, match="nothing was loaded"):
            seed_processes(
                api, target, project_name="Fictional RG", user=user, project_id=first.project_id
            )
        assert api.item_reference(first.project_id, ITEM) == before
        return
    changed = seed_processes(
        api, target, project_name="Fictional RG", user=user, project_id=first.project_id
    )
    assert api.item_reference(first.project_id, ITEM) == f"{ITEM}@{item.blob}"
    assert len(changed.merged_change_set_ids) == 1
    again = seed_processes(
        api, target, project_name="Fictional RG", user=user, project_id=first.project_id
    )
    assert not again.merged_change_set_ids
