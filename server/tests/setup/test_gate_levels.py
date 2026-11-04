"""BV-2: a change's level, L3 triggers and stages from the code map's `[risks]` table (design
§4.1-§4.3), on recorded paths and diff lines: the static stage checks a `git archive`."""

from __future__ import annotations

import importlib
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from types import ModuleType

    from tests.setup.gate_support import Unit

REPOSITORY: Final = Path(__file__).resolve().parents[3]
levels: ModuleType = importlib.import_module("gate_runner.levels")
common: ModuleType = importlib.import_module("gate_runner.common")
TABLE_TEXT: Final = (REPOSITORY / levels.INPUT_FILE).read_text(encoding="utf-8")
TABLE: Final = levels.read_table(TABLE_TEXT)
RULES: Final = levels.PathRules(TABLE, TABLE)


def change(*files: tuple[object, ...]) -> object:
    return levels.Change("base", "head", tuple(levels.ChangedFile(*file) for file in files))


def outcome(*files: tuple[object, ...], rules: object = RULES) -> tuple[str, set[str]]:
    found = levels.classify(change(*files), rules)
    return found.level.name, {str(trigger) for trigger in found.triggers}


# Spec: §4.2's witnesses and Sol r1's, by the paths and lines that decide them. wt/w05-labels is
# L3 contract: no editorial exception yet (orchestrator, 30 Oct).
@pytest.mark.parametrize(
    ("files", "trigger"),
    [
        ([("frontend/nginx.conf", 5)], "security"),  # wt/f114-csp
        ([("connector/tool-launchers/python/dmw_tool_launcher.py", 18)], "security"),  # sandbox
        ([("server/src/dmw/accounts/services/users.py", 26)], "security"),  # pending sign-ups
        ([(".claude/skills/verify/live_acp_turn.mjs", 92)], "gate-runtime"),  # 9f2152f1e
        ([("server/src/dmw/content/process/graph/dmw-process.ttl", 10)], "contract"),  # w05
        (
            [("server/src/dmw/kernel/bounded_cache.py", 56, ("+  x = threading.Lock()",))],
            "concurrency",
        ),
        ([("server/src/dmw/api/routes/accounts/dependencies.py", 6)], "security"),  # S6, CSRF
        ([("frontend/src/session/SessionProvider.tsx", 6)], "security"),  # 467978ca1, sign-out
        (  # wt/proposal-lock-race (S4, 1 Nov): planned L2, raised by hand; its lines, verbatim
            [
                (
                    "server/src/dmw/content/services/change_sets/proposal_retries.py",
                    129,
                    (
                        "+    return await _tried_while_locked(commit_or_find)",
                        "+                expected_head=record.base_commit,",
                        "+    conflict stands after about 100 ms, git's own wait for a ref lock",
                    ),
                ),
                ("server/src/dmw/content/domain/change_sets.py", 22),
            ],
            "concurrency",
        ),
    ],
)
def test_the_witnesses_are_l3(files: list[tuple[object, ...]], trigger: str) -> None:
    assert outcome(*files) == ("L3", {trigger})


# Spec: §4.1: docs alone are L0, and a docs path never sets a trigger (.claude is gate runtime).
def test_docs_alone_are_l0_and_set_no_trigger() -> None:
    assert outcome((".claude/skills/verify/SKILL.md", 40)) == ("L0", set())
    assert outcome((".claude/skills/verify/SKILL.md", 40), ("frontend/src/a.ts", 3)) == (
        "L1",
        set(),
    )


# Spec: §4.1: L2 from 100 hand-written lines (generated ones don't count) or a dependency change.
def test_l2_from_100_hand_written_lines_or_a_dependency() -> None:
    assert outcome(("frontend/src/a.ts", 99)) == ("L1", set())
    assert outcome(("frontend/src/a.ts", 100)) == ("L2", set())
    assert outcome(("frontend/src/api/generated/openapiSchema.ts", 400)) == ("L1", set())
    assert outcome(("frontend/package.json", 2)) == ("L2", set())


