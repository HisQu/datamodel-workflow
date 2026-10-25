"""CP-1 to CP-5/CP-10: witnessed saves through HTTP, real Threads and knowledge handoff.

Submission permission is built provisionally, awaiting acceptance. All data is fictional.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from dmw.content.public.project import ListedTripleDiff, PatchRdfItem, ProjectItemKind
from dmw.content.public.services import ProjectChangeSetService
from dmw.content.public.versioning import ChangeSetOrigin
from dmw.data import AdmissionState
from dmw.data.knowledge.companion_admissions.repository import ADMISSIONS_COLLECTION
from dmw.data.knowledge.companion_admissions.service import ConnectedApps
from dmw.kernel.checks import CheckStatus
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.rdf import Iri, Literal, Quad, canonical_n_triples
from dmw.kernel.rdf_vocabularies import RDFS
from dmw.kernel.refs import ThreadEntryRef
from tests.accounts.support import FAST_HASHING_CONFIGURATION
from tests.accounts.test_companion_identity import FakeEngine
from tests.api.companion_captures_setup import (
    ISSUER,
    NAME,
    TARGET,
    TOKEN,
    TOKEN_DIGEST,
    CaptureWorld,
    build_capture_world,
    propose_unaligned_term,
)
from tests.api.routes.data.test_instance_data_routes import IRI_BASE, MODEL, _ok
from tests.api.test_extraction_workflow import _extractions
from tests.api.threads_setup import SERVER_ORIGIN, build_api_world
from tests.content.mongo_support import (
    KNOWLEDGE_TEST_DATABASE_PREFIX,
    drop_test_database,
    mongo_test_settings,
)
from tests.data.knowledge.graph_store_stand_in import GraphStoreStandIn
from tests.fictional_ontologies import FICTIONAL_NAMESPACE
from tests.support import at, each, unused_local_port

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from pydantic import JsonValue

    from dmw.data import CompanionCapture

pytestmark = pytest.mark.mongo_integration
PATH = "/api/companion-apps/researchspace/captures"


@pytest.fixture
def world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[CaptureWorld]:
    engine = FakeEngine()
    monkeypatch.setattr("dmw.accounts.services.module.HydraEngine", lambda _url: engine)
    with GraphStoreStandIn(unused_local_port(), token=None) as stand_in:
        settings = mongo_test_settings(
            tmp_path,
            database_prefix=KNOWLEDGE_TEST_DATABASE_PREFIX,
            extra_configuration=f'''
            [threads.connector_hub]
            public_origin = "{SERVER_ORIGIN}"
            [data.identifiers]
            iri_base = "{IRI_BASE}"
            [[data.exports.targets]]
            id = "{TARGET}"
            title = "Fictional Graph Store"
            kind = "graph_store"
            endpoint = "{stand_in.endpoint}"
            bearer_token = ""
            [[data.companion_apps]]
            app_id = "researchspace"
            export_target = "{TARGET}"
            correction_workflow = ""
            correction_step = "correct"
            [accounts.companion_identity]
            engine_admin_url = "http://engine.invalid"
            issuer = "{ISSUER}"
            [[accounts.companion_identity.apps]]
            app_id = "researchspace"
            client_id = "fictional-researchspace"
            scopes = ["openid", "profile"]
            roles = ["dmw-editor"]
            service_token_sha256 = "{TOKEN_DIGEST}"
            {FAST_HASHING_CONFIGURATION}
            ''',
        )
        try:
            with TestClient(create_app(settings)) as client:
                yield build_capture_world(build_api_world(client, model=MODEL))
        finally:
            drop_test_database(settings)


def _answer(world: CaptureWorld, edit: CompanionCapture) -> dict[str, JsonValue]:
    admission = world.admission(edit)
    assert admission.state is AdmissionState.DELIVERED
    assert admission.answer_ref is not None
    thread, number = admission.answer_ref.split("#")
    view = _ok(world.api.client.get(f"/api/threads/{thread}", headers=world.api.headers))
    # Agent outputs are inside a turn; its completed boundary exposes that same output.
    base_thread, _ = str(world.base["source"]).split("#")
    boundary = at(world.base, "facts", "generation", "result_entry")
    assert view["parent"] == f"{base_thread}#{boundary}"
    entries = _ok(world.api.client.get(f"/api/threads/{thread}/entries", headers=world.api.headers))
    answers = [
        entry for entry in each(entries, "entries") if at(entry, "payload", "kind") == "human_input"
    ]
    assert len(answers) == 1
    assert str(at(answers[0], "number")) == number
    assert at(answers[0], "author", "user_id") == admission.proposal.human_binding.user_id
    assert at(answers[0], "payload", "result", "output_kind") == "instance_data"
    return next(
        result for result in _extractions(world.api) if result["source"] == admission.answer_ref
    )


def _entities(result: dict[str, JsonValue]) -> set[str]:
    return {
        iri
        for statement in each(result, "instance_statements")
        for triple in each(statement, "triples")
        for iri in re.findall(r"<([^>]+/entities/[^>]+)>", str(triple))
    }


def _modelling_origin(world: CaptureWorld, edit: CompanionCapture) -> ThreadEntryRef:
    admission = world.admission(edit)
    envelope = admission.proposal
    assert admission.modelling_entry_ref is not None
    origin = ThreadEntryRef.parse(admission.modelling_entry_ref)
    assert world.api.client.portal is not None
    loaded = world.api.client.portal.call(
        world.resources.threads.reads.overview, origin.thread_id
    ).loaded
    assert loaded.view.host == world.historians[0].user_id
    assert loaded.view.workflow is None
    assert loaded.view.title == "Model change from ResearchSpace: Human"
    messages = [entry for entry in loaded.path if entry.payload.kind == "message"]
    assert len(messages) == 1
    assert messages[0].number == origin.entry_number
    text = messages[0].payload.model_dump()["text"]
    assert envelope.view is not None
    assert envelope.view in text
    assert envelope.dataset_id in text
    assert f"version {envelope.publication_version}" in text
    assert canonical_n_triples(envelope.additions).decode() in text
    assert canonical_n_triples(envelope.deletions).decode() in text
    return origin


def test_literal_correction_is_the_historians_human_review_with_explicit_quads(
    world: CaptureWorld,
) -> None:
    edit = world.edit("Adela Fictional")
    response = world.post(edit)
    assert response["state"] == "delivered", world.admission(edit)
    assert response["delivered"] is True
    assert response["route"] == "instance_correction"
    proposed = _answer(world, edit)
    person = world.historians[0]
    assert proposed["state"] == "proposed"
    assert at(proposed, "facts", "generation", "kind") == "human_review"
    assert at(proposed, "facts", "generation", "reviewer") == person.user_id
    assert at(proposed, "facts", "generation", "reviewed_output") == world.base["source"]
    assert at(proposed, "facts", "instance_data", "entity_root") == world.base["source"]
    assert _entities(proposed) == _entities(world.base) == {world.entity}
    envelope = world.admission(edit).proposal
    assert envelope.proposal_id == response["proposal_id"]
    assert envelope.human_binding.user_id == person.user_id
    assert envelope.human_binding.subject == person.link.app_subject
    assert envelope.human_binding.issuer == ISSUER
    assert envelope.dataset_id == at(world.version, "release", "dataset_id")
    assert envelope.publication_version == 1
    assert envelope.publication_digest == world.version["package_digest"]
    assert envelope.export_record_id == world.receipt["export_id"]
    assert envelope.target_id == TARGET
    assert envelope.form.marker_graph == world.marker
    assert envelope.base_results[0].result_ref == world.base["source"]
    graph = Iri(envelope.base_results[0].assertion_graph)
    assert envelope.deletions == (
        Quad(Iri(world.entity), Iri(NAME), Literal("Ortwin Fabelmann"), graph),
    )
    assert envelope.additions == (
        Quad(Iri(world.entity), Iri(NAME), Literal("Adela Fictional"), graph),
    )
    assert at(proposed, "facts", "instance_data", "statements", 1, "evidence") == at(
        world.base, "facts", "instance_data", "statements", 1, "evidence"
    )


def test_second_historians_deletion_is_a_separate_attributed_proposal(world: CaptureWorld) -> None:
    first = world.edit("Adela Fictional")
    world.post(first)
    deletion = world.edit("unused", person=world.historians[1]).model_copy(
        update={
            "updates": (
                f"DELETE DATA {{ GRAPH <{world.marker}> {{ "
                f'<{world.entity}> <{NAME}> "Ortwin Fabelmann" . }} }}',
            )
        }
    )
    response = world.post(deletion)
    assert response["proposal_id"] != world.admission(first).proposal.proposal_id
    proposed = _answer(world, deletion)
    assert at(proposed, "facts", "generation", "reviewer") == world.historians[1].user_id
    assert at(proposed, "facts", "generation", "reviewed_output") == world.base["source"]
    assert len(each(proposed, "instance_statements")) == 1
    envelope = world.admission(deletion).proposal
    assert envelope.human_binding.user_id == world.historians[1].user_id
    assert not envelope.additions
    assert len(envelope.deletions) == 1
    assert len(_extractions(world.api)) == 3


def test_a_b_a_are_three_ordered_proposals_by_the_same_historian(world: CaptureWorld) -> None:
    edits = [world.edit(name) for name in ("A", "B", "A")]
    responses = [world.post(edit) for edit in edits]
    assert len({response["proposal_id"] for response in responses}) == 3
    admissions = [world.admission(edit) for edit in edits]
    assert [admission.proposal.received_at for admission in admissions] == sorted(
        admission.proposal.received_at for admission in admissions
    )
    for edit, name in zip(edits, ("A", "B", "A"), strict=True):
        proposed = _answer(world, edit)
        assert at(proposed, "facts", "generation", "reviewer") == world.historians[0].user_id
        assert f'"{name}"' in str(at(proposed, "instance_statements", 1, "triples"))
    assert admissions[0].proposal.additions == admissions[2].proposal.additions
    assert admissions[1].proposal.parent_proposal_id == responses[0]["proposal_id"]
    assert admissions[2].proposal.parent_proposal_id == responses[1]["proposal_id"]
    assert len(_extractions(world.api)) == 4


def test_retry_is_one_admission_and_answer_and_changed_bytes_conflict(world: CaptureWorld) -> None:
    edit = world.edit("A")
    first = world.post(edit)
    assert world.post(edit) == first

    async def admissions() -> int:
        records = world.resources.database_connection.document_collection(ADMISSIONS_COLLECTION)
        return len(await records.find_many({"app_id": "researchspace"}, sort=(), limit=None))

    assert world.api.client.portal is not None
    assert world.api.client.portal.call(admissions) == 1
    _answer(world, edit)
    assert len(_extractions(world.api)) == 2
    changed = edit.model_copy(update={"page": "https://fictional.invalid/other"})
    response = world.api.client.post(
        PATH, headers={"Authorization": f"Bearer {TOKEN}"}, json=changed.model_dump(mode="json")
    )
    assert response.status_code == 409, response.text
    assert response.json()["code"] == "capture_conflict"
    assert world.admission(edit).proposal.proposal_id == first["proposal_id"]
    assert len(_extractions(world.api)) == 2


def test_authentication_validation_membership_and_publication_refusals(world: CaptureWorld) -> None:
    client = world.api.client
    body = world.edit("A").model_dump(mode="json")
    for headers in ({}, {"Authorization": "Bearer wrong-fictional-token"}):
        response = client.post(PATH, headers=headers, json=body)
        assert response.status_code == 401, response.text
    headers = {"Authorization": f"Bearer {TOKEN}"}
    forged = {**body, "user_id": world.historians[1].user_id}
    response = client.post(PATH, headers=headers, json=forged)
    assert response.status_code == 422, response.text
    assert "user_id" in response.text
    assert response.json()["details"]["problems"][0]["type"] == "extra_forbidden"
    for edit in (
        world.edit("A", person=world.outsider),
        world.edit("A").model_copy(
            update={
                "actor": world.edit("A").actor.model_copy(
                    update={"subject": "unknown-fictional-subject"}
                )
            }
        ),
    ):
        response = client.post(PATH, headers=headers, json=edit.model_dump(mode="json"))
        assert response.status_code == 403, response.text
    unknown = {**body, "marker_graph": f"{IRI_BASE}/datasets/unknown/versions/1"}
    response = client.post(PATH, headers=headers, json=unknown)
    assert response.status_code == 422, response.text
    assert response.json()["code"] == "companion_publication_unknown"
    _ok(
        client.post(
            f"/api/accounts/users/{world.historians[0].user_id}/disable", headers=world.api.headers
        )
    )
    response = client.post(PATH, headers=headers, json=body)
    assert response.status_code == 403, response.text
    assert response.json()["details"]["reason"] == "companion_actor_not_linked"
    assert len(_extractions(world.api)) == 1


def test_pending_delivery_recovers_exactly_once_when_workflow_becomes_available(
    world: CaptureWorld,
) -> None:
    world.configure(available=False)
    edit = world.edit("Recovered Fictional")
    response = world.post(edit)
    assert response["state"] == "recorded"
    assert response["delivered"] is False
    before = world.admission(edit)
    assert before.answer_ref is None
    assert len(_extractions(world.api)) == 1
    proposals = world.configure(available=True)
    assert world.api.client.portal is not None
    assert world.api.client.portal.call(proposals.deliver_pending) == 1
    _answer(world, edit)
    after = world.admission(edit)
    assert after.proposal == before.proposal
    assert world.api.client.portal.call(proposals.deliver_pending) == 0
    assert world.admission(edit) == after
    assert len(_extractions(world.api)) == 2


def test_model_label_is_routed_to_modelling_without_a_data_result(world: CaptureWorld) -> None:
    edit = world.model_edit()
    counts = world.delivery_counts()
    before = _extractions(world.api)
    response = world.post(edit)
    assert response["route"] == "modelling"
    assert response["state"] == "routed_to_modelling", world.admission(edit)
    assert response["delivered"] is True
    admission = world.admission(edit)
    envelope = admission.proposal
    assert envelope.route == "modelling"
    assert envelope.human_binding.user_id == world.historians[0].user_id
    assert envelope.corrected_statements is None
    assert envelope.base_results == ()
    origin = _modelling_origin(world, edit)
    assert world.api.client.portal is not None
    change = world.model_change(edit)
    assert str(change.record.opened_by) == world.historians[0].user_id
    assert change.record.origin == ChangeSetOrigin((origin,))
    assert change.check_run is not None
    assert change.check_run.version.commit == change.diff.head
    alignment = next(
        result
        for result in change.check_run.results
        if result.check_id.startswith("01a15a5d-dedb-72da-86b8-d01cdeab41f2@")
    )
    assert alignment.status is CheckStatus.PASSED, alignment
    (item,) = change.diff.items
    patch = world.model_patch(edit)
    assert item.item_id == patch.item_id
    assert item.old is not None
    assert item.kind == patch.kind
    assert item.old.version == patch.based_on
    assert isinstance(item.content, ListedTripleDiff)
    assert item.content.added_triples == tuple(patch.add_turtle.splitlines())
    assert item.content.removed_triples == tuple(patch.remove_turtle.splitlines())
    assert not any(
        "AL-" in finding.message
        for result in change.check_run.results
        for finding in result.findings
    )
    assert world.delivery_counts() == (counts[0] + 1, counts[1] + 1)
    assert world.post(edit) == response
    assert world.api.client.portal.call(world.configure(available=True).deliver_pending) == 0
    assert world.delivery_counts() == (counts[0] + 1, counts[1] + 1)
    assert _extractions(world.api) == before


@pytest.mark.parametrize("after_b", [False, True])
def test_keyed_modelling_opening_crash_recovers_exactly_once(
    world: CaptureWorld, monkeypatch: pytest.MonkeyPatch, *, after_b: bool
) -> None:
    edit = world.model_edit()
    counts = world.delivery_counts()

    async def crash(*_args: object, **_kwargs: object) -> None:
        message = "Fictional crash in the opening window"
        raise RuntimeError(message)

    with monkeypatch.context() as patch:
        patch.setattr(
            ConnectedApps if after_b else ProjectChangeSetService,
            "mark_routed_to_modelling" if after_b else "propose_change_set",
            crash,
        )
        response = world.api.client.post(
            PATH, headers={"Authorization": f"Bearer {TOKEN}"}, json=edit.model_dump(mode="json")
        )
        assert response.status_code == 500, response.text
    opening = world.admission(edit)
    assert opening.state is AdmissionState.MODELLING_OPENING
    assert opening.modelling_entry_ref is not None
    assert opening.change_set_id is None
    assert world.delivery_counts() == (counts[0] + 1, counts[1] + int(after_b))
    proposals = world.configure(available=True)
    assert world.api.client.portal is not None
    assert opening.modelling_client_key == f"companion:researchspace:{edit.capture_id}"
    assert world.api.client.portal.call(proposals.deliver_pending) == 1
    routed = world.admission(edit)
    assert routed.state is AdmissionState.ROUTED_TO_MODELLING
    assert routed.delivery_failure is None
    assert routed.change_set_id == str(world.model_change(edit).record.change_set_id)
    assert routed.modelling_entry_ref == opening.modelling_entry_ref
    assert routed.proposal == opening.proposal
    assert world.post(edit)["state"] == "routed_to_modelling"
    assert world.api.client.portal.call(proposals.deliver_pending) == 0
    assert world.admission(edit) == routed
    assert world.delivery_counts() == (counts[0] + 1, counts[1] + 1)
    assert len(_extractions(world.api)) == 1


def test_legacy_modelling_opening_without_key_requires_manual_duplicate_check(
    world: CaptureWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    edit = world.model_edit()
    counts = world.delivery_counts()

    async def crash(*_args: object, **_kwargs: object) -> None:
        message = "Fictional crash before B"
        raise RuntimeError(message)

    with monkeypatch.context() as patch:
        patch.setattr(ProjectChangeSetService, "propose_change_set", crash)
        response = world.api.client.post(
            PATH, headers={"Authorization": f"Bearer {TOKEN}"}, json=edit.model_dump(mode="json")
        )
        assert response.status_code == 500, response.text
    opening = world.admission(edit)
    assert opening.state is AdmissionState.MODELLING_OPENING

    async def remove_legacy_key() -> None:
        records = world.resources.database_connection.document_collection(ADMISSIONS_COLLECTION)
        await records.find_one_and_update(
            {"app_id": "researchspace", "capture_id": edit.capture_id},
            {"$unset": {"admission.modelling_client_key": ""}},
        )

    assert world.api.client.portal is not None
    world.api.client.portal.call(remove_legacy_key)
    assert world.admission(edit).modelling_client_key is None
    monkeypatch.setattr(ProjectChangeSetService, "propose_change_set", crash)
    proposals = world.configure(available=True)
    assert world.api.client.portal.call(proposals.deliver_pending) == 0
    failed = world.admission(edit)
    assert failed.state is AdmissionState.DELIVERY_FAILED
    assert failed.delivery_failure == "possible_duplicate"
    assert failed.modelling_entry_ref == opening.modelling_entry_ref
    assert failed.change_set_id is None
    assert world.post(edit)["state"] == "delivery_failed"
    assert world.api.client.portal.call(proposals.deliver_pending) == 0
    assert world.delivery_counts() == (counts[0] + 1, counts[1])


def test_model_term_changed_since_publication_records_bs_refusal(world: CaptureWorld) -> None:
    edit = world.model_edit()

    async def change_main() -> None:
        content = world.resources.content
        reference = await world.module_reference()
        subject = f"<{FICTIONAL_NAMESPACE}Person> <{RDFS['label'].value}>"
        change = await content.project_change_sets.propose_change_set(
            project_id=ProjectId.parse(world.api.project_id),
            title="Changed on main",
            edits=(
                PatchRdfItem(
                    ProjectItemKind.ONTOLOGY_MODULE,
                    reference.item_id,
                    reference.version,
                    f'{subject} "Changed on main"@en .',
                    f'{subject} "Person"@en .',
                ),
            ),
            actor=UserId.parse(world.historians[1].user_id),
        )
        await content.change_sets.merge_change_set(
            change.record.change_set_id,
            reviewed_head=change.diff.head,
            actor=UserId.parse(world.historians[1].user_id),
            reason="Fictional main edit.",
        )

    assert world.api.client.portal is not None
    world.api.client.portal.call(change_main)
    counts = world.delivery_counts()
    response = world.post(edit)
    assert response["state"] == "delivery_failed"
    assert world.admission(edit).delivery_failure == "content_version_conflict"
    assert world.admission(edit).change_set_id is None
    assert world.delivery_counts() == (counts[0] + 1, counts[1])
    assert world.api.client.portal.call(world.configure(available=True).deliver_pending) == 0


def test_nonmember_historian_cannot_capture_a_model_edit(world: CaptureWorld) -> None:
    edit = world.model_edit().model_copy(
        update={"actor": world.edit("unused", person=world.outsider).actor}
    )
    response = world.api.client.post(
        PATH, headers={"Authorization": f"Bearer {TOKEN}"}, json=edit.model_dump(mode="json")
    )
    assert response.status_code == 403, response.text


def test_new_unaligned_term_is_refused_by_capture_and_fails_real_al_checks(
    world: CaptureWorld,
) -> None:
    term = f"{FICTIONAL_NAMESPACE}NewPerson"
    turtle = (
        f"<{term}> a <http://www.w3.org/2002/07/owl#Class> ; "
        f'<{RDFS["label"].value}> "New person"@en .'
    )
    edit = world.model_edit().model_copy(
        update={"updates": (f"INSERT DATA {{ GRAPH <{world.marker}> {{ {turtle} }} }}",)}
    )
    response = world.api.client.post(
        PATH, headers={"Authorization": f"Bearer {TOKEN}"}, json=edit.model_dump(mode="json")
    )
    assert response.status_code == 422, response.text
    assert response.json()["details"]["reason"] == "mixed_edit"

    assert world.api.client.portal is not None
    change = world.api.client.portal.call(propose_unaligned_term, world, turtle)
    assert change.check_run is not None
    failures = [
        finding
        for result in change.check_run.results
        if result.status is CheckStatus.FAILED
        for finding in result.findings
    ]
    assert any(
        "AL-2:" in finding.message and finding.focus == f"<{term}>" for finding in failures
    ), failures
    assert len(_extractions(world.api)) == 1


def test_unavailable_workflow_records_a_serializable_delivery_failure(world: CaptureWorld) -> None:
    world.app_settings = world.app_settings.model_copy(
        update={
            "correction_workflow": "019a0000-0000-7000-8000-000000000099@" + "f" * 40,
        }
    )
    world.configure(available=True)
    edit = world.edit("A")
    response = world.post(edit)
    admission = world.admission(edit)
    assert response["delivered"] is False
    assert admission.state is AdmissionState.DELIVERY_FAILED
    assert response["state"] == "delivery_failed"
    assert admission.delivery_failure == "resource_not_found"
    assert admission.answer_ref is None
    assert len(_extractions(world.api)) == 1
