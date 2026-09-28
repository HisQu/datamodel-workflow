"""Developer research trial stays local and scripted replies fail closed."""

from __future__ import annotations

import json
from contextlib import contextmanager
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread

import pytest

from scripts.research_trial import __main__ as research_trial
from scripts.research_trial import provider as research_trial_provider
from src.datamodel_workflow.content_hash import utf8_sha256
from src.datamodel_workflow.runtime.inputs import source_document
from src.datamodel_workflow.text_references import document_reference


def fixture_sources() -> list[dict]:
    sources = []
    for document_id, text in (("99993101", "Alice petitioned."),
                              ("99993102", "Bob petitioned.")):
        document = document_reference(
            project_id="rg", corpus_id="rg", document_id=document_id,
            revision=utf8_sha256(text), text=text,
        )
        sources.append(source_document(document, (text,)).model_dump(mode="json"))
    return sources


@contextmanager
def running_provider(cursor: Path):
    key = "fixture-key-with-enough-characters"
    server = research_trial_provider.FixtureServer(("127.0.0.1", 0), key, cursor)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()

    def call(content: str):
        connection = HTTPConnection("127.0.0.1", server.server_port, timeout=2)
        connection.request("POST", "/v1/chat/completions", body=json.dumps({
            "model": research_trial_provider.MODEL,
            "messages": [{"role": "user", "content": content}],
        }), headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
        response = connection.getresponse()
        result = response.status, json.loads(response.read())
        connection.close()
        return result

    try:
        yield server, call
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_trial_environments_are_isolated_and_frontend_has_no_secret(monkeypatch, tmp_path):
    monkeypatch.setattr(research_trial, "RUNTIME", tmp_path)
    for directory in ("config", "cache", "tmp"):
        (tmp_path / directory).mkdir()
    monkeypatch.setenv("OPENAI_API_KEY", "ambient-key")
    backend = research_trial._environment()
    frontend = research_trial._frontend_environment()
    assert backend["MONGO_DB"] == "dmw_research_trial"
    assert backend["KISSKI_BASE_URL"] == "http://127.0.0.1:8023/v1"
    assert backend["APPDATA"] == frontend["APPDATA"] == str(tmp_path / "config")
    assert backend["XDG_CACHE_HOME"] == frontend["XDG_CACHE_HOME"] == str(tmp_path / "cache")
    assert backend["TEMP"] == frontend["TEMP"] == str(tmp_path / "tmp")
    assert "OPENAI_API_KEY" not in backend
    assert "OPENAI_API_KEY" not in frontend
    assert "MONGO_URI" not in frontend and "DMW_CONNECTION_KEYRING" not in frontend


@pytest.mark.integration
def test_provider_rejects_unexpected_prompt_and_persists_cursor(tmp_path):
    cursor = tmp_path / "cursor.txt"
    sources = fixture_sources()
    block = "Exact selected source revisions and segment offsets:\n" + json.dumps(sources)
    with running_provider(cursor) as (server, call):
        assert call("unrelated prompt")[0] == 409
        assert server.step == 0 and not cursor.exists()
        initial = call("Research intent: Alice petitioned.\n" + block)
        assert initial[0] == 200
        assert json.loads(initial[1]["choices"][0]["message"]["content"])["questions"]
        assert json.loads(cursor.read_text(encoding="utf-8")) == {
            "scenario": "research-loop", "step": 1,
        }
        assert call("Research intent: Alice petitioned.\n" + block)[0] == 409
        model = call("Proposed interpretation and questions:\n" + block)
        assert model[0] == 200
        reply = json.loads(model[1]["choices"][0]["message"]["content"])
        assert reply["evidence"][0]["source_id"] == sources[0]["source_id"]
        assert server.step == 2
    resumed = research_trial_provider.FixtureServer(("127.0.0.1", 0),
                                                     "fixture-key-with-enough-characters", cursor)
    try:
        assert resumed.step == 2
    finally:
        resumed.server_close()


def test_replies_reset_only_when_stopped(monkeypatch, tmp_path):
    monkeypatch.setattr(research_trial, "RUNTIME", tmp_path)
    monkeypatch.setattr(research_trial, "_state", lambda: {"worker": {"pid": 1}})
    cursor = tmp_path / "provider-cursor.txt"
    cursor.write_text(json.dumps({"scenario": "research-loop", "step": 6}), encoding="utf-8")
    try:
        research_trial.reset_replies()
    except RuntimeError:
        pass
    else:
        raise AssertionError("live trial reset unexpectedly succeeded")
    assert research_trial_provider.load_cursor(cursor) == ("research-loop", 6)
    monkeypatch.setattr(research_trial, "_state", lambda: {})
    research_trial.reset_replies("cq-only")
    assert research_trial_provider.load_cursor(cursor) == ("cq-only", 0)
    with pytest.raises(ValueError, match="reset-replies"):
        cursor.write_text("6", encoding="utf-8")
        research_trial_provider.load_cursor(cursor)


@pytest.mark.integration
def test_cq_only_replies_require_selected_question_and_revision(tmp_path):
    cursor = tmp_path / "cursor.txt"
    cursor.write_text(json.dumps({"scenario": "cq-only", "step": 0}), encoding="utf-8")
    prompt = ("Translate the research intent into proposed plain-language competency questions.\n"
              "Selected CQ decision: " + json.dumps({"question": research_trial_provider.AUTHOR_QUESTION},
                                                    separators=(",", ":")) + "\n"
              "Sources: " + json.dumps(fixture_sources()))
    with running_provider(cursor) as (server, call):
        assert call(prompt.replace(research_trial_provider.AUTHOR_QUESTION, "unselected"))[0] == 409
        assert server.step == 0
        first = call(prompt)
        assert first[0] == 200
        assert json.loads(first[1]["choices"][0]["message"]["content"])["questions"][0]["question"] == "Who petitioned?"
        assert call(prompt)[0] == 409
        second = call(prompt + "\nCurrent correction (takes precedence for this new attempt):\n"
                      + research_trial_provider.CQ_REVISION)
        assert second[0] == 200
        assert json.loads(second[1]["choices"][0]["message"]["content"])["questions"][0]["question"] == research_trial_provider.CQ_REVISION
        assert research_trial_provider.load_cursor(cursor) == ("cq-only", 2)
        assert call(prompt)[0] == 409


@pytest.mark.integration
def test_artifact_parts_sequence_projects_existing_model_fixture_once(tmp_path):
    cursor = tmp_path / "cursor.txt"
    cursor.write_text(json.dumps({"scenario": "artifact-parts", "step": 0}), encoding="utf-8")
    sources = fixture_sources()
    source_blocks = {
        "plan": "Exact selected source revisions and segment offsets:\n" + json.dumps(sources),
        "part": "Sources: " + json.dumps(sources),
    }
    contracts = {
        "plan": ("Research intent:", "PlanProposal"),
        "tbox": ("Propose only TBox declarations", "TBoxProposal"),
        "abox": ("Propose only source-grounded ABox assertions", "ABoxProposal"),
        "shacl": ("Propose only owned SHACL shapes", "SHACLProposal"),
        "model": ("Complete the bound ontology proposal", "ModelCompletionProposal"),
    }
    upstream = {4: ("plan",), 5: ("plan", "tbox"),
                6: ("plan", "tbox", "abox"),
                7: ("plan", "tbox", "abox", "shacl")}
    expected_keys = {
        "tbox": {"summary", "tbox", "tbox_removals_nt"},
        "abox": {"summary", "abox", "evidence"},
        "shacl": {"summary", "shapes", "shape_removals_nt"},
        "model": {"summary", "queries"},
    }
    def prompt(index: int, kind: str, intent_tag: str) -> str:
        return "\n".join((
            *contracts[kind], intent_tag,
            source_blocks["plan" if kind == "plan" else "part"],
            *(f"Bound {port} proposal:" for port in upstream.get(index, ())),
        ))

    with running_provider(cursor) as (server, call):
        assert call(prompt(0, "abox", "D2 standalone ABox trial:"))[0] == 409
        assert server.step == 0
        projected = {}
        for index, (kind, intent_tag, _) in enumerate(research_trial_provider.ARTIFACT_STEPS):
            response = call(prompt(index, kind, intent_tag))
            assert response[0] == 200
            proposal = json.loads(response[1]["choices"][0]["message"]["content"])
            if kind != "plan":
                assert set(proposal) == expected_keys[kind]
                projected.setdefault(kind, proposal)
                if kind == "abox":
                    assert proposal["evidence"][0]["source_id"] == sources[0]["source_id"]
                if index >= 4:
                    assert proposal == projected[kind]
            assert research_trial_provider.load_cursor(cursor) == ("artifact-parts", index + 1)
        assert call(prompt(7, "model", "D2 composed model trial:"))[0] == 409


@pytest.mark.integration
def test_verification_assessment_sequence_cites_bound_failure(tmp_path):
    cursor = tmp_path / "cursor.txt"
    cursor.write_text(json.dumps({"scenario": "verification-assessment", "step": 0}),
                      encoding="utf-8")
    sources = fixture_sources()
    blocks = {
        "plan": "Exact selected source revisions and segment offsets:\n" + json.dumps(sources),
        "part": "Sources: " + json.dumps(sources),
    }
    contracts = {
        "plan": ("Research intent:", "PlanProposal"),
        "tbox": ("Propose only TBox declarations", "TBoxProposal"),
        "abox": ("Propose only source-grounded ABox assertions", "ABoxProposal"),
        "shacl": ("Propose only owned SHACL shapes", "SHACLProposal"),
        "ai_review": ("Assess the exact bound proposal", "AssessmentProposal"),
    }
    upstream = {1: ("plan",), 2: ("plan", "tbox"),
                3: ("plan", "tbox", "abox")}
    violation = "Less than 2 values"
    verification = {
        "status": "failed",
        "tbox": {"producer_id": "tbox"},
        "abox": {"producer_id": "abox"},
        "shacl": {"producer_id": "shacl"},
        "contract_report": {"shacl": {
            "status": "failed",
            "detail": f"MinCountConstraintComponent: {violation}",
        }},
    }
    proposals = {}

    def prompt(index: int, kind: str, tag: str, *, report: dict = verification,
               wrong_abox: bool = False) -> str:
        local = index if index < 4 else index - 4
        bound = (("abox", "verification") if kind == "ai_review"
                 else upstream.get(local, ()))
        abox = json.loads(json.dumps(proposals.get("abox", {})))
        if abox.get("evidence"):
            abox["evidence"][0]["rationale"] = None
            abox["evidence"][0]["object"].update({"datatype": None, "language": None})
        if wrong_abox:
            abox["abox"] = abox["abox"].replace("own:alice", "own:bob")
        values = {"abox": abox, "verification": report}
        return "\n".join((
            *contracts[kind], tag,
            blocks["plan" if kind == "plan" else "part"],
            *(f"Bound {port} proposal:\n{json.dumps(values.get(port, {}))}"
              for port in bound),
        ))

    with running_provider(cursor) as (server, call):
        assert call(prompt(0, "ai_review", "D2 assessment trial:"))[0] == 409
        for index, (kind, tag, _) in enumerate(research_trial_provider.VALIDATION_STEPS):
            if kind == "ai_review":
                wrong = {**verification, "status": "passed"}
                assert call(prompt(index, kind, tag, report=wrong))[0] == 409
                malformed = {**verification, "contract_report": []}
                assert call(prompt(index, kind, tag, report=malformed))[0] == 409
                assert call(prompt(index, kind, tag, wrong_abox=True))[0] == 409
                assert server.step == index
            response = call(prompt(index, kind, tag))
            assert response[0] == 200
            proposal = json.loads(response[1]["choices"][0]["message"]["content"])
            if kind == "abox":
                proposals["abox"] = proposal
                assert proposal["evidence"][0]["source_id"] == sources[0]["source_id"]
            if kind == "shacl":
                assert "sh:minCount 2" in proposal["shapes"]
                assert "sh:minCount 1" not in proposal["shapes"]
            if kind == "ai_review":
                assert set(proposal) == {"summary", "findings"}
                citations = proposal["findings"][0]["citations"]
                assert citations[0] == {"input": "verification",
                                        "pointer": "/contract_report/shacl/detail",
                                        "quote": violation}
                assert citations[1]["input"] == "artifact"
                assert proposal["findings"][0]["severity"] == "critical"
            assert research_trial_provider.load_cursor(cursor) == (
                "verification-assessment", index + 1,
            )
        assert call(prompt(8, "ai_review", "D2 assessment trial:"))[0] == 409
