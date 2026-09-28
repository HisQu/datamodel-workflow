"""Developer research trial stays local and scripted replies fail closed."""

from __future__ import annotations

import json
from contextlib import contextmanager
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread

import pytest
import yaml

from scripts.research_trial import __main__ as research_trial
from scripts.research_trial import provider as research_trial_provider
from src.datamodel_workflow.content_hash import utf8_sha256
from src.datamodel_workflow.generation.examples import document_vector_id, load_document_index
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

    def call(content: str | list[dict[str, str]]):
        messages = ([{"role": "user", "content": content}]
                    if isinstance(content, str) else content)
        connection = HTTPConnection("127.0.0.1", server.server_port, timeout=2)
        connection.request("POST", "/v1/chat/completions", body=json.dumps({
            "model": research_trial_provider.MODEL,
            "messages": messages,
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
    assert backend["CORPUS_SOURCE_TRIAL_URI"] == "mongodb://127.0.0.1:27027"
    assert backend["KISSKI_BASE_URL"] == "http://127.0.0.1:8023/v1"
    assert backend["APPDATA"] == frontend["APPDATA"] == str(tmp_path / "config")
    assert backend["XDG_CACHE_HOME"] == frontend["XDG_CACHE_HOME"] == str(tmp_path / "cache")
    assert backend["TEMP"] == frontend["TEMP"] == str(tmp_path / "tmp")
    assert "OPENAI_API_KEY" not in backend
    assert "OPENAI_API_KEY" not in frontend
    assert "MONGO_URI" not in frontend and "CORPUS_SOURCE_TRIAL_URI" not in frontend
    assert "DMW_CONNECTION_KEYRING" not in frontend
    connection, = research_trial._settings("a" * 40).project.corpus_imports.connections
    assert (connection.database, connection.collection, connection.source_id) == (
        "dmw_research_trial", "research_trial_import_source", "research-trial-installed",
    )
    assert connection.uri_env == "CORPUS_SOURCE_TRIAL_URI"
    assert b"#### Label: Person" in research_trial._files()["guidelines.md"]


def test_example_index_uses_exact_current_trial_refs_and_rejects_changed_text(
    monkeypatch, tmp_path,
):
    monkeypatch.setattr(research_trial, "RUNTIME", tmp_path)
    monkeypatch.setattr(research_trial.local_wp2, "_port_is_open", lambda port: port == 8013)
    config = tmp_path / "project.yaml"
    config.write_text(yaml.safe_dump(research_trial._settings("a" * 40).model_dump(mode="json")),
                      encoding="utf-8")
    (tmp_path / "accounts.json").write_text(json.dumps({
        research_trial.ACCOUNTS[0]: {"password": "only-a-test-password"},
    }), encoding="utf-8")
    expected = {research_trial.SOURCE_IDS[0]: "Alice petitioned.",
                research_trial.SOURCE_IDS[1]: "Bob petitioned.",
                "trial-import-a": "Ada petitioned in the fictional archive."}
    references = {identifier: document_reference(
        project_id="rg", corpus_id="rg", document_id=identifier,
        revision="import-example" if identifier == "trial-import-a" else utf8_sha256(text),
        text=text,
    ) for identifier, text in expected.items()}
    changed = {"text": False}

    class Response:
        status_code = 200

        def __init__(self, body):
            self.body = body

        def json(self):
            return self.body

    class Session:
        headers: dict[str, str]

        def __init__(self):
            self.headers = {}

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def post(self, url, *, json, timeout):
            assert url.endswith("/auth/login") and timeout == 30
            assert json["login"] == research_trial.ACCOUNTS[0]
            return Response({"access_token": "test-token"})

        def get(self, url, *, params, timeout):
            assert url.endswith("/api/corpus/source") and timeout == 30
            assert self.headers["Authorization"] == "Bearer test-token"
            identifier = params["document_id"]
            text = expected[identifier] + (" changed" if changed["text"] and
                                            identifier == "trial-import-a" else "")
            return Response({"current": references[identifier].model_dump(mode="json"),
                             "revision": {"document": references[identifier].model_dump(mode="json"),
                                          "sections": [text]}})

    monkeypatch.setattr(research_trial.requests, "Session", Session)
    research_trial.example_index()
    installed = yaml.safe_load(config.read_text(encoding="utf-8"))["workflow"]
    assert installed["modelling"]["example_task"] == "annotation"
    index = load_document_index(installed["index_path"], installed["index_revision"])
    query = references[research_trial.SOURCE_IDS[0]]
    candidate = references["trial-import-a"]
    result = index.similar(document_vector_id(query), query.text_sha256,
                           {document_vector_id(candidate): candidate.text_sha256}, 1)
    assert [hit.document_id for hit in result.hits] == [document_vector_id(candidate)]
    previous = config.read_bytes()
    changed["text"] = True
    with pytest.raises(RuntimeError, match="differs from the named fixture"):
        research_trial.example_index()
    assert config.read_bytes() == previous


def test_fictional_source_fixture_changes_only_named_collection(monkeypatch, tmp_path):
    monkeypatch.setattr(research_trial, "RUNTIME", tmp_path)
    (tmp_path / "project.yaml").write_text("trial", encoding="utf-8")
    rows: dict[str, dict] = {}

    class Cursor:
        def limit(self, count):
            return list(rows.values())[:count]

    class Collection:
        def find(self, query, projection):
            assert query == {} and projection == {"_id": 0}
            return Cursor()

        def replace_one(self, query, row, *, upsert):
            assert upsert and query == {"id": row["id"]}
            rows[row["id"]] = dict(row)

        def delete_one(self, query):
            del rows[query["id"]]

    class Database:
        def __getitem__(self, name):
            assert name == "research_trial_import_source"
            return Collection()

    class Client:
        admin = type("Admin", (), {"command": lambda self, command: command == "ping"})()

        def __init__(self, uri, *, serverSelectionTimeoutMS):
            assert uri == "mongodb://127.0.0.1:27027"
            assert serverSelectionTimeoutMS == 3000

        def __getitem__(self, name):
            assert name == "dmw_research_trial"
            return Database()

        def close(self):
            pass

    monkeypatch.setattr(research_trial, "MongoClient", Client)
    with pytest.raises(RuntimeError, match="Stage the full"):
        research_trial.source_fixture("missing")
    research_trial.source_fixture("full")
    assert set(rows) == {row["id"] for row in research_trial.IMPORT_ROWS}
    research_trial.source_fixture("missing")
    assert set(rows) == {"trial-import-a"}
    rows["unexpected"] = {"id": "unexpected", "text": "different"}
    with pytest.raises(RuntimeError, match="refusing edits"):
        research_trial.source_fixture("full")
    assert set(rows) == {"trial-import-a", "unexpected"}
    del rows["unexpected"]
    research_trial.source_fixture("full")
    assert set(rows) == {row["id"] for row in research_trial.IMPORT_ROWS}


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
def test_cohort_cq_replies_are_exactly_one_distinct_source_per_child(tmp_path):
    cursor = tmp_path / "cursor.txt"
    cursor.write_text(json.dumps({"scenario": "cohort-cq-gates", "step": 0}), encoding="utf-8")
    sources = fixture_sources()

    def prompt(selected: list[dict]) -> str:
        return ("D2 cohort CQ trial: Compare fictional petitioners.\n"
                "Translate the research intent into proposed plain-language competency questions.\n"
                "Sources: " + json.dumps(selected))

    with running_provider(cursor) as (server, call):
        assert call(prompt(sources))[0] == 409
        assert call(prompt([sources[1]]))[0] == 409
        assert server.step == 0
        alice = call(prompt([sources[0]]))
        assert alice[0] == 200
        alice_reply = json.loads(alice[1]["choices"][0]["message"]["content"])
        assert alice_reply["questions"][0]["question"] == "Who petitioned in Alice's record?"
        assert server.step == 1
        assert call(prompt([sources[0]]))[0] == 409
        bob = call(prompt([sources[1]]))
        assert bob[0] == 200
        bob_reply = json.loads(bob[1]["choices"][0]["message"]["content"])
        assert bob_reply["questions"][0]["question"] == "Who petitioned in Bob's record?"
        assert alice_reply != bob_reply
        assert research_trial_provider.load_cursor(cursor) == ("cohort-cq-gates", 2)
        assert call(prompt([sources[1]]))[0] == 409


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


@pytest.mark.integration
def test_human_gate_sequence_resumes_without_replaying_provider_prefix(tmp_path):
    cursor = tmp_path / "cursor.txt"
    cursor.write_text(json.dumps({"scenario": "human-gate", "step": 0}), encoding="utf-8")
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
        "model": ("Complete the bound ontology proposal", "ModelCompletionProposal"),
    }
    upstream = {1: ("plan",), 2: ("plan", "tbox"),
                3: ("plan", "tbox", "abox"),
                4: ("plan", "tbox", "abox", "shacl")}

    def prompt(index: int) -> str:
        kind, marker, _ = research_trial_provider.HUMAN_GATE_STEPS[index]
        return "\n".join((
            *contracts[kind], marker,
            blocks["plan" if kind == "plan" else "part"],
            *(f"Bound {port} proposal:" for port in upstream.get(index, ())),
        ))

    with running_provider(cursor) as (server, call):
        first = call(prompt(0))
        assert first[0] == 200
        assert server.step == 1
        assert call(prompt(0))[0] == 409
        assert server.step == 1
    with running_provider(cursor) as (server, call):
        assert server.step == 1
        for index in range(1, len(research_trial_provider.HUMAN_GATE_STEPS)):
            response = call(prompt(index))
            assert response[0] == 200
            proposal = json.loads(response[1]["choices"][0]["message"]["content"])
            if index == 4:
                assert set(proposal) == {"summary", "queries"}
            if index == 5:
                assert "questions" in proposal
            assert server.step == index + 1
        assert call(prompt(5))[0] == 409
    assert research_trial_provider.load_cursor(cursor) == ("human-gate", 6)


@pytest.mark.integration
def test_template_material_example_sequence_requires_roles_exact_material_and_accepted_example(
    tmp_path,
):
    cursor = tmp_path / "cursor.txt"
    cursor.write_text(json.dumps({"scenario": "template-material-example", "step": 0}),
                      encoding="utf-8")
    sources = fixture_sources()
    bea_text = "Bea recorded a separate fictional petition."
    bea = document_reference(project_id="rg", corpus_id="rg", document_id="trial-import-b",
                             revision="import-fictional-prior", text=bea_text)
    material = source_document(bea, (bea_text,)).model_dump(mode="json")
    shared = ("Trial shared text component: Treat Bea as historical context.\n"
              "Historical Bea reference:\n" + json.dumps(material))
    contracts = {
        "plan": ("Research intent:", "PlanProposal"),
        "tbox": ("Propose only TBox declarations", "TBoxProposal"),
        "abox": ("Propose only source-grounded ABox assertions", "ABoxProposal"),
        "shacl": ("Propose only owned SHACL shapes", "SHACLProposal"),
        "model": ("Complete the bound ontology proposal", "ModelCompletionProposal"),
    }
    upstream = {2: ("plan",), 3: ("plan", "tbox"),
                4: ("plan", "tbox", "abox"),
                5: ("plan", "tbox", "abox", "shacl")}
    example = ('--- ANNOTATION EXAMPLE 1 ---\n[INPUT TEXT]\n'
               'Header: "Ada petitioned in the fictional archive."\n'
               '[REQUIRED OUTPUT FOR THIS EXAMPLE]\nEntities: [Person: "Ada"]')

    def messages(index: int, *, role="developer", body=shared, include_example=True):
        kind, marker, _ = research_trial_provider.TEMPLATE_MATERIAL_STEPS[index]
        if kind == "annotation":
            return [{"role": "user", "content": marker + "\nAllowed label: Person"}]
        content = "\n".join((
            marker, "Exact selected source revisions and segment offsets:\n" + json.dumps(sources)
            if kind == "plan" else "Sources: " + json.dumps(sources),
            *(f"Bound {port} proposal:" for port in upstream.get(index, ())),
            example if kind == "plan" and include_example else "",
        ))
        if kind in {"plan", "model"}:
            return [
                {"role": "system", "content": "\n".join(contracts[kind])},
                {"role": role, "content": body},
                {"role": "user", "content": content},
            ]
        return [{"role": "user", "content": "\n".join((*contracts[kind], content))}]

    with running_provider(cursor) as (server, call):
        assert call(messages(0, include_example=False))[0] == 200
        assert server.step == 1
        assert call(messages(1, role="user"))[0] == 409
        assert call(messages(1, body=shared.replace(bea_text, "Wrong Bea text")))[0] == 409
        assert call(messages(1, include_example=False))[0] == 409
        assert server.step == 1
        for index in range(1, 6):
            response = call(messages(index))
            assert response[0] == 200
            if index == 5:
                assert set(json.loads(response[1]["choices"][0]["message"]["content"])) == {
                    "summary", "queries",
                }
            assert server.step == index + 1
        assert call(messages(5))[0] == 409
    assert research_trial_provider.load_cursor(cursor) == ("template-material-example", 6)
