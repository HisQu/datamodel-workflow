"""Spec: ADR-0025 and the human-checks brief gate human edits like agent output.

Invalid edits leave the step waiting; a confirmed result can still be accepted.
"""

from __future__ import annotations

from copy import deepcopy
from functools import partial
from typing import TYPE_CHECKING

import pytest

from dmw.data import AdmissionState, CurationState, EmbeddedCheckEngine, ResultKey
from dmw.data.checks.outcomes import cannot_run_results
from dmw.data.checks.worker_engine import ProcessCheckEngine
from dmw.data.knowledge.services.extractions import Extractions
from dmw.kernel.checks import (
    CannotRunReason,
    CheckKind,
    CheckReport,
    CheckResult,
    CheckStatus,
)
from dmw.kernel.ids import ProjectId, ThreadId, UserId
from dmw.kernel.refs import VersionRef
from dmw.threads import TurnKind
from tests.api.companion_captures_setup import NAME, accept_in_module_d
from tests.api.library_extraction import extractions
from tests.api.routes.data.test_instance_data_routes import _ok
from tests.api.threads_setup import ENTRY
from tests.support import at, each

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.data import ExtractionRecord, ResultReference
    from dmw.kernel.checks import CheckRequest
    from tests.api.companion_captures_setup import CaptureWorld

pytestmark = pytest.mark.mongo_integration
pytest_plugins = ("tests.api.routes.test_companion_captures",)


def _review(world: CaptureWorld) -> tuple[str, int, dict[str, JsonValue]]:
    api = world.api
    portal = api.client.portal
    assert portal is not None
    source, _ = str(world.base["source"]).split("#")
    actor = UserId.parse(
        str(
            at(
                _ok(api.client.get("/api/accounts/sessions/current", headers=api.headers)),
                "user",
                "id",
            )
        )
    )
    loaded = portal.call(
        partial(
            world.resources.threads.starts.fork,
            ThreadId.parse(source),
            project_id=ProjectId.parse(api.project_id),
            at_entry=int(str(at(world.base, "facts", "generation", "result_entry"))),
            title="Fictional human check",
            bindings=None,
            workflow=VersionRef.parse(world.app_settings.correction_workflow),
            continue_with_step="correct",
            actor=actor,
            client_key="human-check-review",
        )
    )
    request = portal.call(
        partial(
            world.resources.threads.conversation.request_turn,
            loaded.thread.thread_id,
            turn_kind=TurnKind.STEP,
            step_key="correct",
            step=None,
            input_entries={},
            client_key="human-check-request",
            actor=actor,
        )
    )
    result = request.payload.model_dump(mode="json")["inputs"]
    assert isinstance(result, list)
    value = at(result[0], "value")
    assert isinstance(value, dict)
    return str(loaded.thread.thread_id), request.number, value


def _refuse_edit(
    world: CaptureWorld,
    thread: str,
    request: int,
    result: dict[str, JsonValue],
    *,
    defect: str,
    finding: str,
) -> None:
    """Spec: human-checks requires model, SHACL and exact frozen-source evidence checks."""
    statements = result["statements"]
    assert isinstance(statements, list)
    statement = statements[1]
    assert isinstance(statement, dict)
    evidence = at(statement, "evidence", 0)
    assert isinstance(evidence, dict)
    if defect == "triple":
        statement["triples"] = ['<urn:dmw:entity:ortwin> <urn:invented> "x" .']
    elif defect == "shacl":
        result["statements"] = statements[:1]
    elif defect == "quote":
        evidence["quote"] = "Absent fictional quote"
    elif defect == "offset":
        evidence["start"] = int(str(evidence["start"])) + 1
    elif defect == "source":
        evidence["segment"] = str(evidence["segment"]).replace("#head", "#missing")
    else:
        result["model"] = str(result["model"]).split("@")[0] + "@" + "f" * 40
    response = world.api.client.post(
        f"/api/threads/{thread}/human-inputs",
        headers=world.api.headers,
        json={"answers_entry": request, "result": result, "client_request_id": "bad-edit"},
    )
    assert response.status_code == 422, response.text
    body = response.json()
    assert body["code"] == "output_invalid", (defect, body)
    assert finding.lower() in str(body["details"]["problems"]).lower()
    entries = _ok(world.api.client.get(f"/api/threads/{thread}/entries", headers=world.api.headers))
    assert not any(
        at(entry, "payload", "kind") == "human_input" for entry in each(entries, "entries")
    )


