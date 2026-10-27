"""CP-5/K-9b/K-11: a save reviews the published result, including carried revisions.

Spec: the demo-correction owner decision (2026-10-25) requires delivery on the
published document/evidence, acceptance in the same lineage, and additive storage.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest

from dmw.data import (
    CarriedAnchor,
    CarriedForwardGeneration,
    CurationDecisionKind,
    ResultKey,
    evidence_spans,
)
from dmw.kernel.ids import ChangeSetId, UserId
from dmw.kernel.refs import SegmentRef
from tests.api.companion_captures_setup import (
    NAME,
    TARGET,
    CaptureWorld,
)
from tests.api.routes.data.test_instance_data_routes import _ok
from tests.api.threads_setup import ENTRY
from tests.data.knowledge.companion_admissions.support import replace_value
from tests.support import at, each

if TYPE_CHECKING:
    from dmw.data import ExtractionFacts

pytestmark = pytest.mark.mongo_integration
pytest_plugins = ("tests.api.routes.test_companion_captures",)


def _carry(world: CaptureWorld, source: ResultKey | None = None) -> ExtractionFacts:
    """Publish a revision whose unchanged head quote moved within document B."""
    api = world.api
    corpus = str(at(api.thread_body, "bindings", "corpus_version")).split("@")[0]
    prefix = "Fictional note. "
    imported = _ok(
        api.client.post(
            f"/api/corpora/{corpus}/imports",
            headers=api.headers,
            json={
                "mode": "upsert",
                "expected_version": None,
                "segmentation": None,
                "documents": [{"key": "1/1", "text": prefix + ENTRY, "metadata": {}}],
            },
        )
    )
    commit = str(imported["version"]).split("@")[1]
    listing = _ok(
        api.client.get(f"/api/corpora/{corpus}/versions/{commit}/documents", headers=api.headers)
    )
    document = str(at(listing, "documents", 0, "reference"))

    async def carry() -> ExtractionFacts:
        extractions = world.resources.knowledge.extractions
        original = (
            await extractions.view(source or ResultKey.parse(str(world.base["source"])))
        ).facts
        curator = UserId.parse(world.historians[0].user_id)
        carried = await extractions.carry_forward(
            str(original.key),
            {
                index: CarriedAnchor(
                    SegmentRef.parse(f"{document}#head"),
                    span.start + len(prefix),
                    span.end + len(prefix),
                )
                for index, span in enumerate(evidence_spans(original))
            },
            CarriedForwardGeneration(
                revises=str(original.key),
                change_set_id=str(ChangeSetId.generate()),
                impact="moved",
                curator=str(curator),
                at=datetime.now(UTC),
                note="Fictional quote moved within the head.",
            ),
        )
        await extractions.decide(
            carried.record.facts.key,
            kind=CurationDecisionKind.ACCEPT,
            comment="Fictional passage checked.",
            curator=curator,
        )
        return carried.record.facts

    assert api.client.portal is not None
    facts = api.client.portal.call(carry)
    versions = f"/api/datasets/{at(world.version, 'release', 'dataset_id')}/versions"
    _ok(
        api.client.post(
            f"/api/projects/{api.project_id}/releases",
            headers=api.headers,
            json={
                "metadata": {"title": "Fictional captures", "licence": "CC-BY-4.0"},
                "members": [str(facts.key)],
                "expected_latest_version": 1,
            },
        ),
        201,
    )
    world.version = _ok(api.client.get(f"{versions}/2", headers=api.headers))
    world.receipt = _ok(
        api.client.post(f"{versions}/2/exports", headers=api.headers, json={"target_id": TARGET}),
        201,
    )
    assert world.receipt["state"] == "succeeded"
    assert facts.document == document != at(world.base, "facts", "document")
    return facts


@pytest.mark.parametrize("carried", [False, True])
def test_save_reviews_the_published_base_and_accepts_in_its_lineage(
    world: CaptureWorld, *, carried: bool
) -> None:
    api = world.api
    assert api.client.portal is not None
    if carried:
        base = _carry(world)
    else:
        base = api.client.portal.call(
            world.resources.knowledge.extractions.view, ResultKey.parse(str(world.base["source"]))
        ).facts
    edit = world.edit("Adela Fictional")
    response = world.post(edit)
    assert response["state"] == "delivered", world.admission(edit)
    admission = world.admission(edit)
    assert admission.proposal.base_results[0].result_ref == str(base.key)
    assert admission.answer_ref is not None
    answer = ResultKey.parse(admission.answer_ref)
    entries = _ok(api.client.get(f"/api/threads/{answer.thread_id}/entries", headers=api.headers))
    requests = [
        entry
        for entry in each(entries, "entries")
        if at(entry, "payload", "kind") == "human_step_requested"
    ]
    reviewed = at(requests[-1], "payload", "inputs", 0, "value")
    assert at(reviewed, "document") == base.document
    assert at(reviewed, "statements", 1, "evidence") == [
        span.model_dump(mode="json") for span in evidence_spans(base)[1:]
    ]
    proposed = api.client.portal.call(world.resources.knowledge.extractions.view, answer)
    assert proposed.facts.document == base.document
    assert proposed.facts.generation.kind == "human_review"
    assert proposed.facts.generation.reviewed_output == str(base.key)
    assert proposed.facts.instance_data is not None
    assert proposed.facts.instance_data.entity_root == world.base["source"]
    assert evidence_spans(proposed.facts) == evidence_spans(base)
    assert '"Adela Fictional"' in proposed.facts.instance_data.statements[1].triples[0]
    accepted = _ok(
        api.client.post(
            f"/api/knowledge-data/extractions/{answer.thread_id}/{answer.entry_number}/decisions",
            headers=api.headers,
            json={"kind": "accept", "comment": "Fictional correction checked."},
        )
    )
    assert accepted["state"] == "accepted"
    head = api.client.portal.call(world.resources.knowledge.extractions.lineage_head, base.key)
    assert head is not None
    assert head.facts.key == answer
    assert world.post(edit) == response


def test_carried_human_review_keeps_the_earlier_threads_entity_root(world: CaptureWorld) -> None:
    """Spec: K-9/K-11 keep the lineage root through human and carried revisions."""
    api = world.api
    first = world.edit("Adela Fictional")
    assert world.post(first)["state"] == "delivered"
    reference = world.admission(first).answer_ref
    assert reference is not None
    source = ResultKey.parse(reference)
    _ok(
        api.client.post(
            f"/api/knowledge-data/extractions/{source.thread_id}/{source.entry_number}/decisions",
            headers=api.headers,
            json={"kind": "accept", "comment": "Fictional first correction checked."},
        )
    )
    carried = _carry(world, source)
    assert carried.instance_data is not None
    assert carried.instance_data.entity_root == world.base["source"] != str(carried.source)
    edit = world.edit("unused").model_copy(
        update={
            "updates": (
                replace_value(
                    world.marker,
                    world.entity,
                    NAME,
                    '"Adela Fictional"',
                    '"Beatrice Fictional"',
                ),
            )
        }
    )
    assert world.post(edit)["state"] == "delivered", world.admission(edit)
    reference = world.admission(edit).answer_ref
    assert reference is not None
    answer = ResultKey.parse(reference)
    assert api.client.portal is not None
    record = api.client.portal.call(world.resources.knowledge.extractions.view, answer)
    assert record.facts.instance_data is not None
    assert record.facts.instance_data.entity_root == world.base["source"]
    assert record.facts.document == carried.document
    assert record.facts.generation.kind == "human_review"
    assert record.facts.generation.reviewed_output == str(carried.key)
    _ok(
        api.client.post(
            f"/api/knowledge-data/extractions/{answer.thread_id}/{answer.entry_number}/decisions",
            headers=api.headers,
            json={"kind": "accept", "comment": "Fictional second correction checked."},
        )
    )
    head = api.client.portal.call(world.resources.knowledge.extractions.lineage_head, carried.key)
    assert head is not None
    assert head.facts.key == answer