# Spec: the orchestrator, 31 Oct 2026: the security tag's sandbox is the connector's tool sandbox,
# by its paths or a name under the connector; `just sandbox`'s disposable stacks and walks are
# not (S7's `just gate --plan` at 3ef29fd05 was L3 security by name alone). Sol S2-1: the files
# that enforce it are tagged by their paths, since their names don't say sandbox (removing
# `--permission` from nodeToolRuntime.ts was L1).
@pytest.mark.parametrize(
    ("path", "security"),
    [
        ("connector/tool-launchers/python/dmw_tool_launcher.py", True),
        ("server/src/dmw/threads/tool_runs/sdk/dmw_tool_sdk.py", True),
        ("connector/src/tools/node/nodeToolRuntime.ts", True),
        ("connector/src/tools/python/pythonToolRuntime.ts", True),
        ("connector/src/tools/toolRunner.ts", True),
        ("connector/src/tools/toolEnvironment.ts", True),
        ("connector/src/childProcess/environment.ts", True),
        ("connector/test/tools/libraryToolSandbox.test.ts", True),
        ("connector/src/tools/python/sandboxPolicy.ts", True),
        ("scripts/sandbox.py", False),
        ("scripts/sandbox_runner/stack.py", False),
        ("frontend/scripts/sandbox/drive.ts", False),
    ],
)
def test_the_sandbox_risk_is_the_connectors_tool_sandbox(path: str, *, security: bool) -> None:
    assert (levels.Tag.SECURITY in RULES.tags(path)) is security


# Spec: §4.2: a test path sets no trigger but gate runtime; a check rule is not gate runtime, the
# risks table is (Sol r1 S4); risks combine, and the diff never decides compatibility.
def test_path_risks() -> None:
    assert outcome(("server/tests/accounts/test_permissions.py", 9)) == ("L1", set())
    assert outcome(("server/tests/conftest.py", 2)) == ("L3", {"gate-runtime"})
    assert outcome(("scripts/check_file_size.py", 5)) == ("L1", set())
    assert outcome(("scripts/code_map.toml", 1)) == ("L3", {"gate-runtime"})
    persistence = ("server/src/dmw/accounts/persistence/users.py", 4)
    assert outcome(persistence) == ("L3", {"security", "stored-data"})
    added = ("server/src/dmw/threads/protocol/values.py", 1, ("+    note: str | None = None",))
    assert outcome(added) == ("L3", {"contract"})


# Spec: §4.2, Sol r1 S3: a justfile line or its recipe naming the gate or verify (`_verify` too).
@pytest.mark.parametrize(
    ("hunk", "level"),
    [
        (("@@ -320 +320 @@ gate *options:", "+    python scripts/gate.py -q"), "L3"),
        (("@@ -308 +308 @@ _verify reuse tests:", "+    echo"), "L3"),
        (("@@ -9 +9 @@ x:", "+    python scripts/check_leaves.py --stop-at-first-failure"), "L3"),
        (("@@ -170 +170 @@ seed-processes project:", "+    uv run dmw-seed"), "L1"),
        (("@@ -290 +290 @@ x:", "+# the gate's static list"), "L1"),
    ],
)
def test_justfile_lines_naming_the_gate(hunk: tuple[str, ...], level: str) -> None:
    assert outcome(("justfile", 1, hunk))[0] == level


# Spec: §4.2, Sol r1 S5: added locks (as DMW spells them), tasks and transactions; nothing
# broader, never a removed line or a test.
def test_concurrency_from_added_lines() -> None:
    source = "server/src/dmw/threads/x.py"
    for line in (
        "+ a = threading.Lock()",
        "+ a = RLock()",
        "+ a: asyncio.Lock",
        "+ asyncio.gather(",
        # Git refs in a transaction (S4's proposal-lock race, 1 Nov 2026).
        '+ pin = [git, "update-ref", ref, commit]',
        "+ store.update_references([ReferenceUpdate(name=branch, expected=head, new=new)])",
        "+ with self._repository.transaction() as transaction:",
        "+ transaction.lock_ref(str(update.name))",
        "+ transaction.set_target(str(update.name), update.new, message=message)",
        "+ transaction.remove(str(update.name))",
        '+ raise DmwError("The reference was locked by another writer")',
        "+ archive = change_set_archive_reference(change_set_id, outcome)",
        "+ # git's own wait for a ref lock (core.filesRefLockTimeout)",
        "+ return await _tried_while_locked(work)",
        "+ expected_head=record.base_commit,",
    ):
        assert outcome((source, 1, (line,))) == ("L3", {"concurrency"})
    for path, line in (
        (source, "+ a = FileLock(p)"),
        (source, "- a = threading.Lock()"),
        ("server/tests/threads/test_x.py", "+ a = threading.Lock()"),
    ):
        assert outcome((path, 1, (line,))) == ("L1", set())