def test_invalid_edits_leave_review_waiting_and_unchanged_confirmation_is_accepted(
    world: CaptureWorld,
) -> None:
    """Spec: human-checks keeps confirmation of an unchanged valid output working."""
    thread, request, result = _review(world)
    for defect, finding in (
        ("triple", "no property"),
        ("shacl", "A person needs a name"),
        ("quote", "quote"),
        ("offset", "offset"),
        ("model", "versions"),
        ("source", "document"),
    ):
        _refuse_edit(world, thread, request, deepcopy(result), defect=defect, finding=finding)
    response = _ok(
        world.api.client.post(
            f"/api/threads/{thread}/human-inputs",
            headers=world.api.headers,
            json={"answers_entry": request, "result": result, "client_request_id": "confirm"},
        ),
        201,
    )
    assert at(response, "payload", "result") == result
    accepted = accept_in_module_d(
        world.api, world.resources, f"{thread}#{response['number']}", "Fictional output checked."
    )
    assert accepted.state is CurationState.ACCEPTED


def _engine_stopped(patch: pytest.MonkeyPatch, reason: CannotRunReason) -> None:
    """The check engine, replaced at its port by one whose shapes could not run for `reason`,
    whether the server checks in its own process or in check workers
    (`data.checks.worker_processes`). A replaced engine gives other reports, so it has its
    own cache identity: no report the real engine gave for the same request answers in its
    place."""

    async def run_checks(_self: object, _request: CheckRequest) -> CheckReport:
        return CheckReport(
            engine="fictional",
            asserted_triple_count=0,
            inferred_triple_count=None,
            results=(
                CheckResult(
                    check_id="shapes",
                    kind=CheckKind.SHAPES,
                    status=CheckStatus.CANNOT_RUN,
                    summary=f"The fictional engine stopped: {reason}.",
                    cannot_run_reason=reason,
                    findings=(),
                    finding_count=0,
                    solution_count=None,
                ),
            ),
        )

    for engine in (EmbeddedCheckEngine, ProcessCheckEngine):
        patch.setattr(engine, "run_checks", run_checks)
        patch.setattr(engine, "cache_identity", f"fictional engine stopped: {reason}")


def _engine_stops(patch: pytest.MonkeyPatch, reason: CannotRunReason) -> None:
    """The check engine at its port, with every check a run names not run for `reason`, as
    the real engine reports a run it stopped: a complete report under the engine's own cache
    identity, which the result cache keeps as it keeps any such report."""

    async def run_checks(_self: object, request: CheckRequest) -> CheckReport:
        message = f"The fictional engine stopped: {reason}."
        return CheckReport("fictional", 0, None, cannot_run_results(request, reason, message))

    for engine in (EmbeddedCheckEngine, ProcessCheckEngine):
        patch.setattr(engine, "run_checks", run_checks)


@pytest.mark.parametrize(
    "reason", [CannotRunReason.TIME_LIMIT_EXCEEDED, CannotRunReason.ENGINE_FAILED]
)
def test_checks_stopped_by_the_engine_ask_to_try_again_instead_of_refusing(
    world: CaptureWorld, monkeypatch: pytest.MonkeyPatch, reason: CannotRunReason
) -> None:
    """Spec: human-checks: a transient engine stop gives no verdict on the answer, so the
    web answer is `dependency_unavailable` and the companion delivery stays pending. The
    answer sent again, unchanged, to the same engine, is checked again (#281, F5): a kept
    report that met the time limit answers a page's view, never a retry."""
    thread, request, result = _review(world)
    answer = {"answers_entry": request, "result": result, "client_request_id": "engine-down"}
    edit = world.edit("Adela Fictional")
    with monkeypatch.context() as patch:
        _engine_stops(patch, reason)
        response = world.api.client.post(
            f"/api/threads/{thread}/human-inputs", headers=world.api.headers, json=answer
        )
        assert response.status_code == 503, response.text
        assert response.json()["code"] == "dependency_unavailable"
        assert world.post(edit)["state"] == "recorded"
    _ok(
        world.api.client.post(
            f"/api/threads/{thread}/human-inputs", headers=world.api.headers, json=answer
        ),
        201,
    )
    proposals = world.configure(available=True)
    assert world.api.client.portal is not None
    assert world.api.client.portal.call(proposals.deliver_pending) == 1
    assert world.admission(edit).state is AdmissionState.DELIVERED


