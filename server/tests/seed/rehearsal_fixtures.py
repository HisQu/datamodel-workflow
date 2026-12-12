"""Fixture copies for the DMW process ontology self-improvement rehearsal tests."""

from __future__ import annotations

import hashlib
import json
import shutil
from typing import TYPE_CHECKING

from dmw.kernel.json_forms import readable_json_bytes
from tests.api.library_extraction import LIBRARY
from tests.seed.test_dmw_process_ontology_pins import (
    DMW_REPOSITORY,
    PINS_FILE,
    PROCESS_DRAFT,
    TERMS_DRAFT,
)
from tests.seed.test_dmw_process_ontology_seed import DEVELOPMENT_SEED

if TYPE_CHECKING:
    from pathlib import Path


def _blob_sha1(data: bytes) -> str:
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()  # noqa: S324


def current_library_copy(tmp_path: Path) -> Path:
    """Copy shipped DMW library without its 91-commit history replay (same 142 current items)."""
    copy = tmp_path / "library"
    shutil.copytree(LIBRARY / "items", copy / "items")
    paths = sorted((copy / "items").rglob("*.json"))
    rewrites: dict[str, str] = {}
    for path in paths:
        old = path.read_bytes().replace(b"\r\n", b"\n")
        item = json.loads(old)
        if isinstance(item, dict) and item.get("derived_from"):
            item["derived_from"] = None
            new = readable_json_bytes(item)
            path.write_bytes(new)
            rewrites[_blob_sha1(old)] = _blob_sha1(new)
    while rewrites:
        next_rewrites: dict[str, str] = {}
        for path in paths:
            old = path.read_bytes().replace(b"\r\n", b"\n")
            updated = old.decode("utf-8")
            for old_sha, new_sha in rewrites.items():
                updated = updated.replace(old_sha, new_sha)
            if updated.encode("utf-8") != old:
                new = readable_json_bytes(json.loads(updated))
                path.write_bytes(new)
                next_rewrites[_blob_sha1(old)] = _blob_sha1(new)
        rewrites = next_rewrites
    seed_data = json.loads((LIBRARY / "seed.json").read_bytes())
    seed_data.pop("history", None)
    seed_data.pop("retired", None)
    (copy / "seed.json").write_bytes(readable_json_bytes(seed_data))
    return copy


def seed_with_upstream(
    tmp_path: Path, repo: str, commit: str, prior_process: bytes, prior_terms: bytes
) -> Path:
    """Copy `seed/dmw-process-ontology` pointing its DMW pins at a local Git upstream."""
    copy = tmp_path / "seed" / DEVELOPMENT_SEED.name
    shutil.copytree(DEVELOPMENT_SEED, copy)
    pins_path = copy / PINS_FILE
    data = json.loads(pins_path.read_bytes())
    hashes = {
        PROCESS_DRAFT: hashlib.sha256(prior_process.replace(b"\r\n", b"\n")).hexdigest(),
        TERMS_DRAFT: hashlib.sha256(prior_terms.replace(b"\r\n", b"\n")).hexdigest(),
    }
    for entry in data["content"]["modules"]:
        if entry["repository"] == DMW_REPOSITORY:
            entry["repository"], entry["commit"] = repo, commit
            if entry["module"] in hashes:
                entry["sha256"] = hashes[entry["module"]]
    pins_path.write_bytes(readable_json_bytes(data))
    return copy