# Spec: Sol r1 S1: a change's own table adds risk tags but grants no exemption and drops none.
def test_a_change_cannot_lower_itself_through_its_own_table() -> None:
    head = levels.read_table('[risks]\ndocs = ["server/src/dmw/accounts"]\nsecurity = ["web/x"]\n')
    rules = levels.PathRules(TABLE, head)
    assert outcome(("server/src/dmw/accounts/services/users.py", 2), rules=rules)[0] == "L3"
    assert outcome(("web/x/form.ts", 2), rules=rules) == ("L3", {"security"})


# Spec: §4.1: the builder may raise the level with a reason, never lower it.
def test_a_raise_never_lowers_and_needs_a_reason() -> None:
    found = levels.classify(change(("frontend/src/a.ts", 150)), RULES)
    with pytest.raises(common.GateError, match="computed level L2 stands"):
        levels.raised(found, levels.Level.L1, "small really")
    with pytest.raises(common.GateError, match="--reason"):
        levels.raised(found, levels.Level.L3, " ")
    assert levels.raised(found, levels.Level.L3, "why").level is levels.Level.L3


# Spec: PK-0's broad scope in a full gate (its table, unchanged) and §4.3's stages at a builder's
# tip: the packaged stage's narrow scope; the exchange stage for the ontology, terms and seeds.
@pytest.mark.parametrize(
    ("path", "broad", "at_tip"),
    [
        ("connector/src/tools/python/uvProgram.ts", True, set()),
        ("connector/packaging/unix/install.sh", True, {"packaged-narrow"}),
        ("versions.toml", True, {"packaged-narrow"}),
        (".github/workflows/connector-release.yml", True, set()),
        ("server/seed/library/items/tools/merge-rankings.py", True, {"exchange"}),
        ("tools/text-corpus/pyproject.toml", True, {"packaged-narrow"}),
        ("scripts/tool_wheels.toml", True, {"packaged-narrow"}),
        ("scripts/gate_runner/cli.py", True, set()),
        ("justfile", True, set()),
        ("server/src/dmw/kernel/dmw-terms.ttl", False, {"exchange"}),
        ("frontend/src/main.tsx", False, set()),
        ("docs/connector-release.md", False, set()),
    ],
)
def test_the_stage_scopes(path: str, *, broad: bool, at_tip: set[str]) -> None:
    found = levels.classify(change((path, 1)), RULES)
    assert found.packaged_in_full_gate is broad
    assert {str(stage) for stage in found.stages_at_tip} == at_tip


# Spec: F2 selects tray code, not its docs, and S8 slice 2 runs it at a builder's tip as the tray
# lane of its own, planned in this checkout (GR-1).
@pytest.mark.parametrize(
    ("path", "selected"),
    [
        ("connector/packaging/tray/src/main.rs", True),
        ("connector/packaging/tray/README.md", False),
        ("frontend/src/a.ts", False),
    ],
)
def test_tray_changes_select_the_tray_lane(
    path: str, monkeypatch: pytest.MonkeyPatch, *, selected: bool
) -> None:
    cli = importlib.import_module("gate_runner.cli")
    found = levels.classify(change((path, 1)), RULES)
    monkeypatch.setattr(levels, "classified", lambda *_args: found)
    # A snapshot runs these tests, no git work tree: HEAD and origin/v2 are given.
    monkeypatch.setattr(cli, "head", lambda **_: "0" * 40)
    monkeypatch.setattr(levels, "resolved", lambda *_args: "1" * 40)
    monkeypatch.setattr(cli.sys, "platform", "win32")
    assert found.tray_in_full_gate is selected
    assert ("tray" in found.stages_at_tip) is selected
    planned: list[Unit] = []

    def local_gate(unit: Unit, **_kwargs: object) -> int:
        planned.append(unit)
        return 0

    monkeypatch.setattr(cli, "local_gate", local_gate)
    assert cli.main(["--local", "--dry-run"]) == 0
    assert ("tray" in [unit.lane for unit in planned]) is selected


