"""Isolated research-trial setup and CLI contracts."""

from __future__ import annotations

from copy import deepcopy
import json

import pytest
import yaml

from scripts.research_trial import __main__ as research_trial
from scripts.research_trial import provider as research_trial_provider
from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.generation.examples import (
    document_vector_id,
    load_document_index,
)
from datamodel_workflow.core.text_references import document_reference
from datamodel_workflow.validation.catalogue import parse_cq_catalogue


def test_trial_environments_are_isolated_and_frontend_has_no_secret(
    monkeypatch, tmp_path
):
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
    assert (
        backend["XDG_CACHE_HOME"]
        == frontend["XDG_CACHE_HOME"]
        == str(tmp_path / "cache")
    )
    assert backend["TEMP"] == frontend["TEMP"] == str(tmp_path / "tmp")
    assert "OPENAI_API_KEY" not in backend
    assert (
        research_trial._settings("a" * 40).workflow.modelling.corpus_search is not None
    )
    assert "OPENAI_API_KEY" not in frontend
    assert "MONGO_URI" not in frontend and "CORPUS_SOURCE_TRIAL_URI" not in frontend
    assert "DMW_CONNECTION_KEYRING" not in frontend
    (connection,) = research_trial._settings(
        "a" * 40
    ).project.corpus_imports.connections
    assert (connection.database, connection.collection, connection.source_id) == (
        "dmw_research_trial",
        "research_trial_import_source",
        "research-trial-installed",
    )
    assert connection.uri_env == "CORPUS_SOURCE_TRIAL_URI"
    assert b"#### Label: Person" in research_trial._files()["guidelines.md"]
    (catalogue_question,) = parse_cq_catalogue(
        research_trial._files()["cqs.json"], "core"
    )
    assert catalogue_question.cq_id == "HYP-001-3.08"
    assert "benefice" in catalogue_question.question
    assert catalogue_question.expected is None
    assert catalogue_question.query is None
    assert catalogue_question.reviewed_revision is None
    assert "Nikolaus Velde" in research_trial.CATALOGUE_SOURCE["header"]
    assert "Heinrich Arndt" in research_trial.CATALOGUE_SOURCE["header"]


@pytest.mark.disable_socket
def test_example_index_uses_exact_current_trial_refs_and_rejects_changed_text(
    monkeypatch,
    tmp_path,
):
    monkeypatch.setattr(research_trial, "RUNTIME", tmp_path)
    monkeypatch.setattr(research_trial, "_port_is_open", lambda port: port == 8013)
    config = tmp_path / "project.yaml"
    config.write_text(
        yaml.safe_dump(research_trial._settings("a" * 40).model_dump(mode="json")),
        encoding="utf-8",
    )
    (tmp_path / "accounts.json").write_text(
        json.dumps(
            {
                research_trial.ACCOUNTS[0]: {"password": "only-a-test-password"},
            }
        ),
        encoding="utf-8",
    )
    expected = {
        research_trial.SOURCE_IDS[0]: "Alice petitioned.",
        research_trial.SOURCE_IDS[1]: "Bob petitioned.",
        "trial-import-a": "Ada petitioned in the fictional archive.",
        research_trial.MODEL_EXAMPLE_ROW["id"]: research_trial.MODEL_EXAMPLE_ROW[
            "text"
        ],
        research_trial.CATALOGUE_SOURCE["id"]: research_trial.CATALOGUE_SOURCE[
            "header"
        ],
    }
    references = {
        identifier: document_reference(
            project_id="rg",
            corpus_id="rg",
            document_id=identifier,
            revision="import-example"
            if identifier.startswith("trial-import-")
            else utf8_sha256(text),
            text=text,
        )
        for identifier, text in expected.items()
    }
    changed = {"text": False}
    returned_sources: list[tuple[str, str]] = []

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
            text = expected[identifier] + (
                " changed" if changed["text"] and identifier == "trial-import-a" else ""
            )
            returned_sources.append((identifier, text))
            return Response(
                {
                    "current": references[identifier].model_dump(mode="json"),
                    "revision": {
                        "document": references[identifier].model_dump(mode="json"),
                        "sections": [text],
                    },
                }
            )

    monkeypatch.setattr(research_trial.requests, "Session", Session)
    research_trial.example_index()
    installed = yaml.safe_load(config.read_text(encoding="utf-8"))["workflow"]
    assert installed["modelling"]["example_task"] == "annotation"
    index = load_document_index(installed["index_path"], installed["index_revision"])
    query = references[research_trial.SOURCE_IDS[0]]
    candidate = references["trial-import-a"]
    result = index.similar(
        document_vector_id(query),
        query.text_sha256,
        {document_vector_id(candidate): candidate.text_sha256},
        1,
    )
    assert [hit.document_id for hit in result.hits] == [document_vector_id(candidate)]
    research_trial.example_index(include_model_source=True)
    installed = yaml.safe_load(config.read_text(encoding="utf-8"))["workflow"]
    index = load_document_index(installed["index_path"], installed["index_revision"])
    model_source = references[research_trial.MODEL_EXAMPLE_ROW["id"]]
    result = index.similar(
        document_vector_id(references[research_trial.SOURCE_IDS[1]]),
        references[research_trial.SOURCE_IDS[1]].text_sha256,
        {document_vector_id(model_source): model_source.text_sha256},
        1,
    )
    assert [hit.document_id for hit in result.hits] == [
        document_vector_id(model_source)
    ]
    research_trial.example_index(
        include_model_source=True, include_catalogue_source=True
    )
    installed = yaml.safe_load(config.read_text(encoding="utf-8"))["workflow"]
    index = load_document_index(installed["index_path"], installed["index_revision"])
    hyp = references[research_trial.CATALOGUE_SOURCE["id"]]
    result = index.similar(
        document_vector_id(hyp),
        hyp.text_sha256,
        {document_vector_id(candidate): candidate.text_sha256},
        1,
    )
    assert [hit.document_id for hit in result.hits] == [document_vector_id(candidate)]
    previous = {
        path.name: path.read_bytes() for path in tmp_path.iterdir() if path.is_file()
    }
    returned_sources.clear()
    changed["text"] = True
    with pytest.raises(RuntimeError):
        research_trial.example_index()
    assert returned_sources == [
        (identifier, expected[identifier]) for identifier in research_trial.SOURCE_IDS
    ] + [
        ("trial-import-a", expected["trial-import-a"] + " changed"),
    ]
    assert {
        path.name: path.read_bytes() for path in tmp_path.iterdir() if path.is_file()
    } == previous
    changed["text"] = False
    research_trial.example_index()
    installed = yaml.safe_load(config.read_text(encoding="utf-8"))["workflow"]
    repaired = load_document_index(installed["index_path"], installed["index_revision"])
    result = repaired.similar(
        document_vector_id(query),
        query.text_sha256,
        {document_vector_id(candidate): candidate.text_sha256},
        1,
    )
    assert [hit.document_id for hit in result.hits] == [document_vector_id(candidate)]


