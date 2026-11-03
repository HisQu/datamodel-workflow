"""Spec: the server freezes a source scope and lists a source version, and their digests are
part of the tool input values the Thread records. schema/source-inputs/golden.json holds one of
each, with the digests and the selection: the server's producers make exactly these, so a
stored value's digest never changes under it. Since `tool_runs/2` the connector checks a file
set's files instead, each by its own digest (`test_tool_runs.py`)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Final

from dmw.content.git_host.source_versions import is_selected
from dmw.threads.frozen_scopes.manifests import ManifestBuilder
from dmw.threads.frozen_scopes.versions import SourceTreeEntry, listing_digest

GOLDEN: Final = Path(__file__).resolve().parents[4] / "schema" / "source-inputs" / "golden.json"


def test_the_server_freezes_the_golden_scope_to_its_units_and_digest(tmp_path: Path) -> None:
    scope = json.loads(GOLDEN.read_text(encoding="utf-8"))["scope"]
    builder = ManifestBuilder(tmp_path, maximum_units=100)
    table = builder.table()
    for text in scope["texts"]:
        builder.add(table, text["unit"], text["kind"], text["text"])

    units = [unit.model_dump(mode="json") for unit in builder.units(table)]
    digest, count = builder.publish(table, scope["versions"])

    assert units == scope["units"]
    assert (digest, count) == (scope["scope_digest"], scope["unit_count"])


def test_the_server_lists_the_golden_source_version_to_its_digest_and_selection() -> None:
    version = json.loads(GOLDEN.read_text(encoding="utf-8"))["source_version"]
    entries = [SourceTreeEntry.model_validate(entry) for entry in version["entries"]]

    assert listing_digest(entries) == version["listing_digest"]
    selected = [entry.path for entry in entries if is_selected(entry.path, version["paths"])]
    assert selected == version["selected"]
