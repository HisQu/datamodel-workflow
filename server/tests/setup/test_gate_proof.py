"""`just gate --proof`: a package's new tests, laid on the unchanged code as a commit nobody lands,
run as one small fleet job, red only when each named test fails on its own (Johannes, 7 Nov 2026,
through the orchestrator: one proof job per package, no worktree, the ref deleted afterwards; the
fleet-jobs skill's "A proof job instead of a local slot hold"). Fictional repositories only."""

from __future__ import annotations

import contextlib
import importlib
import json
import re
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING

import pytest

from dmw.kernel.json_forms import compact_json_text
from tests.setup.fleet_support import pinned_fictional_gta
from tests.setup.gate_support import FICTIONAL_COMMIT
from tests.setup.worktree_support import git

if TYPE_CHECKING:
    from types import ModuleType

PROOF = importlib.import_module("gate_runner.proof")
JUDGE = importlib.import_module("gate_runner.proof_run")
SETS = importlib.import_module("gate_runner.fleet_set")


def write(tree: Path, name: str, text: str) -> None:
    (tree / name).parent.mkdir(parents=True, exist_ok=True)
    (tree / name).write_text(text, encoding="utf-8")


@pytest.fixture
def package(shared: Path) -> tuple[Path, str, str]:
    """A package branch over origin/v2: a fix in code and two new tests; the base is origin/v2."""
    write(shared, "server/src/code.py", "BROKEN = True\n")
    git(shared, "add", ".")
    git(shared, "commit", "-q", "-m", "base code")
    base = git(shared, "rev-parse", "HEAD").strip()
    git(shared, "update-ref", "refs/remotes/origin/v2", base)
    git(shared, "checkout", "-q", "-b", "package")
    write(shared, "server/src/code.py", "BROKEN = False\n")
    write(shared, "server/tests/test_fix.py", "def test_fix():\n    assert True\n")
    write(shared, "connector/test/fix.test.ts", "it('fixes', () => {})\n")
    git(shared, "add", ".")
    git(shared, "commit", "-q", "-m", "fix and its tests")
    return shared, base, git(shared, "rev-parse", "HEAD").strip()


