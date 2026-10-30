"""BV-2: a change's level, its L3 triggers and the stages its paths select, from the code map's
`[risks]` table (design §4.1-§4.3). The rules run on recorded paths and diff lines, since the
static stage checks a `git archive` without history."""

from __future__ import annotations

import importlib
import shutil
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from types import ModuleType

REPOSITORY: Final = Path(__file__).resolve().parents[3]
levels: ModuleType = importlib.import_module("gate_runner.levels")
common: ModuleType = importlib.import_module("gate_runner.common")
RULES = levels.PathRules.read((REPOSITORY / levels.RISKS_FILE).read_text(encoding="utf-8"))


def change(*files: tuple[object, ...]) -> object:
    """A change of these (path, lines[, diff lines]) against the integration tip."""
    return levels.Change("base", "head", tuple(levels.ChangedFile(*file) for file in files))


# Spec: §4.2's witnesses (Sol round 1), with the paths that decide them and the test paths that
# must not. w05-labels' editorial exception is not built yet (orchestrator, 30 Oct): L3 contract.
@pytest.mark.parametrize(
    ("files", "trigger", "deciding"),
    [
        ([("frontend/nginx.conf", 5)], "SECURITY", "frontend/nginx.conf"),
        (
            [
                ("connector/src/tools/sourceInputs/stage.ts", 28),
                ("connector/test/tools/libraryToolSandbox.test.ts", 148),
                ("connector/test/fakes/guardProbeTool.py", 41),
                ("connector/tool-sdk/python/dmw_tool_launcher.py", 18),
                ("docs/components/checks.md", 7),
            ],
            "SECURITY",
            "connector/tool-sdk/python/dmw_tool_launcher.py",
        ),
        (
            [
                ("server/src/dmw/accounts/services/users.py", 26),
                ("server/tests/accounts/signup_support.py", 28),
                ("server/tests/accounts/test_seed_accounts.py", 88),
            ],
            "SECURITY",
            "server/src/dmw/accounts/services/users.py",
        ),
        ([(".claude/skills/verify/live_acp_turn.mjs", 92)], "GATE_RUNTIME", None),
        ([("server/src/dmw/content/process/graph/dmw-process.ttl", 10)], "CONTRACT", None),
    ],
    ids=["f114-csp", "library-tool-sandbox", "pending-sign-ups", "9f2152f1e", "w05-labels"],
)
def test_the_witnesses_are_l3_by_the_right_paths(
    files: list[tuple[str, int]], trigger: str, deciding: str | None
) -> None:
    found = levels.classify(change(*files), RULES)
    assert found.level is levels.Level.L3
    assert set(found.triggers) == {levels.Trigger[trigger]}
    assert found.triggers[levels.Trigger[trigger]] == (deciding or files[0][0],)


GATE_HUNK: Final = ("@@ -320 +320 @@ gate *options:", "+    python scripts/gate.py {{options}} -q")
SEED_HUNK: Final = ("@@ -170 +170 @@ seed-processes project email:", "+    uv run dmw-seed -q")
GATHER: Final = ("@@ -1 +1 @@", "+    await asyncio.gather(first, second)")


