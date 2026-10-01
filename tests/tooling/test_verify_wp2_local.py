"""Verification contracts for exact source files and local corpus views."""

from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from scripts import verify_wp2_local


class Response:
    def __init__(self, payload: dict[str, Any], status_code: int = 200) -> None:
        self.payload = payload
        self.status_code = status_code

    def json(self) -> dict[str, Any]:
        return self.payload


class ScenarioSession:
    def __init__(self, responses: dict[tuple[str, str | None], Response]) -> None:
        self.responses = responses

    def request(self, method: str, url: str, *, params=None, **_kwargs) -> Response:
        assert method == "GET"
        path = url.removeprefix(verify_wp2_local.API)
        kind = params.get("regest_type") if params else None
        try:
            return self.responses[(path, kind)]
        except KeyError as error:
            raise AssertionError(
                f"Unexpected verifier route: {path}, {kind}"
            ) from error


def _raw_source_responses() -> dict[tuple[str, str | None], Response]:
    return {
        ("/api/regests/random", None): Response(
            {
                "success": True,
                "id": "10300001",
                "type": "raw",
                "total_regests": 1,
                "data": {"full_text": "Source text."},
            }
        ),
        ("/api/regests/metadata", "raw"): Response(
            {
                "total": 1,
                "items": [{"id": "10300001", "version": None}],
            }
        ),
        ("/api/regests/metadata", "annotated"): Response({"total": 0, "items": []}),
        ("/api/regests/metadata", "ontology"): Response({"total": 0, "items": []}),
        ("/api/regest/10300001", "raw"): Response(
            {
                "success": True,
                "type": "raw",
                "data": {"id": "10300001", "full_text": "Source text."},
            }
        ),
    }


@pytest.fixture
def source_payload() -> dict[str, Any]:
    files = {}
    for name, directory in (("ttl_raw", "raw"), ("ttl_processed", "processed")):
        content = f"# {directory}: M\u00fcnchen \U0001f4dc\r\n"
        files[name] = {
            "path": f"files/{directory}/rg_ontology.ttl",
            "content": content,
            "ttl_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
        }
    payload = {
        "success": True,
        "files": files,
        "ontology_ref": {"ttl_sha256": files["ttl_processed"]["ttl_sha256"]},
    }
    assert verify_wp2_local.source_hashes(payload) == {
        name: file["ttl_sha256"] for name, file in files.items()
    }
    return payload


def test_source_verification_accepts_exact_utf8_hashes_without_mutation(source_payload):
    before = deepcopy(source_payload)
    assert verify_wp2_local.source_hashes(source_payload) == {
        "ttl_raw": "e6cf903bcd4cb6cc562db53230a7295cb97084521bd6f9d91990752644fecb98",
        "ttl_processed": "e69a4a0390c7132aac4369e2401b429940445794b959dfa633973015722f4d81",
    }
    assert source_payload == before


@pytest.mark.parametrize("missing", ["ttl_raw", "ttl_processed"])
def test_source_verification_rejects_missing_files_without_mutation(
    source_payload, missing
):
    source_payload["files"][missing] = None
    before = deepcopy(source_payload)
    with pytest.raises(RuntimeError):
        verify_wp2_local.source_hashes(source_payload)
    assert source_payload == before


def test_source_verification_rejects_changed_utf8_content(source_payload):
    source_payload["files"]["ttl_processed"]["content"] += "\u0301"
    with pytest.raises(RuntimeError):
        verify_wp2_local.source_hashes(source_payload)


def test_source_verification_rejects_mismatched_ontology_identity(source_payload):
    source_payload["ontology_ref"]["ttl_sha256"] = "0" * 64
    with pytest.raises(RuntimeError):
        verify_wp2_local.source_hashes(source_payload)


def _seed_manifest(path: Path, source_ids: list[str]) -> None:
    path.write_text(json.dumps({"imported_regest_ids": source_ids}), encoding="utf-8")


def test_corpus_verification_requires_raw_fixture_and_accepts_empty_result_filters(
    monkeypatch, tmp_path
):
    monkeypatch.setattr(verify_wp2_local, "RUNTIME", tmp_path)
    _seed_manifest(tmp_path / "seed-report.json", ["10300001"])

    report = verify_wp2_local.verify_corpus(ScenarioSession(_raw_source_responses()))
    assert report == {
        "seeded": True,
        "regests": 1,
        "filter_counts": {"raw": 1, "annotated": 0, "ontology": 0},
        "examples": {"raw": {"id": "10300001", "version": None}},
    }


def test_corpus_verification_opens_current_annotation_and_ontology_results(
    monkeypatch, tmp_path
):
    monkeypatch.setattr(verify_wp2_local, "RUNTIME", tmp_path)
    _seed_manifest(tmp_path / "seed-report.json", ["10300001"])
    responses = _raw_source_responses()
    responses.update(
        {
            ("/api/regests/metadata", "annotated"): Response(
                {
                    "total": 1,
                    "items": [{"id": "10300001", "version": "2.0"}],
                }
            ),
            ("/api/regests/metadata", "ontology"): Response(
                {
                    "total": 1,
                    "items": [{"id": "10300001", "version": "1.0"}],
                }
            ),
            ("/api/regest/10300001/2.0", "annotated"): Response(
                {
                    "success": True,
                    "type": "annotated",
                    "data": {"full_text": "Annotated."},
                }
            ),
            ("/api/regest/10300001/1.0", "ontology"): Response(
                {
                    "success": True,
                    "type": "ontology",
                    "data": {
                        "full_text": "Ontology source.",
                        "ontology": {"tbox": "<ontology>"},
                    },
                }
            ),
        }
    )

    report = verify_wp2_local.verify_corpus(ScenarioSession(responses))
    assert report["filter_counts"] == {"raw": 1, "annotated": 1, "ontology": 1}
    assert report["examples"] == {
        "raw": {"id": "10300001", "version": None},
        "annotated": {"id": "10300001", "version": "2.0"},
        "ontology": {"id": "10300001", "version": "1.0"},
    }


def test_corpus_verification_fails_when_seeded_source_cannot_be_opened(
    monkeypatch, tmp_path
):
    monkeypatch.setattr(verify_wp2_local, "RUNTIME", tmp_path)
    _seed_manifest(tmp_path / "seed-report.json", ["10300001"])
    responses = _raw_source_responses()
    responses[("/api/regest/10300001", "raw")] = Response(
        {"detail": "Not found"},
        status_code=404,
    )

    with pytest.raises(RuntimeError, match="expected HTTP 200, got 404"):
        verify_wp2_local.verify_corpus(ScenarioSession(responses))


def test_corpus_verification_requires_seed_manifest(monkeypatch, tmp_path):
    monkeypatch.setattr(verify_wp2_local, "RUNTIME", tmp_path)
    with pytest.raises(RuntimeError, match="fixture manifest is missing"):
        verify_wp2_local.verify_corpus(ScenarioSession({}))