def test_checks_that_cannot_run_on_this_input_refuse_the_answer_for_good(
    world: CaptureWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Spec: human-checks: a reason that repeats on every run (here the frozen model's
    shapes) refuses the answer with B's reason, so a companion proposal never retries."""
    thread, request, result = _review(world)
    edit = world.edit("Adela Fictional")
    with monkeypatch.context() as patch:
        _engine_stopped(patch, CannotRunReason.INVALID_SHAPES)
        response = world.api.client.post(
            f"/api/threads/{thread}/human-inputs",
            headers=world.api.headers,
            json={"answers_entry": request, "result": result, "client_request_id": "shapes"},
        )
        assert response.status_code == 422, response.text
        body = response.json()
        assert body["code"] == "output_invalid"
        assert "could not run" in str(body["details"]["problems"])
        assert world.post(edit)["state"] == "delivery_failed"
    admission = world.admission(edit)
    assert admission.delivery_failure == "output_invalid"
    assert admission.answer_ref is None


def test_second_historians_invalid_deletion_is_an_attributed_delivery_failure(
    world: CaptureWorld,
) -> None:
    """Spec: ADR-0025 checks corrections; deleting a required name fails SHACL."""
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
    admission = world.admission(deletion)
    assert response["state"] == "delivery_failed"
    assert response["delivered"] is False
    assert admission.delivery_failure == "output_invalid"
    assert admission.answer_ref is None
    envelope = admission.proposal
    assert envelope.human_binding.user_id == world.historians[1].user_id
    assert not envelope.additions
    assert len(envelope.deletions) == 1
    assert len(extractions(world.api)) == 2


def _second_document_version(world: CaptureWorld) -> str:
    """A further fictional document version in the Thread's corpus."""
    api = world.api
    corpus = str(at(api.thread_body, "facts", "bindings", "corpus_version")).split("@")[0]
    imported = _ok(
        api.client.post(
            f"/api/corpora/{corpus}/imports",
            headers=api.headers,
            json={
                "mode": "upsert",
                "expected_version": None,
                "segmentation": None,
                "documents": [
                    {"key": "1/1", "text": "Fictional preface. " + ENTRY, "metadata": {}}
                ],
            },
        )
    )
    commit = str(imported["version"]).split("@")[1]
    listing = _ok(
        api.client.get(f"/api/corpora/{corpus}/versions/{commit}/documents", headers=api.headers)
    )
    return str(at(listing, "documents", 0, "reference"))


def test_correction_of_a_result_from_several_documents_keeps_them_all(
    world: CaptureWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Spec: W-15 and CP-2: the answer keeps every document version the base result names."""
    base = ResultKey.parse(str(world.base["source"]))
    documents = tuple(
        sorted({str(at(world.base, "facts", "document")), _second_document_version(world)})
    )
    view = Extractions.view

    async def several_documents(self: Extractions, source: ResultReference) -> ExtractionRecord:
        record = await view(self, source)
        if record.facts.key != base:
            return record
        facts = record.facts.model_copy(update={"documents": documents})
        return record.model_copy(update={"facts": facts})

    monkeypatch.setattr(Extractions, "view", several_documents)
    edit = world.edit("Adela Fictional")
    response = world.post(edit)
    assert response["state"] == "delivered", world.admission(edit)
    answer_ref = world.admission(edit).answer_ref
    assert answer_ref is not None
    thread, number = answer_ref.split("#")
    entries = _ok(world.api.client.get(f"/api/threads/{thread}/entries", headers=world.api.headers))
    answer = next(entry for entry in each(entries, "entries") if str(at(entry, "number")) == number)
    assert at(answer, "payload", "result", "documents") == list(documents)