# Spec: §4.2's trigger rules and §4.1's L1/L2 boundary.
@pytest.mark.parametrize(
    ("files", "level", "triggers"),
    [
        ([("scripts/gate_runner/cli.py", 5)], "L3", {"GATE_RUNTIME"}),
        (
            [("scripts/check_python_size.py", 5), ("scripts/python_size_baseline.toml", 2)],
            "L1",
            set(),
        ),
        ([("justfile", 1, GATE_HUNK)], "L3", {"GATE_RUNTIME"}),
        ([("justfile", 1, SEED_HUNK)], "L1", set()),
        ([("justfile", 1, ("@@ -290 +290 @@ x:", "+# the gate's static list"))], "L1", set()),
        # A docs path never sets a trigger, though .claude is gate runtime.
        ([(".claude/skills/verify/SKILL.md", 40)], "L0", set()),
        ([(".claude/skills/verify/SKILL.md", 40), ("frontend/src/main.tsx", 3)], "L1", set()),
        # Additions alone never decide compatibility: the contract trigger stands either way.
        (
            [("server/src/dmw/threads/protocol/values.py", 3, ("+    note: str | None = None",))],
            "L3",
            {"CONTRACT"},
        ),
        (
            [("server/src/dmw/threads/protocol/values.py", 3, ("-    note: str",))],
            "L3",
            {"CONTRACT"},
        ),
        ([("frontend/package.json", 2)], "L2", set()),
        ([("server/uv.lock", 500)], "L2", set()),
        ([("server/src/dmw/threads/runs/x.py", 2, GATHER)], "L3", {"CONCURRENCY"}),
        ([("server/tests/threads/test_x.py", 2, GATHER)], "L1", set()),
        ([("server/src/dmw/accounts/persistence/users.py", 4)], "L3", {"SECURITY", "STORED_DATA"}),
        ([("frontend/src/main.tsx", 99)], "L1", set()),
        ([("frontend/src/main.tsx", 100)], "L2", set()),
        ([("frontend/src/theme/base/tokens.css", 3)], "L1", set()),
    ],
)
def test_the_trigger_rules(files: list[tuple[object, ...]], level: str, triggers: set[str]) -> None:
    found = levels.classify(change(*files), RULES)
    assert found.level is levels.Level[level]
    assert set(found.triggers) == {levels.Trigger[name] for name in triggers}


def test_generated_lines_dont_count_and_a_lockfile_still_floors() -> None:
    found = levels.classify(
        change(("server/uv.lock", 500), ("frontend/src/api/generated/openapiSchema.ts", 80)), RULES
    )
    assert found.hand_written_lines == 0
    assert found.dependency_floor == ("server/uv.lock",)


# Spec: §4.1: the builder may raise the level with a stated reason, never lower it.
def test_a_raise_never_lowers_and_needs_a_reason() -> None:
    found = levels.classify(change(("frontend/src/main.tsx", 150)), RULES)
    assert found.computed is levels.Level.L2
    with pytest.raises(common.GateError, match="computed level L2 stands"):
        levels.raised(found, levels.Level.L1, "small really")
    with pytest.raises(common.GateError, match="--reason"):
        levels.raised(found, levels.Level.L3, " ")
    raised = levels.raised(found, levels.Level.L3, "touches the sign-in flow by name only")
    assert (raised.level, raised.computed) == (levels.Level.L3, levels.Level.L2)
    assert "L3, raised from L2: touches the sign-in flow" in levels.plan_text(raised)


# Spec: the joined table: a change can tag its own paths but never drop its own tags.
def test_a_change_cannot_untag_its_own_paths() -> None:
    base = levels.PathRules.read('[risks]\nsecurity = ["frontend/auth"]\n')
    head = levels.PathRules.read('[risks]\nsecurity = []\nstored-data = ["frontend/auth"]\n')
    branch = levels.Change("b", "h", (levels.ChangedFile("frontend/auth/form.ts", 2),))
    found = levels.classify(branch, base.joined(head))
    assert set(found.triggers) == {levels.Trigger.SECURITY, levels.Trigger.STORED_DATA}


# Spec: PK-0's broad scope in a full gate (its table, unchanged) and §4.3's narrow one at a
# builder's tip; the exchange stage for the ontology, terms and seeds.
@pytest.mark.parametrize(
    ("path", "broad", "narrow", "exchange"),
    [
        ("connector/src/tools/python/uvProgram.ts", True, False, False),
        ("connector/packaging/unix/install.sh", True, True, False),
        ("versions.toml", True, True, False),
        (".github/workflows/connector-release.yml", True, False, False),
        ("server/seed/library/items/tools/merge-rankings.py", True, False, True),
        ("tools/text-corpus/pyproject.toml", True, True, False),
        ("scripts/tool_wheels.toml", True, True, False),
        ("scripts/gate_runner/cli.py", True, False, False),
        ("justfile", True, False, False),
        ("server/src/dmw/kernel/dmw-terms.ttl", False, False, True),
        ("frontend/src/main.tsx", False, False, False),
        ("docs/connector-release.md", False, False, False),
    ],
)
def test_the_packaged_and_exchange_scopes(
    path: str, *, broad: bool, narrow: bool, exchange: bool
) -> None:
    found = levels.classify(change((path, 1)), RULES)
    assert found.packaged_in_full_gate is broad
    assert (levels.Stage.PACKAGED in found.stages_at_tip) is narrow
    assert (levels.Stage.EXCHANGE in found.stages_at_tip) is exchange