def test_fictional_source_fixture_changes_only_named_collection(monkeypatch, tmp_path):
    monkeypatch.setattr(research_trial, "RUNTIME", tmp_path)
    (tmp_path / "project.yaml").write_text("trial", encoding="utf-8")
    rows: dict[str, dict] = {}
    writes: list[tuple[str, str]] = []

    class Cursor:
        def limit(self, count):
            return list(rows.values())[:count]

    class Collection:
        def find(self, query, projection):
            assert query == {} and projection == {"_id": 0}
            return Cursor()

        def replace_one(self, query, row, *, upsert):
            assert upsert and query == {"id": row["id"]}
            writes.append(("replace", row["id"]))
            rows[row["id"]] = dict(row)

        def delete_one(self, query):
            writes.append(("delete", query["id"]))
            del rows[query["id"]]

    class Database:
        def __getitem__(self, name):
            assert name == "research_trial_import_source"
            return Collection()

    class Client:
        admin = type(
            "Admin", (), {"command": lambda self, command: command == "ping"}
        )()

        def __init__(self, uri, *, serverSelectionTimeoutMS):
            assert uri == "mongodb://127.0.0.1:27027"
            assert serverSelectionTimeoutMS == 3000

        def __getitem__(self, name):
            assert name == "dmw_research_trial"
            return Database()

        def close(self):
            pass

    monkeypatch.setattr(research_trial, "MongoClient", Client)
    with pytest.raises(RuntimeError):
        research_trial.source_fixture("missing")
    assert rows == {} and writes == []
    research_trial.source_fixture("full")
    assert set(rows) == {row["id"] for row in research_trial.IMPORT_ROWS}
    previous_rows, previous_writes = deepcopy(rows), list(writes)
    assert research_trial.MODEL_EXAMPLE_ROW["id"] not in rows
    with pytest.raises(RuntimeError):
        research_trial.source_fixture("model-missing")
    assert rows == previous_rows and writes == previous_writes
    research_trial.source_fixture("model-full")
    assert (
        rows[research_trial.MODEL_EXAMPLE_ROW["id"]] == research_trial.MODEL_EXAMPLE_ROW
    )
    research_trial.source_fixture("model-missing")
    assert set(rows) == {row["id"] for row in research_trial.IMPORT_ROWS}
    research_trial.source_fixture("missing")
    assert set(rows) == {"trial-import-a"}
    rows["unexpected"] = {"id": "unexpected", "text": "different"}
    previous_rows, previous_writes = deepcopy(rows), list(writes)
    with pytest.raises(RuntimeError):
        research_trial.source_fixture("full")
    assert rows == previous_rows and writes == previous_writes
    del rows["unexpected"]
    research_trial.source_fixture("full")
    assert set(rows) == {row["id"] for row in research_trial.IMPORT_ROWS}


def test_replies_reset_only_when_stopped(monkeypatch, tmp_path):
    monkeypatch.setattr(research_trial, "RUNTIME", tmp_path)
    monkeypatch.setattr(research_trial, "_state", lambda: {"worker": {"pid": 1}})
    cursor = tmp_path / "provider-cursor.txt"
    cursor.write_text(
        json.dumps({"scenario": "research-loop", "step": 6}), encoding="utf-8"
    )
    previous = cursor.read_bytes()
    with pytest.raises(RuntimeError):
        research_trial.reset_replies()
    assert cursor.read_bytes() == previous
    assert research_trial_provider.load_cursor(cursor) == ("research-loop", 6)
    monkeypatch.setattr(research_trial, "_state", lambda: {})
    research_trial.reset_replies("cq-only")
    assert research_trial_provider.load_cursor(cursor) == ("cq-only", 0)
    cursor.write_text("6", encoding="utf-8")
    with pytest.raises(ValueError) as failure:
        research_trial_provider.load_cursor(cursor)
    assert isinstance(failure.value.__cause__, TypeError)
    assert cursor.read_bytes() == b"6"
    research_trial.reset_replies("cq-only")
    assert research_trial_provider.load_cursor(cursor) == ("cq-only", 0)
