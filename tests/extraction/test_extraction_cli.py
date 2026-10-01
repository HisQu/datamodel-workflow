"""The reproducible local preview exercises the shared executor without services."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "scripts/testdata/extraction-preview"
SCRIPT = ROOT / "scripts/preview_extraction.py"


def _run(directory: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            str(directory / "job.json"),
            "--response-file",
            "reply.json",
        ],
        capture_output=True,
        text=True,
        timeout=40,
        check=False,
    )


def test_preview_checks_source_evidence_without_granting_release(
    tmp_path: Path,
) -> None:
    shutil.copytree(FIXTURE, tmp_path, dirs_exist_ok=True)
    valid = _run(tmp_path)
    assert valid.returncode == 0, f"stderr:\n{valid.stderr}\nstdout:\n{valid.stdout}"
    result = json.loads(valid.stdout)
    assert result["authority"] == "draft"
    assert result["release_eligible"] is False
    assert result["provider_called"] is False
    assert result["result"]["report"]["valid"] is True
    assert result["result"]["checker_report"]["shacl"]["status"] == "passed"
    cq = result["result"]["checker_report"]["cqs"][0]
    assert cq["execution"]["status"] == "passed"
    assert cq["comparison"]["status"] == "skipped"
    assert result["result"]["unassessed_cqs"]

    reply_path = tmp_path / "reply.json"
    reply = json.loads(reply_path.read_text(encoding="utf-8"))
    reply["evidence"][0]["quote"] = "An invented source passage."
    reply_path.write_text(json.dumps(reply), encoding="utf-8")
    invalid = _run(tmp_path)
    assert invalid.returncode == 1, (
        f"stderr:\n{invalid.stderr}\nstdout:\n{invalid.stdout}"
    )
    errors = json.loads(invalid.stdout)["result"]["report"]["issues"]
    assert any(item["code"] == "invalid_source_span" for item in errors)


def test_preview_rejects_changed_pinned_bytes(tmp_path: Path) -> None:
    shutil.copytree(FIXTURE, tmp_path, dirs_exist_ok=True)
    (tmp_path / "model.ttl").write_text("", encoding="utf-8")
    rejected = _run(tmp_path)
    assert rejected.returncode == 2, (
        f"stderr:\n{rejected.stderr}\nstdout:\n{rejected.stdout}"
    )
    assert json.loads(rejected.stderr)["code"] == "rdf.input.content_hash_mismatch"