def test_focused_tests_are_changed_test_modules_and_mirrored_folders() -> None:
    branch = levels.Change(
        "b",
        "h",
        tuple(
            levels.ChangedFile(path, 1)
            for path in (
                "server/src/dmw/content/versions/item_changes.py",
                "server/tests/content/versions/test_item_changes.py",
                "server/tests/setup/test_gate.py",
                "server/tests/gone/test_removed.py",
                "server/src/dmw/kernel/ids.py",
            )
        ),
    )
    tracked = frozenset({"tests/content/versions/test_item_changes.py", "tests/setup/test_gate.py"})
    found = levels.classify(branch, RULES, tracked)
    assert found.focused_tests == ("tests/content/versions", "tests/setup/test_gate.py")


# Spec: BV-2 (orchestrator, 30 Oct): `just gate --plan` prints the level, its triggers and the
# existing command for each stage at a builder's tip, and starts nothing; --raise needs --plan.
def test_plan_prints_the_level_and_the_existing_stage_commands(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cli = importlib.import_module("gate_runner.cli")
    paths = (("server/src/dmw/kernel/dmw-terms.ttl", 4), ("connector/packaging/unix/install.sh", 2))
    found = levels.classify(change(*paths), RULES)
    monkeypatch.setattr(levels, "classified", lambda: found)
    monkeypatch.setattr(cli, "local_gate", lambda _arguments: pytest.fail("--plan runs no gate"))
    monkeypatch.setattr(cli, "fleet_gate", lambda _arguments: pytest.fail("--plan submits no job"))

    assert cli.main(["--plan"]) == 0
    printed = capsys.readouterr().out
    assert "Level L3." in printed
    assert "published contract: server/src/dmw/kernel/dmw-terms.ttl" in printed
    assert f"exchange: `just gate --on this-pc --tests {common.EXCHANGE_TEST}`" in printed
    assert "packaged: `just gate --on this-pc`, a full gate" in printed
    assert cli.main(["--plan", "--raise", "L1", "--reason", "smaller than it looks"]) == 1
    assert "computed level L3 stands" in capsys.readouterr().err
    assert cli.main(["--raise", "L3", "--reason", "riskier than its paths"]) == 1
    assert "go with --plan" in capsys.readouterr().err
    monkeypatch.setattr(levels, "classified", lambda: None)
    assert cli.main(["--plan"]) == 1
    assert "git fetch origin" in capsys.readouterr().err


def test_every_plain_path_in_the_table_exists() -> None:
    plain = [glob for globs in RULES.globs.values() for glob in globs if "*" not in glob]
    assert [glob for glob in plain if not (REPOSITORY / glob).exists()] == []


def test_scope_keeps_earlier_connector_changes_after_a_docs_commit(tmp_path: Path) -> None:
    """The whole unmerged branch counts, not only its last commit."""

    def git(*args: str) -> None:
        subprocess.run([common.tool("git"), *args], cwd=tmp_path, check=True, capture_output=True)  # noqa: S603

    git("init")
    git("config", "user.name", "Fictional packager")
    git("config", "user.email", "packager@example.invalid")
    (tmp_path / "scripts").mkdir()
    shutil.copy(REPOSITORY / levels.RISKS_FILE, tmp_path / levels.RISKS_FILE)
    (tmp_path / "README.md").write_text("Initial\n")
    git("add", ".")
    git("commit", "-m", "Initial")
    git("update-ref", f"refs/remotes/{levels.INTEGRATION_REF}", "HEAD")
    (tmp_path / "connector").mkdir()
    (tmp_path / "connector" / "runtime.ts").write_text("export {};\n")
    git("add", ".")
    git("commit", "-m", "Connector change")
    (tmp_path / "README.md").write_text("Later docs\n")
    git("commit", "-am", "Docs after connector")
    found = levels.classified(tmp_path)
    assert found is not None
    assert found.packaged_in_full_gate
    assert found.level is levels.Level.L1
