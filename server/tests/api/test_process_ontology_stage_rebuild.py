"""The rebuild of the update test's stored stage (process_ontology_stage.py), run by name only: no
gate runs it by itself (gate_runner/common.py, OPT_IN_EXCLUSIONS).

It has the releases make the stage anew, then the release of 10 Dec answers for both, the new one
and the stored one. The same answers: the stored file stays as it is, and its record is written
anew. Other answers: it fails, says where they differ, and a person decides about the new file.
Either way what to copy lies in the job's results, in check-out/. MongoDB; fictional people."""

from __future__ import annotations

import json
from dataclasses import replace
from typing import TYPE_CHECKING, Final

import pytest

from tests.api.process_ontology_stage import (
    ARCHIVE,
    EMPTIED,
    LEFT_OUT,
    RECORD,
    REPOSITORY,
    STATES,
    Stage,
    built_stage,
    content,
    write_record,
)
from tests.stored_state import StoredState

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue

RESULTS: Final = REPOSITORY / ".local" / "check-out"
"""A gate's results carry this folder (gate_runner/common.py, CHECK_OUTPUTS)."""


@pytest.mark.mongo_integration
@pytest.mark.library_install
def test_a_rebuild_makes_what_the_stored_stage_holds(tmp_path: Path) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    for name in (ARCHIVE, RECORD):  # an earlier run's
        (RESULTS / name).unlink(missing_ok=True)
    build = tmp_path / "build"
    build.mkdir()
    built, archive = built_stage(build), tmp_path / ARCHIVE
    built.state.pack(archive, emptied=EMPTIED, left_out=LEFT_OUT)
    # Compared as it would be committed: unpacked from its file.
    built = replace(built, state=StoredState.unpack(archive, tmp_path / "built"))
    made = content(built, tmp_path / "made")
    stored = _stored(tmp_path / "stored")
    held = None if stored is None else content(stored, tmp_path / "held")

    if stored is not None and held == made:
        write_record(RESULTS, stored, STATES / ARCHIVE)
        return
    archive.rename(RESULTS / ARCHIVE)
    write_record(RESULTS, built, RESULTS / ARCHIVE)
    pytest.fail(
        "The releases made another stage than the stored one; look at the differences before you "
        f"commit the new file:\n{_differences(held, made)}"
    )


def _stored(directory: Path) -> Stage | None:
    """The stored stage, whatever its record says it was built from; None before the first."""
    if not (STATES / ARCHIVE).is_file():
        return None
    record = json.loads((STATES / RECORD).read_bytes())
    state = StoredState.unpack(STATES / ARCHIVE, directory)
    return Stage(state, record["library"], record["project"])


def _differences(held: JsonValue, made: JsonValue, where: str = "") -> str:
    """Where two answers differ, one a line."""
    if held == made:
        return ""
    if isinstance(held, dict) and isinstance(made, dict):
        parts = (
            _differences(held.get(key), made.get(key), f"{where}/{key}")
            for key in sorted(held.keys() | made.keys())
        )
        return "\n".join(part for part in parts if part)
    return f"  {where or 'all of it'}: stored {str(held)[:300]}, made {str(made)[:300]}"
