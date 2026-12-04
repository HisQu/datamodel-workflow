"""CP-12's exclusive opening claim, terminal failures and single-module limit."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest

from dmw.data import Admission, AdmissionState, DatasetId
from dmw.data.knowledge.companion_admissions.translation import map_edit
from dmw.data.knowledge.store.ports import ScratchUpdateResult
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.rdf import Iri, Literal, Quad
from dmw.kernel.rdf_vocabularies import OWL, RDF_TYPE, RDFS
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.companion_admissions.support import (
    EDITOR,
    EX,
    TARGET,
    capture,
    instance_facts,
    published,
    replace_value,
)

if TYPE_CHECKING:
    from dmw.data import KnowledgeData


@pytest.mark.mongo_integration
@pytest.mark.asyncio
@pytest.mark.parametrize("opening", [False, True])
async def test_modelling_failures_are_durable_and_never_pending(
    knowledge: KnowledgeData, *, opening: bool
) -> None:
    version = await published(knowledge)
    marker = knowledge.iris.dataset_version(DatasetId.parse(version.release.dataset_id), 1).value
    edit = capture(
        marker,
        replace_value(marker, f"{EX}Person", RDFS["label"].value, '"Person"@en', '"Human"@en'),
    )
    admitted = await knowledge.connected_apps.admit(
        edit, app_id="fictional-rs", target_id=TARGET, actor_user_id=EDITOR, now=fictional.AT
    )
    entry = instance_facts().source
    if opening:
        claims = await asyncio.gather(
            knowledge.connected_apps.mark_modelling_opening("fictional-rs", edit.capture_id, entry),
            knowledge.connected_apps.mark_modelling_opening("fictional-rs", edit.capture_id, entry),
            return_exceptions=True,
        )
        assert sum(isinstance(claim, Admission) for claim in claims) == 1
        assert sum(isinstance(claim, DmwError) for claim in claims) == 1
    failed = await knowledge.connected_apps.mark_delivery_failed(
        "fictional-rs", edit.capture_id, "possible_duplicate" if opening else "permission_denied"
    )
    assert failed.state is AdmissionState.DELIVERY_FAILED
    assert failed.proposal == admitted.proposal
    assert failed.modelling_entry_ref == (str(entry) if opening else None)
    assert failed.change_set_id is None
    await knowledge.connected_apps.recover()
    assert await knowledge.connected_apps.admission("fictional-rs", edit.capture_id) == failed
    assert await knowledge.connected_apps.pending_deliveries() == ()


def test_model_edit_cannot_span_two_published_modules() -> None:
    marker = Iri("urn:fictional:publication")
    models = tuple(
        quad
        for name in ("First", "Second")
        for quad in (
            Quad(Iri(f"{EX}{name}"), RDF_TYPE, OWL["Class"], Iri(f"urn:fictional:{name}")),
            Quad(Iri(f"{EX}{name}"), RDFS["label"], Literal(name), Iri(f"urn:fictional:{name}")),
        )
    )
    diff = ScratchUpdateResult(
        additions=tuple(
            Quad(Iri(f"{EX}{name}"), RDFS["label"], Literal(f"New {name}"), marker)
            for name in ("First", "Second")
        ),
        deletions=(),
        another_graph_changed=False,
        blank_node_appeared=False,
    )
    with pytest.raises(DmwError) as refused:
        map_edit(diff, "modelling", (), models, {})
    assert refused.value.code is ErrorCode.COMPANION_EDIT_UNSUPPORTED
    assert refused.value.details["reason"] == "mixed_edit"
