from __future__ import annotations

import json

import pytest

from datamodel_workflow import e2e_batch_runner as runner
from datamodel_workflow.api import workflow_outcome


def test_parse_ids_file_supports_ranges_and_deduplicates(tmp_path):
    path = tmp_path / "ids.txt"
    path.write_text(
        "range:10300567-10300569\n10300568\n# comment\nHYP-001\n", encoding="utf-8"
    )
    assert runner._parse_ids_file(str(path)) == [
        "10300567",
        "10300568",
        "10300569",
        "HYP-001",
    ]


def test_parse_ids_file_rejects_invalid_and_descending_ranges(tmp_path):
    path = tmp_path / "ids.txt"
    for contents in (
        "range:abc123\n",
        "range:10300010-10300001\n",
        "range:1-999999999\n",
    ):
        path.write_text(contents, encoding="utf-8")
        with pytest.raises(ValueError):
            runner._parse_ids_file(str(path))


def test_batch_helper_uses_exact_preview_hash_and_reports_review_needed(
    monkeypatch, tmp_path
):
    ids = tmp_path / "ids.txt"
    ids.write_text("10100003\n", encoding="utf-8")
    request = tmp_path / "request.json"
    request.write_text(
        json.dumps(
            {
                "recipe_id": "cq_shacl",
                "branch": "main",
                "document_ids": ["10100003"],
                "intent": "Model the source",
                "selection": {"provider": "test", "model": "test"},
            }
        ),
        encoding="utf-8",
    )
    report = tmp_path / "report.json"
    calls = []

    class Client:
        def __init__(self, **kwargs):
            assert kwargs["login"] == "alice"

        def request(self, method, url, *, body=None):
            calls.append((method, url, body))
            if url.endswith("/capabilities"):
                return {"max_batch_documents": 10}
            if url.endswith("/preview"):
                assert body["recipe_id"] == "cq_shacl"
                return {"prepared_input_sha256": "a" * 64, "items": []}
            assert body["expected_prepared_sha256"] == "a" * 64
            return {
                "items": [
                    {
                        "thread_id": "cohort_000",
                        "status": "needs_review",
                        "pending_stage_review": None,
                    }
                ]
            }

    monkeypatch.setattr(runner, "workflow_client_from_cli", Client)
    monkeypatch.setenv("DMW_PASSWORD", "secret")
    args = runner.build_arg_parser().parse_args(
        [
            "--login",
            "alice",
            "--ids-file",
            str(ids),
            "--request",
            str(request),
            "--batch-id",
            "cohort",
            "--output-file",
            str(report),
        ]
    )
    assert runner.run_batch(args) == 2
    assert [call[1] for call in calls] == [
        "/api/threads/capabilities",
        "/api/thread-batches/preview",
        "/api/thread-batches",
    ]
    saved = json.loads(report.read_text(encoding="utf-8"))
    assert saved["outcome"] == "review_needed"
    assert saved["status"]["items"][0]["thread_id"] == "cohort_000"


def test_batch_outcome_preserves_mixed_terminal_states_and_pending_children():
    assert (
        workflow_outcome(
            {
                "items": [
                    {"status": "accepted"},
                    {"status": "discarded"},
                ]
            }
        )
        == "mixed_terminal"
    )
    assert (
        workflow_outcome(
            {
                "items": [
                    {"status": "accepted"},
                    {"status": "queued"},
                ]
            }
        )
        == "running"
    )
    assert (
        workflow_outcome(
            {
                "items": [
                    {"status": "accepted"},
                    {"status": "needs_review"},
                ]
            }
        )
        == "review_needed"
    )


def test_batch_timeout_is_nonzero_and_keeps_live_child_status(monkeypatch, tmp_path):
    ids = tmp_path / "ids.txt"
    ids.write_text("HYP-001\n", encoding="utf-8")
    request = tmp_path / "request.json"
    request.write_text(
        json.dumps(
            {
                "task": "datamodel",
                "document_ids": ["HYP-001"],
                "intent": "Model",
                "selection": {"provider": "test", "model": "test"},
            }
        ),
        encoding="utf-8",
    )
    report = tmp_path / "report.json"

    class Client:
        def __init__(self, **kwargs):
            pass

        def request(self, method, url, *, body=None):
            if url.endswith("/capabilities"):
                return {"max_batch_documents": 1}
            if url.endswith("/preview"):
                return {"prepared_input_sha256": "a" * 64}
            return {
                "items": [
                    {
                        "thread_id": "cohort_000",
                        "status": "queued",
                        "pending_stage_review": None,
                    }
                ]
            }

    monkeypatch.setattr(runner, "workflow_client_from_cli", Client)
    args = runner.build_arg_parser().parse_args(
        [
            "--login",
            "alice",
            "--ids-file",
            str(ids),
            "--request",
            str(request),
            "--batch-id",
            "cohort",
            "--output-file",
            str(report),
            "--max-wait-seconds",
            "0",
        ]
    )
    assert runner.run_batch(args) == 1
    saved = json.loads(report.read_text(encoding="utf-8"))
    assert saved["outcome"] == "timed_out"
    assert saved["child_outcomes"] == {"cohort_000": "running"}
