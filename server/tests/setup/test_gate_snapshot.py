"""How a commit becomes a folder of its files (scripts/gate_runner/snapshot.py): with a real git on
a fictional repository. The snapshot's own contents: test_gate.py."""

from __future__ import annotations

import importlib
import sys
import time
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

    with pytest.raises(gate.GateError, match=r"no-such-commit` failed .*not a valid object name"):
        gate.prepare_snapshot(tmp_path / "gate", "no-such-commit")


# Spec: the same brief: a git that never ends is stopped within a bound, and the gate says which.
@pytest.mark.parametrize("gate", ["snapshot"], indirect=True)
def test_a_git_that_never_ends_is_stopped_and_named(
    gate: ModuleType, shared: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # `python archive ...` in the repository: a real child that stays, in git's place.
    (shared / "archive").write_text(f"import time\ntime.sleep({DEADLINE_SECONDS})\n", "utf-8")
    monkeypatch.setattr(gate, "tool", lambda _name: sys.executable)
    monkeypatch.setattr(gate, "GIT_SECONDS", 1)
    started = time.monotonic()

    with pytest.raises(gate.GateError, match="archive --format=tar HEAD` did not end within 1 s"):
        gate.commit_files(shared, "HEAD", tmp_path / "gate")

    assert time.monotonic() - started < DEADLINE_SECONDS / 2, "it waited for the child's own end"


# Spec: review round 1 (22 Dec 2026): the folder beside a snapshot is shared, so a snapshot
# neither replaces nor removes a file there, and its archive doesn't stay among the files.
@pytest.mark.parametrize("gate", ["snapshot"], indirect=True)
def test_a_snapshot_touches_nothing_beside_its_folder(
    gate: ModuleType, shared: Path, tmp_path: Path
) -> None:
    beside = tmp_path / "out"
    beside.mkdir()
    (beside / "gate.tar").write_text("someone's own", encoding="utf-8")

    files = gate.commit_files(shared, "HEAD", beside / "gate")

    assert (beside / "gate.tar").read_text(encoding="utf-8") == "someone's own"
    assert sorted(path.name for path in beside.iterdir()) == ["gate", "gate.tar"]
    assert sorted(path.name for path in files.iterdir()) == [".gitignore", "notes.txt"]