# Spec: Johannes, 7 Nov 2026: the proof commit is the base plus the test files, from the package's
# HEAD, with `git commit-tree`; nothing else of the package. The same base and tests make the same
# commit, so a rerun re-attaches to its job.
def test_a_proof_commit_is_the_base_with_only_the_named_tests_of_head(
    package: tuple[Path, str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    root, base, tip = package
    items = ("server/tests/test_fix.py::test_fix", "connector/test/fix.test.ts")

    made = []
    for when in ("2026-11-07T10:00:00+01:00", "2026-11-07T12:00:00+01:00"):
        monkeypatch.setenv("GIT_COMMITTER_DATE", when)
        made.append(PROOF.proof_commit(root, base, tip, items))

    assert made[0] == made[1]
    proof = made[0]
    assert git(root, "show", "-s", "--format=%P", proof).split() == [base]
    assert git(root, "show", f"{proof}:server/src/code.py") == "BROKEN = True\n"
    assert (
        git(root, "show", f"{proof}:server/tests/test_fix.py")
        == "def test_fix():\n    assert True\n"
    )
    assert git(root, "show", f"{proof}:connector/test/fix.test.ts") == "it('fixes', () => {})\n"
    # The package's branch and index are untouched.
    assert git(root, "rev-parse", "HEAD").strip() == tip
    assert git(root, "status", "--porcelain") == ""


# Spec: Sol r1 S3 and I5: each proof set has a ref of its own, named by the set, so a proof asked
# anew (`--again`, other bounds) never loses its commit when another set of it ends; the same
# proof asked again names the same ref and re-attaches.
def test_each_proof_set_tracks_a_ref_of_its_own(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FLEET_OWNER", "t3:fictional-builder")
    monkeypatch.setattr(SETS.gta_input, "carrier", lambda _checkout, revision: revision)
    checkout = Path("C:/wt/pkg")
    unit = PROOF.proof_unit(FICTIONAL_COMMIT, ("connector/test/fix.test.ts",))

    def tracked(run: int, again: str = "") -> str:
        bounds = fleet.Deadlines(run_minutes=run, start_minutes=600)
        payload = SETS.gate_set(
            [unit], checkout, bounds, again=again, tracks=PROOF.proof_refs(checkout)
        )
        return str(payload["job"][0]["inputs"][0]["source"]["tracks"])

    first, same, longer, anew = tracked(20), tracked(20), tracked(40), tracked(20, again="7f3a")

    assert first == same
    assert len({first, longer, anew}) == 3
    assert all(ref.startswith("refs/proofs/pkg/") for ref in (first, longer, anew))


# Spec: Sol r1 S6: a proof that can't be submitted (no owner) leaves no ref behind.
def test_a_proof_without_an_owner_makes_no_ref(
    fleet: ModuleType, shared: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("FLEET_OWNER", raising=False)
    monkeypatch.delenv("T3CODE_THREAD_ID", raising=False)
    tip = git(shared, "rev-parse", "HEAD").strip()
    unit = PROOF.proof_unit(tip, ("connector/test/fix.test.ts",))
    bounds = fleet.Deadlines(run_minutes=20, start_minutes=600)

    with pytest.raises(fleet.FleetError, match="owner"):
        SETS.run_set("fleet", [unit], shared, bounds, tracks=PROOF.proof_refs(shared))
    assert git(shared, "for-each-ref", "refs/proofs") == ""


# Spec: Sol r1 S1: a proof's job runs the gate of its base (the proof commit holds the base's
# scripts); a base whose gate differs from the one this checkout runs is refused before anything
# is made, as a gate whose own code is behind origin/v2 is.
@pytest.mark.parametrize("differs", [True, False])
def test_a_proof_on_a_base_with_another_gate_is_refused(
    package: tuple[Path, str, str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    *,
    differs: bool,
) -> None:
    root, base, _tip = package
    cli = importlib.import_module("gate_runner.cli")
    code = "scripts/gate_runner/fictional_runner.py"
    if differs:
        # The package changed the gate: its base runs another.
        write(root, code, "runs the proof\n")
        git(root, "add", code)
        git(root, "commit", "-q", "-m", "the package's gate")
    monkeypatch.setattr(cli, "ROOT", root)
    monkeypatch.setattr(cli, "head", lambda **_: git(root, "rev-parse", "HEAD").strip())
    monkeypatch.setattr(cli, "gate_code", lambda: [code])
    monkeypatch.setattr(cli.fleet, "fleet_cli", lambda: "fleet")
    monkeypatch.setenv("FLEET_OWNER", "t3:fictional-builder")
    monkeypatch.setattr(SETS.gta_input, "carrier", lambda _checkout, revision: revision)

    returned = cli.main(["--proof", "server/tests/test_fix.py", "--dry-run", "--at", base])

    printed = capsys.readouterr()
    if differs:
        assert returned == 1
        assert f"differs from this checkout's: {code}" in printed.err
        assert git(root, "for-each-ref", "refs/proofs") == ""
    else:
        assert returned == 0
        assert '"tracks": "refs/proofs/' in printed.out


# Spec: a proof names the package's tests by their paths from the repository root: the server's
# test tree, the connector's, and the web app's test files (vitest's include); never production
# code, which would no longer be the unchanged code (Sol r1 S5); anything else is refused before a
# commit.
@pytest.mark.parametrize(
    "path",
    [
        "server/src/code.py",
        "scripts/gate.py",
        "../outside/test_x.py",
        "/abs/test_x.py",
        "server/tests/../src/code.py",
        "server/tests/notes.txt",
        "connector/src/runner.ts",
        "frontend/src/App.tsx",
        "",
    ],
)
def test_a_proof_names_only_test_paths(path: str) -> None:
    with pytest.raises(PROOF.GateError, match="--proof"):
        PROOF.proof_items((path,))


# Spec: Sol r1 S5 and attack 12: a proof names files, never a folder, whose other files (a fix
# beside the tests) would join the unchanged code.
def test_a_proof_names_files_not_folders(package: tuple[Path, str, str]) -> None:
    root, base, tip = package

    with pytest.raises(PROOF.GateError, match="not a file"):
        PROOF.proof_commit(root, base, tip, ("server/tests",))


def test_proof_items_are_posix_and_keep_their_test_names() -> None:
    items = PROOF.proof_items(("server\\tests\\test_fix.py::test_fix", "frontend/src/a.test.ts"))

    assert items == ("server/tests/test_fix.py::test_fix", "frontend/src/a.test.ts")


# Spec: the brief (c): one small job, its ask the lane's own; server tests may need the database,
# so their proof runs beside a declared MongoDB stack; a proof of the connector's or the web app's
# tests alone asks no Docker.
@pytest.mark.parametrize(
    ("items", "lane", "kind"),
    [
        (("server/tests/test_fix.py", "connector/test/fix.test.ts"), "proof-db", "dmw.gate-db"),
        (("connector/test/fix.test.ts", "frontend/src/a.test.ts"), "proof", "dmw.gate"),
    ],
)
def test_a_proof_is_one_job_whose_lane_its_tests_choose(
    fleet: ModuleType, items: tuple[str, ...], lane: str, kind: str
) -> None:
    unit = PROOF.proof_unit(FICTIONAL_COMMIT, items)

    spec = fleet.job(unit, Path("C:/wt/pkg"), tracks="refs/proofs/pkg/0123")

    assert (unit.lane, unit.tests, spec["kind"]) == (lane, items, kind)
    assert spec["inputs"][0]["source"]["tracks"] == "refs/proofs/pkg/0123"


# pytest's JUnit shapes: a failure in the test body, a pass, a skip, a collection error (no
# classname, the module as its name) and a setup error.
PYTEST_REPORT = """<?xml version="1.0" encoding="utf-8"?><testsuites><testsuite name="pytest">
<testcase classname="tests.test_fix" name="test_fix">
  <failure message="assert False">tb</failure></testcase>
<testcase classname="tests.test_fix" name="test_other[1]">
  <failure message="AssertionError: 2">tb</failure></testcase>
<testcase classname="tests.test_passes" name="test_old" />
<testcase classname="tests.test_skips" name="test_db">
  <skipped message="needs MongoDB" /></testcase>
<testcase classname="" name="tests.test_broken">
  <error message="collection failure">ImportError</error></testcase>
<testcase classname="tests.test_setup.TestCase" name="test_a">
  <error message="fixture boom">tb</error></testcase>
</testsuite></testsuites>"""

# vitest 5's JUnit shapes: a test named by its suites, and a file that failed to load, written as
# a failure named after the file itself.
VITEST_REPORT = """<?xml version="1.0" encoding="UTF-8" ?><testsuites>
<testsuite name="test/fix.test.ts">
  <testcase classname="test/fix.test.ts" name="runner &gt; fixes">
    <failure message="expected 1 to be 2" type="AssertionError">tb</failure></testcase>
</testsuite>
<testsuite name="test/broken.test.ts">
  <testcase classname="test/broken.test.ts" name="test/broken.test.ts">
    <failure message="Cannot find module './new'" type="Error">tb</failure></testcase>
</testsuite>
</testsuites>"""


@pytest.fixture
def reports(tmp_path: Path) -> Path:
    write(tmp_path, f"server/{JUDGE.OUTCOME_REPORT}", PYTEST_REPORT)
    write(tmp_path, f"connector/{JUDGE.VITEST_REPORT}", VITEST_REPORT)
    return tmp_path


# Spec: the brief (c) and Johannes, 7 Nov 2026: each test is expected to fail with its own message,
# not a build error. Red only when every named test was found, ran and failed; a pass, a skip, an
# error (collection, import, setup, a vitest file that failed to load) or nothing found is not red.
@pytest.mark.parametrize(
    ("item", "red", "why"),
    [
        ("server/tests/test_fix.py", True, "2 failed"),
        ("server/tests/test_fix.py::test_other", True, "1 failed"),
        ("server/tests/test_passes.py", False, "passed on the base"),
        ("server/tests/test_skips.py", False, "skipped"),
        ("server/tests/test_broken.py", False, "collection failure"),
        ("server/tests/test_setup.py::TestCase::test_a", False, "fixture boom"),
        ("server/tests/test_missing.py", False, "no test"),
        ("connector/test/fix.test.ts", True, "1 failed"),
        ("connector/test/fix.test.ts::fixes", True, "1 failed"),
        ("connector/test/fix.test.ts::other", False, "no test"),
        ("connector/test/broken.test.ts", False, "Cannot find module"),
    ],
)
def test_a_proof_is_red_only_when_each_named_test_fails_on_its_own(
    reports: Path, item: str, *, red: bool, why: str
) -> None:
    (outcome,) = JUDGE.judged((item,), reports)

    assert (outcome.item, outcome.red) == (item, red)
    assert why in outcome.why


# Spec: Sol r1 S4 and attack 18: vitest writes errors no test owns as a suite of their own; they
# make each named test of that package not red, whatever its own outcome.
def test_vitest_errors_no_test_owns_are_never_red(reports: Path) -> None:
    unhandled = VITEST_REPORT.replace(
        "</testsuites>",
        '<testsuite name="vitest unhandled errors"><testcase classname="" name="Unhandled">'
        '<failure message="unhandled rejection: boom" type="Error">tb</failure></testcase>'
        "</testsuite></testsuites>",
    )
    write(reports, f"connector/{JUDGE.VITEST_REPORT}", unhandled)

    (outcome,) = JUDGE.judged(("connector/test/fix.test.ts",), reports)

    assert not outcome.red
    assert "unhandled rejection" in outcome.why


# Spec: Sol r1 S7 and r2: vitest runs exactly the tests a proof names, so no other test can spend
# its time: a file named whole runs whole; a file whose tests are named runs only those, each by
# its whole name (its suites joined by " > ", vitest 5's fullTestName), so `::fixes` never runs
# `fixes slowly`. Each run writes a report of its own.
def test_vitest_runs_exactly_the_named_tests() -> None:
    items = (
        "connector/test/a.test.ts::fixes",
        "connector/test/a.test.ts::x (y)",
        "connector/test/b.test.ts",
        "frontend/src/c.test.ts::other package",
    )

    whole, named = JUDGE.vitest_runs("npm", items, "connector")

    assert "-t" not in whole
    assert whole[-1] == "test/b.test.ts"
    assert named[-1] == "test/a.test.ts"
    pattern = named[named.index("-t") + 1]
    for name, runs in [
        ("suite > fixes", True),
        ("fixes", True),
        ("suite > x (y)", True),
        ("suite > fixes slowly", False),
        ("suite > prefixes", False),
    ]:
        assert bool(re.search(pattern, name)) is runs, name
    reports = {part for run in (whole, named) for part in run if part.startswith("--outputFile")}
    assert len(reports) == 2


def test_a_missing_report_is_never_red(tmp_path: Path) -> None:
    (outcome,) = JUDGE.judged(("frontend/src/a.test.ts",), tmp_path)

    assert not outcome.red
    assert "no test" in outcome.why


def completed(code: int, stdout: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess([], code, stdout, "")


# Spec: Johannes, 7 Nov 2026: the proof ref is deleted afterwards, once its job has ended; a waiter
# that stops before the end keeps it, so the same proof again re-attaches to the job. While the
# job may be staged, the ref holds the commit it checks out: the proof's carrier with the GTA it
# pins (F150, test_gate_gta_input.py).
@pytest.mark.parametrize("ends", [True, False])
def test_the_proof_ref_goes_once_its_job_has_ended(
    fleet: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    *,
    ends: bool,
) -> None:
    gta = pinned_fictional_gta(shared, tmp_path, monkeypatch)
    tip = git(shared, "rev-parse", "HEAD").strip()
    ref = f"refs/proofs/{shared.name}/fictional"
    git(shared, "update-ref", ref, tip)
    monkeypatch.setenv("FLEET_OWNER", "t3:fictional-builder")
    staged: list[list[str]] = []

    def capture(argv: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        if argv[1] == "submit":
            (job,) = json.loads(Path(argv[2]).read_text(encoding="utf-8"))["job"]
            held = git(shared, "rev-parse", ref).strip()
            staged.append([job["inputs"][0]["source"]["rev"], held, *parents(shared, held)])
            payload = compact_json_text_of(Path(argv[2]))
            return completed(0, payload)
        return completed(0, "[]")

    def wait(_cli: str, target: str, _deadline: float) -> dict[str, str]:
        if not ends:
            message = f"fleet job {target} did not end before the deadline."
            raise fleet.FleetError(message)
        return {"id": target, "state": "done", "note": "", "results": ""}

    monkeypatch.setattr(fleet, "capture", capture)
    monkeypatch.setattr(fleet, "wait", wait)
    monkeypatch.setattr(fleet, "report", lambda _job, _ended: 0)
    unit = PROOF.proof_unit(tip, ("connector/test/fix.test.ts",))
    deadlines = fleet.Deadlines(run_minutes=20, start_minutes=600)

    code = SETS.run_set("fleet", [unit], shared, deadlines, tracks=ref)

    assert code == (0 if ends else 1)
    ((checked_out, held, *its_parents),) = staged
    assert checked_out == held
    assert its_parents == [tip, gta]
    kept = subprocess.run(  # noqa: S603 - fixed git argv on a fictional repository
        ["git", "-C", str(shared), "rev-parse", "--verify", "--quiet", ref],  # noqa: S607
        capture_output=True,
        check=False,
    )
    assert (kept.returncode == 0) is not ends


def parents(repository: Path, commit: str) -> list[str]:
    return git(repository, "rev-list", "--parents", "-n", "1", commit).split()[1:]


def compact_json_text_of(path: Path) -> str:
    """The fleet's answer to a set file: its set and its members, as submitted."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    members = [job["id"] for job in payload["job"]]
    return compact_json_text({"set": payload["set"]["id"], "members": members, "replayed": False})


# Spec: a proof runs only what it names: it takes no --tests, --stages or --purpose, and is refused
# before the fleet is asked anything.
@pytest.mark.parametrize(
    "extra",
    [["--tests", "tests/api"], ["--stages", "tray"], ["--purpose", "build"]],
)
def test_a_proof_runs_alone(
    fleet: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    extra: list[str],
) -> None:
    cli = importlib.import_module("gate_runner.cli")
    monkeypatch.setattr(fleet, "fleet_cli", lambda: pytest.fail("must not access fleet"))
    monkeypatch.setattr(cli, "head", lambda **_: pytest.fail("must not read HEAD"))

    assert cli.main(["--proof", "server/tests/test_fix.py", *extra]) == 1
    assert "--proof" in capsys.readouterr().err


# Spec: the gate-tool-lanes brief (18 Nov 2026): `--proof` given twice takes every value; it kept
# only the last, silently.
def test_every_proof_given_counts() -> None:
    cli = importlib.import_module("gate_runner.cli")
    named = ["--proof", "server/tests/a.py", "--proof", "server/tests/b.py", "server/tests/c.py"]

    assert cli.parser().parse_args(named).proof == [
        "server/tests/a.py",
        "server/tests/b.py",
        "server/tests/c.py",
    ]


# Spec: the brief (18 Nov 2026): a server test file named whole proves the tests its HEAD adds or
# changes, not those already on the base, which pass there (dmw-gate-proof-db-6c309828: five new
# tests red, an older one passed, the verdict "failed"). A file the base lacks stays whole; one
# whose tests are all on the base as they are is refused, before any commit is made.
def test_a_file_named_whole_proves_the_tests_it_adds_or_changes(shared: Path) -> None:
    area = "server/tests/test_area.py"
    write(shared, area, "def test_old():\n    assert True\n\n\ndef test_changed():\n    assert 1\n")
    git(shared, "add", ".")
    git(shared, "commit", "-q", "-m", "base tests")
    base = git(shared, "rev-parse", "HEAD").strip()
    changed = (
        "def test_changed():\n    assert 2\n\n\nclass TestNew:\n    async def test_new(self):\n"
    )
    write(shared, area, f"def test_old():\n    assert (True)\n\n\n{changed}        assert False\n")
    write(shared, "server/tests/test_fresh.py", "def test_fresh():\n    assert False\n")
    git(shared, "add", ".")
    git(shared, "commit", "-q", "-m", "new tests")
    tip = git(shared, "rev-parse", "HEAD").strip()
    named = (area, "server/tests/test_fresh.py", "connector/test/fix.test.ts")

    assert PROOF.new_server_tests(shared, base, tip, named) == (
        f"{area}::test_changed",
        f"{area}::TestNew::test_new",
        "server/tests/test_fresh.py",
        "connector/test/fix.test.ts",
    )
    with pytest.raises(PROOF.GateError, match="all on the base"):
        PROOF.new_server_tests(shared, base, base, (area,))


# Spec: the brief (18 Nov 2026): a proof that names a server test reading TypeScript through the
# web app's compiler (plan.WEB_PACKAGE_TESTS) installs the web app's packages first, as the server
# lanes do, and runs no vitest for it.
@pytest.mark.parametrize(
    "item",
    ["server/tests/setup/test_test_waits.py", "server/tests/setup/test_test_waits.py::test_a"],
)
def test_a_proof_of_a_typescript_reading_test_installs_the_web_packages(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, item: str
) -> None:
    installed: list[list[str]] = []
    monkeypatch.setattr(
        JUDGE, "install_node_packages", lambda _at, _phase, packages: installed.append(packages)
    )
    monkeypatch.setattr(JUDGE, "vitest", lambda *_: pytest.fail("no web test is named"))
    monkeypatch.setattr(JUDGE, "server_tests", lambda *_: None)
    monkeypatch.setattr(
        JUDGE, "judged", lambda items, _at: [JUDGE.ItemOutcome(i, red=True, why="") for i in items]
    )
    phases = SimpleNamespace(phase=lambda _name: contextlib.nullcontext())

    JUDGE.body(tmp_path, phases, unit=PROOF.proof_unit(FICTIONAL_COMMIT, (item,)), gate_run=None)

    assert installed == [["frontend"]]