def test_focused_tests_are_changed_test_modules_and_mirrored_folders() -> None:
    paths = (
        "server/src/dmw/content/versions/item_changes.py",
        "server/tests/content/versions/test_item_changes.py",
        "server/tests/setup/test_gate.py",
        "server/tests/gone/test_removed.py",
    )
    tracked = frozenset({"tests/content/versions/test_item_changes.py", "tests/setup/test_gate.py"})
    found = levels.classify(change(*((path, 1) for path in paths)), RULES, tracked)
    assert found.focused_tests == ("tests/content/versions", "tests/setup/test_gate.py")


# Spec: the orchestrator, 3 Nov 2026, from the E4 lead: `dmw-gate-focused-e38897f4-db27` passed
# tests/seed/test_tool_fixtures_baseline.toml to pytest, which then ran no test (exit 5). A test
# module is a file pytest collects (`test_*.py`); a data file named `test_*` selects nothing.
def test_a_data_file_named_like_a_test_selects_nothing() -> None:
    paths = ("server/tests/seed/test_fixtures.toml", "server/tests/setup/test_gate.py")
    tracked = frozenset(path.removeprefix("server/") for path in paths)
    found = levels.classify(change(*((path, 1) for path in paths)), RULES, tracked)
    assert found.focused_tests == ("tests/setup/test_gate.py",)


# Spec: the orchestrator, 31 Oct 2026, from S5: slice 2's tip e11ebfec8 changed the library's
# process shapes and questions (2364db3ab), and its focused lane ran no test that loads them. A
# change to them selects the semantic gate's end-to-end test (PG-3, PG-5, ADR-0021), and the plan
# says why (Sol r3); other seed data selects nothing by this rule.
def test_a_library_shape_or_question_selects_the_semantic_gates_test() -> None:
    witness = (
        "server/seed/library/items/competency-questions/pcq-4-pins-of-deprecated-items.json",
        "server/seed/library/items/shapes/dmw-process-shapes.ttl",
    )
    tracked = frozenset({"tests/seeding/test_process_checks_gate.py"})
    for path in witness:
        found = levels.classify(change((path, 1)), RULES, tracked)
        assert found.focused_tests == ("tests/seeding/test_process_checks_gate.py",)
        reason = "Focused tests/seeding/test_process_checks_gate.py: it loads the changed"
        assert f"{reason} {path.rsplit('/', 1)[0]}/" in levels.plan_text(found)
    other = levels.classify(change(("server/seed/rg/items/rg-tools.ttl", 1)), RULES, tracked)
    assert other.focused_tests == ()


# Spec: the orchestrator, 2 Nov 2026 (tooling follow-ups, item 5), from the library-workflows
# lead's hand-over: the focused lane selected changed test modules only, so the consumers of
# changed shared test plumbing (test_acceptance_script.py, test_extraction_workflow.py,
# test_seed_tools.py) ran only in merge gates. A changed module under server/tests selects every
# test module that imports it, directly or through other modules there, and the plan says why.
# On this repository's own tests, read as files: a gate's snapshot has no git.
@pytest.mark.parametrize(
    ("helper", "consumers"),
    [
        ("tests/e2e/acceptance_script.py", {"tests/e2e/test_acceptance_script.py"}),
        (
            "tests/api/library_extraction.py",
            {"tests/api/test_extraction_workflow.py", "tests/e2e/test_acceptance_script.py"},
        ),
        (
            "tests/seed/seed_files.py",
            {"tests/seed/test_seed_tools.py", "tests/e2e/test_acceptance_script.py"},
        ),
        # Through acceptance_script.py, which imports it.
        ("tests/e2e/acceptance_demo.py", {"tests/e2e/test_acceptance_script.py"}),
        # Sol r1 S2: `from tests import mongo_databases`, a module of the tests' root package.
        ("tests/mongo_databases.py", {"tests/setup/test_disposable_mongo.py"}),
    ],
)
def test_changed_test_plumbing_selects_the_tests_that_import_it(
    helper: str, consumers: set[str]
) -> None:
    server = REPOSITORY / "server"
    modules = sorted((server / "tests").rglob("*.py"))
    tests = frozenset(module.relative_to(server).as_posix() for module in modules)
    sources = {
        f"server/{module.relative_to(server).as_posix()}": module.read_text(encoding="utf-8")
        for module in modules
    }

    found = levels.classify(
        change((f"server/{helper}", 3)), RULES, tests, levels.test_imports(sources, tests)
    )

    assert consumers <= set(found.focused_tests)
    assert helper not in found.focused_tests
    assert f"Focused through the changed {helper}: " in levels.plan_text(found)


