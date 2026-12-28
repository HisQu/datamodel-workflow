"""The rebuild of the update test's stored stage (process_ontology_stage.py), run by name only: no
gate runs it by itself (gate_runner/common.py, OPT_IN_EXCLUSIONS).

It has the releases make the stage anew, then the release of 10 Dec answers for both, the new one
and the stored one. The same answers: the stored file stays as it is, and its record is written
anew. Other answers: it fails, says where they differ, and a person decides about the new file.
Either way what to copy lies in the job's results, in check-out/. MongoDB; fictional people."""

from __future__ import annotations

from dataclasses import replace
from itertools import count
from typing import TYPE_CHECKING, Final

import pytest

from tests.api.process_ontology_stage import (
    ARCHIVE,
    EMPTIED,
    LEFT_OUT,
    RECORD,
    REPOSITORY,
    built_stage,
    content,
    settle,
)
from tests.stored_state import StoredState

if TYPE_CHECKING:
    from pathlib import Path

RESULTS: Final = REPOSITORY / ".local" / "check-out"
"""A gate's results carry this folder (gate_runner/common.py, CHECK_OUTPUTS)."""


@pytest.mark.mongo_integration
@pytest.mark.library_install
def test_a_rebuild_makes_what_the_stored_stage_holds(tmp_path: Path) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    for name in (ARCHIVE, RECORD):  # an earlier run's
        (RESULTS / name).unlink(missing_ok=True)
    build, archive = tmp_path / "build", tmp_path / ARCHIVE
    build.mkdir()
    built = built_stage(build)
    built.state.pack(archive, emptied=EMPTIED, left_out=LEFT_OUT)
    # Compared as it would be committed: unpacked from its file.
    built = replace(built, state=StoredState.unpack(archive, tmp_path / "built"))
    folders = (tmp_path / f"asked-{number}" for number in count())

    settle(built, archive, RESULTS, lambda stage: content(stage, next(folders)))
