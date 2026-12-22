"""How a commit becomes a folder of its files (scripts/gate_runner/snapshot.py): with a real git on
a fictional repository. The snapshot's own contents: test_gate.py."""

from __future__ import annotations

import importlib
import sys
from typing import TYPE_CHECKING, Final

import pytest

from tests.setup.mongo_support import SCRIPTS
from tests.setup.worktree_support import git

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType

DEADLINE_SECONDS: Final = 30
"""Far above the snapshot of two small files; a snapshot that waits for ever ends here."""
# A process of its own, so a snapshot that hangs can be ended. Its `git archive` is the real one
# with 1 MiB of zeros after it, which a tar may end with: more than any pipe holds. Git itself
# ends with up to 10 KiB no reader asks for; whether a pipe holds those is a matter of timing.
SNAPSHOT: Final = """
import subprocess, sys
from pathlib import Path
scripts, repository, snapshot, commit = sys.argv[1:]
sys.path.insert(0, scripts)
from gate_runner import local_run
PADDED = '''
import subprocess, sys
archive = subprocess.run(sys.argv[1:], stdout=subprocess.PIPE, check=True).stdout
sys.stdout.buffer.write(archive + bytes(1 << 20))
'''
start = subprocess.Popen
def padded(argv, **options):
    longer = [sys.executable, "-c", PADDED] if "archive" in argv else []
    return start([*longer, *argv], **options)
subprocess.Popen = padded
local_run.ROOT = Path(repository)
local_run.prepare_snapshot(Path(snapshot), commit)
"""


# Spec: the gate-snapshot-drain brief (22 Dec 2026): the snapshot never waits on a git that waits
# on it, however much of the archive its reader leaves unread.
def test_a_snapshot_ends_when_the_archive_is_longer_than_its_reader_needs(
    shared: Path, tmp_path: Path
) -> None:
    tip = git(shared, "rev-parse", "HEAD").strip()
    snapshot = tmp_path / "gate"
    arguments = [str(SCRIPTS), str(shared), str(snapshot), tip]
    processes = importlib.import_module("process_tree")  # scripts/, as conftest puts it

    child = processes.ProcessTree([sys.executable, "-c", SNAPSHOT, *arguments])
    output, _ = child.communicate(DEADLINE_SECONDS)

    assert child.process.returncode == 0, output.decode()
    assert (snapshot / "notes.txt").read_text(encoding="utf-8") == "fictional\n"
    assert (snapshot / ".gate-head").read_text(encoding="utf-8") == tip


# Spec: the same brief: a real failure of git archive fails the gate with its message.
@pytest.mark.parametrize("gate", ["local_run"], indirect=True)
def test_a_failed_archive_fails_the_gate_with_gits_own_message(
    gate: ModuleType, shared: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gate, "ROOT", shared)

    with pytest.raises(gate.GateError, match=r"git archive no-such-comm failed .*no-such-commit"):
        gate.prepare_snapshot(tmp_path / "gate", "no-such-commit")


# Spec: the same brief: a git archive that does not end says so within a bound, and leaves nothing
# of itself beside the snapshot.
@pytest.mark.parametrize("gate", ["snapshot"], indirect=True)
def test_an_archive_past_its_bound_fails_the_gate_and_says_so(
    gate: ModuleType, shared: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gate, "ARCHIVE_SECONDS", 0)

    with pytest.raises(gate.GateError, match="git archive HEAD did not end within 0 s"):
        gate.commit_files(shared, "HEAD", tmp_path / "out" / "gate")

    assert [path.name for path in (tmp_path / "out").iterdir()] == ["gate"]