# Spec: Sol r1 S3: test_library_workflow_runs.py, the guard that each library Workflow has its
# run, imports the four run modules in one parenthesised statement across lines; a change to one
# of them selects the guard too.
def test_a_changed_test_module_selects_the_tests_that_import_it() -> None:
    server = REPOSITORY / "server"
    modules = sorted((server / "tests").rglob("*.py"))
    tests = frozenset(module.relative_to(server).as_posix() for module in modules)
    sources = {
        f"server/{module.relative_to(server).as_posix()}": module.read_text(encoding="utf-8")
        for module in modules
    }
    changed = "server/tests/e2e/test_library_modelling_runs.py"

    found = levels.classify(change((changed, 3)), RULES, tests, levels.test_imports(sources, tests))

    assert {
        "tests/e2e/test_library_modelling_runs.py",
        "tests/e2e/test_library_workflow_runs.py",
    } <= set(found.focused_tests)


# Spec: the same item and Sol r1 S2, S3: the plan reads at the change's tip how each module under
# server/tests imports another there: `from tests.x import name`, `from tests.x import module`,
# `from tests import module`, a parenthesised import across lines (of a name or of modules), a
# relative one, and a module named in a string (pytest_plugins); a module that imports none of
# the changed ones' chains is not selected.
def test_the_plan_reads_the_tests_imports_at_the_tip(tmp_path: Path) -> None:
    folder = "server/tests/e2e"
    base = {
        "scripts/code_map.toml": TABLE_TEXT,
        f"{folder}/plumbing.py": "VALUE = 1\n",
        "server/tests/rooted.py": "VALUE = 1\n",
        f"{folder}/world.py": "from tests.e2e.plumbing import VALUE as VALUE\n",
        f"{folder}/test_direct.py": "from tests.e2e import plumbing\n",
        f"{folder}/test_through.py": "from tests.e2e.world import (\n    VALUE,\n)\n",
        f"{folder}/test_relative.py": "from .plumbing import VALUE\n",
        f"{folder}/test_guard.py": "from tests.e2e import (\n    test_other,\n    test_direct\n)\n",
        "server/tests/api/test_plugin.py": 'pytest_plugins = ("tests.e2e.plumbing",)\n',
        "server/tests/api/test_rooted.py": "from tests import rooted\n",
        f"{folder}/test_other.py": "import os\n",
    }
    changed = {f"{folder}/plumbing.py": "VALUE = 2\n", "server/tests/rooted.py": "VALUE = 2\n"}
    git_repository(tmp_path, base, changed)

    found = levels.classified(tmp_path)

    assert found.focused_tests == (
        "tests/api/test_plugin.py",
        "tests/api/test_rooted.py",
        "tests/e2e/test_direct.py",
        "tests/e2e/test_guard.py",
        "tests/e2e/test_relative.py",
        "tests/e2e/test_through.py",
    )


def test_every_seed_test_exists() -> None:
    tests = {test for _seed, test in levels.SEED_TESTS}
    assert [test for test in tests if not (REPOSITORY / "server" / test).is_file()] == []


def test_every_plain_path_in_the_table_exists() -> None:
    plain = [glob for globs in TABLE.values() for glob in globs if "*" not in glob]
    assert [glob for glob in plain if not (REPOSITORY / glob).exists()] == []


def git_repository(root: Path, *commits: dict[str, str]) -> None:
    """A repository whose first commit is the integration tip, then one commit per mapping."""

    def git(*args: str) -> None:
        subprocess.run([common.tool("git"), *args], cwd=root, check=True, capture_output=True)  # noqa: S603

    git("init", "-q")
    git("config", "user.name", "Fictional builder")
    git("config", "user.email", "builder@example.invalid")
    for number, files in enumerate(commits):
        for name, text in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text, encoding="utf-8")
        git("add", "-A")
        git("commit", "-qm", f"Commit {number}")
        if number == 0:
            git("update-ref", f"refs/remotes/{levels.INTEGRATION_REF}", "HEAD")


