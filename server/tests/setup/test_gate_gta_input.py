"""The pinned GTA a gate's fleet job gets (scripts/gate_runner/gta_input.py): carried in the one
commit the job checks out, its one git input (the fleet's F150, 8 Nov 2026), and served inside the
job from the host's shared repository the fleet pushed that commit into. Fictional repositories
only; no fleet job."""

from __future__ import annotations

import importlib
import os
import subprocess
from pathlib import Path

import pytest

from tests.setup.fleet_support import OWNER, fictional_gta, pin_gta, pinned_fictional_gta
from tests.setup.gate_support import FICTIONAL_COMMIT, gate_unit
from tests.setup.worktree_support import commit, git

GTA_INPUT = importlib.import_module("gate_runner.gta_input")
CARRIER = "c" * 40


# Spec: F150 and Sol r1/r2 on slice 1 (31 Oct 2026): the commit a fleet job checks out has the
# gated commit's tree, the gated commit as its first parent and the GTA that commit pins as its
# second, fetched from the repository that pin names, not from this checkout's; the same commit on
# every run, so a rerun asks the fleet the same set; the gate's repository, which package worktrees
# share, gains GTA's objects and no ref or FETCH_HEAD.
def test_the_checkout_carries_the_gta_the_gated_commit_pins(
    shared: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    source, mirror = tmp_path / "gta-source", tmp_path / "gta.git"
    pinned, later = fictional_gta(source, count=2)
    pin_gta(shared, pinned, "HisQu/GTA-committed")
    gated = git(shared, "rev-parse", "HEAD").strip()
    pin_gta(shared, later, "HisQu/GTA-later")
    monkeypatch.setattr(GTA_INPUT, "MIRROR", mirror)
    fetched_from: list[str] = []
    capture = GTA_INPUT.capture

    def answered(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        # The mirror's fetch from GitHub, answered by the fictional GTA repository instead.
        if argv[1:4] == ["-C", str(mirror), "fetch"]:
            fetched_from.append(argv[5])
            argv = [*argv[:5], str(source), *argv[6:]]
        answer: subprocess.CompletedProcess[str] = capture(argv, **kwargs)
        return answer

    monkeypatch.setattr(GTA_INPUT, "capture", answered)
    refs = git(shared, "for-each-ref")

    carried = GTA_INPUT.carrier(shared, gated)

    assert git(shared, "rev-parse", f"{carried}^1", f"{carried}^2").split() == [gated, pinned]
    tree = git(shared, "rev-parse", f"{gated}^{{tree}}")
    assert git(shared, "rev-parse", f"{carried}^{{tree}}") == tree
    assert git(shared, "show", f"{carried}^2:gta.txt") == "fictional GTA 0\n"
    assert fetched_from == ["git@example.invalid:HisQu/GTA-committed.git"]
    assert GTA_INPUT.carrier(shared, gated) == carried
    assert git(shared, "for-each-ref") == refs
    assert not (shared / git(shared, "rev-parse", "--git-path", "FETCH_HEAD").strip()).exists()


# Spec: F150: a set's jobs take one git input each, all the same commit: the carrier of the commit
# they gate when a lane serves GTA, else that commit, with no GTA fetched (a tray-only gate).
def test_a_set_checks_out_one_commit_a_carrier_only_where_a_lane_serves_gta(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fleet = importlib.import_module("gate_runner.fleet")
    sets = importlib.import_module("gate_runner.fleet_set")
    monkeypatch.setenv("FLEET_OWNER", OWNER)
    asked: list[str] = []

    def carrier(_checkout: Path, revision: str) -> str:
        asked.append(revision)
        return CARRIER

    monkeypatch.setattr(GTA_INPUT, "carrier", carrier)
    checkout = Path("C:/wt/pkg")
    bounds = fleet.Deadlines(run_minutes=40, start_minutes=600)

    payload = sets.gate_set([gate_unit("static"), gate_unit("tray")], checkout, bounds)

    source = {"git": "C:/wt/pkg", "rev": CARRIER, "tracks": fleet.GATE_REF}
    one_input = [{"name": "checkout", "source": source}]
    assert [job["inputs"] for job in payload["job"]] == [one_input, one_input]
    assert asked == [FICTIONAL_COMMIT]
    assert sets.shipped_commit([gate_unit("tray")], checkout) == FICTIONAL_COMMIT
    assert asked == [FICTIONAL_COMMIT]


@pytest.fixture
def host(shared: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> tuple[Path, str, str]:
    """A fleet host's layout after it staged a gate's carrier: its shared bare repository, into
    which the fleet pushed the carrier (`git push <sha>:refs/heads/fleet/<sha>`, fleet-hosts
    copy.rs), and the job's checkout, a worktree of it at the carrier. The checkout, the gated
    commit and the GTA it pins."""
    pinned = pinned_fictional_gta(shared, tmp_path, monkeypatch)
    gated = git(shared, "rev-parse", "HEAD").strip()
    carried = GTA_INPUT.carrier(shared, gated)
    repository, checkout = tmp_path / "host" / "repo.git", tmp_path / "host" / "jobs" / "checkout"
    git(tmp_path, "init", "--quiet", "--bare", str(repository))
    push = ["-c", "core.hooksPath=/dev/null", "push", "--quiet", str(repository)]
    git(shared, *push, f"{carried}:refs/heads/fleet/{carried}")
    git(repository, "worktree", "add", "--quiet", "--detach", str(checkout), carried)
    monkeypatch.delenv("GIT_SSH_COMMAND", raising=False)
    return checkout, gated, pinned


def ls_remote(url: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - fixed git argv, served by the job's own script
        ["git", "ls-remote", url],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
        env=os.environ.copy(),
    )


# Spec: the gate's fleet jobs on hosts without GitHub (31 Oct 2026), and F150: inside the job, git's
# SSH requests for GTA get the commit the gated commit pins alone, from the host's shared
# repository, which holds it only because the carrier brought it; any other repository is refused;
# the job's log names its checkout, the gated commit and the GTA served.
def test_a_job_serves_the_pinned_gta_alone_from_its_carrier(
    host: tuple[Path, str, str], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    checkout, gated, pinned = host
    (tmp_path / "job").mkdir()

    GTA_INPUT.serve_from_checkout(checkout, tmp_path / "job", gated)

    served = ls_remote("ssh://git@example.invalid/HisQu/GTA.git")
    assert served.stdout.split() == [pinned, "HEAD", pinned, "refs/heads/pinned"]
    other = ls_remote("ssh://git@example.invalid/HisQu/Other.git")
    assert other.returncode != 0
    assert "only HisQu/GTA.git is served" in other.stderr
    log = capsys.readouterr().out
    assert f"the tree of {gated[:9]}, the commit it gates, carrying {pinned[:9]}" in log
    assert f"GTA {pinned[:9]}, which {gated[:9]} pins, served" in log


# Spec: F150's identity: the gate runs from the job's checkout, so a job whose checkout lacks the
# tree of the commit it gates is refused before anything is served.
def test_a_checkout_without_the_gated_tree_serves_nothing(
    host: tuple[Path, str, str], tmp_path: Path
) -> None:
    checkout, gated, _pinned = host
    git(checkout, "config", "user.email", "ada@example.org")
    git(checkout, "config", "user.name", "Ada Fictional")
    commit(checkout, "notes.txt", "another tree\n")
    job = tmp_path / "job"
    job.mkdir()

    with pytest.raises(GTA_INPUT.GateError, match=f"does not hold the tree of {gated[:9]}"):
        GTA_INPUT.serve_from_checkout(checkout, job, gated)

    assert list(job.iterdir()) == []
    assert "GIT_SSH_COMMAND" not in os.environ