# Spec: Sol r1 S2: without a readable table at HEAD the change is L3 and the full gate runs the
# packaged stage, as needed() did; a base from before the table is fine.
@pytest.mark.parametrize(
    ("table", "read"),
    [
        (None, False),
        ("[risks", False),
        ("[risks]\nsecurity = [1]\n", False),  # Sol r2: not a list of path strings
        ('[risks]\nsecurity = "frontend"\n', False),
        (TABLE_TEXT, True),
    ],
)
def test_no_readable_table_at_head_fails_closed(
    tmp_path: Path, table: str | None, *, read: bool
) -> None:
    head = {"frontend/a.ts": "export {};\n"} | ({"scripts/code_map.toml": table} if table else {})
    git_repository(tmp_path, {"README.md": "Base\n"}, head)
    found = levels.classified(tmp_path)
    assert (found.table_read, found.packaged_in_full_gate) == (read, not read)
    assert found.level is levels.Level.L3


# Spec: Sol r3: a malformed table at the integration tip fails closed; a change can't use it
# to drop the tip's protections (its own table empties security and the change stays L3).
def test_a_malformed_base_table_fails_closed(tmp_path: Path) -> None:
    session = "frontend/src/session/SessionProvider.tsx"
    base_table = '[risks]\nsecurity = ["frontend/src/session"]\ndependency = [1]\n'
    head_table = '[risks]\nsecurity = []\ndependency = ["x"]\n'
    git_repository(
        tmp_path,
        {"scripts/code_map.toml": base_table, session: "a\n"},
        {"scripts/code_map.toml": head_table, session: "b\n"},
    )
    found = levels.classified(tmp_path)
    assert (found.level, found.table_read) == (levels.Level.L3, False)


def test_scope_keeps_earlier_connector_changes_after_a_docs_commit(tmp_path: Path) -> None:
    """The whole unmerged branch counts, not only its last commit (PK-0)."""
    base = {"README.md": "Base\n", "scripts/code_map.toml": TABLE_TEXT}
    git_repository(tmp_path, base, {"connector/a.ts": "export {};\n"}, {"README.md": "Later\n"})
    found = levels.classified(tmp_path)
    assert (found.level, found.packaged_in_full_gate) == (levels.Level.L1, True)


# Spec: BV-2 (orchestrator, 30 Oct) and S8 slice 2: `just gate --plan` prints the level, its
# triggers and the lanes a builder's gate and a merge gate run, and starts nothing; --raise
# needs --plan.
def test_plan_prints_the_level_and_the_lanes_each_gate_runs(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cli = importlib.import_module("gate_runner.cli")
    paths = (("server/src/dmw/kernel/dmw-terms.ttl", 4), ("connector/packaging/unix/install.sh", 2))
    # The units name the full commit the change's tip is.
    files = tuple(levels.ChangedFile(*file) for file in paths)
    at_tip = levels.Change("1" * 40, "0" * 40, files)
    monkeypatch.setattr(levels, "classified", lambda: levels.classify(at_tip, RULES))
    monkeypatch.setattr(cli, "local_gate", lambda _arguments: pytest.fail("--plan runs no gate"))
    monkeypatch.setattr(cli, "routed", lambda _arguments: pytest.fail("--plan submits no job"))

    assert cli.main(["--plan"]) == 0
    printed = capsys.readouterr().out
    assert "Level L3." in printed
    assert "contract: server/src/dmw/kernel/dmw-terms.ttl" in printed
    exchange = f"exchange (exchange, server-tests: {common.EXCHANGE_TEST})"
    builder = f"static (db-free-tests, static-checks); {exchange}; packaged (packaged-install)"
    assert f"`just gate` runs: {builder}.\n" in printed
    merge = (
        "static (static-checks); server-api (server-tests: tests/api); "
        "server-seeding (server-tests: tests/seeding tests/seed); "
        "server-threads (server-tests: tests/threads); server-containers (server-tests: "
        "tests/setup/test_deploy_setup.py tests/setup/test_disposable_mongo.py); "
        "server-rest (server-tests); "
        f"{exchange}; visible-ids (check-visible-ids); packaged (packaged-install)"
    )
    assert f"`just gate --purpose merge` runs: {merge}.\n" in printed
    assert cli.main(["--plan", "--raise", "L1", "--reason", "smaller than it looks"]) == 1
    assert "computed level L3 stands" in capsys.readouterr().err
    assert cli.main(["--raise", "L3", "--reason", "riskier than its paths"]) == 1
    assert "go with --plan" in capsys.readouterr().err
    monkeypatch.setattr(levels, "classified", lambda: None)
    assert cli.main(["--plan"]) == 1
    assert "git fetch origin" in capsys.readouterr().err
