"""A change's level (L0-L3), its L3 triggers, the stages its paths select and its focused server
tests, from its diff against the integration tip (design BV-2). Path risks are the code map's
`[risks]` table; `DEPTHS` and `EXTRAS` are the one copy of what each level asks (§4.1, §4.2)."""

from __future__ import annotations

import ast
import re
import tomllib
from collections import deque
from dataclasses import dataclass, field, replace
from enum import IntEnum, StrEnum
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING, Final

from code_map import INPUT_FILE

from . import common, packaged_install
from .common import CHECK_RECIPE, ROOT, VISIBLE_IDS_RECIPE, GateError, capture, tool
from .selection import is_test_module

if TYPE_CHECKING:
    from collections.abc import Mapping

SMALL_CHANGE_LINES: Final = 100  # D2: a code change under this many hand-written lines is L1
INTEGRATION_REF: Final = "origin/v2"
SERVER_SOURCE: Final = PurePosixPath("server/src/dmw")
# Seed data no mirrored folder reaches, and the test that loads it: the library's process shapes
# and questions run as the semantic gate only there (PG-3, PG-5, ADR-0021; S5's finding at
# e11ebfec8, 31 Oct 2026); its steps set the change-set schemas agents see (batch 73's gate).
SEED_TESTS: Final = (
    ("server/seed/library/items/shapes/", "tests/seeding/test_process_checks_gate.py"),
    (
        "server/seed/library/items/competency-questions/",
        "tests/seeding/test_process_checks_gate.py",
    ),
    ("server/seed/library/items/steps/", "tests/api/mcp/test_published_schemas.py"),
    # The acceptance script on the v1 workflow as processes (WP8b, Q-141), and every seeded
    # Workflow's run to its end (Johannes, 2 Nov 2026); every merge gate runs both in the server
    # suite's rest shard.
    ("server/seed/processes/", "tests/e2e/test_acceptance_script.py"),
    ("server/seed/processes/", "tests/e2e/test_seeded_workflows.py"),
    # Every library Workflow's run to its end in a project that pins the library, and the guard
    # that each has one (same intent); also in the rest shard of every merge gate.
    ("server/seed/library/", "tests/e2e/test_library_workflow_runs.py"),
    ("server/seed/library/", "tests/e2e/test_library_modelling_runs.py"),
    ("server/seed/library/", "tests/e2e/test_library_authoring_runs.py"),
    ("server/seed/library/", "tests/e2e/test_library_knowledge_runs.py"),
    ("server/seed/library/", "tests/e2e/test_library_corpus_and_memory_runs.py"),
    # The RG seed loads on the shipped library as `just seed-rg` loads it (#286: it stopped
    # loading and nothing noticed); a change to either seed runs it.
    ("server/seed/rg/", "tests/seeding/test_rg_seed_loads.py"),
    ("server/seed/library/", "tests/seeding/test_rg_seed_loads.py"),
)
# A justfile line or recipe naming the gate, verify (`_verify` too), the static checks or workers.
GATE_WORDS: Final = re.compile(
    rf"(?<![\w-])_?(gate|verify|check[-_]leaves|CHECK_WORKERS|{CHECK_RECIPE}|"
    rf"{VISIBLE_IDS_RECIPE}|{common.RUN_FOLLOW_RECIPE}|{packaged_install.RECIPE})(?![\w-])"
)
# Added lines that lock (as DMW spells it), start or gather tasks, append conditionally, run a
# transaction or count atomically (§4.2), or move Git refs in one: git's and the versioning
# store's ref updates and what a transaction does to a ref, a ref's lock and its wait, the archive
# refs a close leaves, a compare-and-set head (S4's proposal-lock race planned L2, 1 Nov 2026).
CONCURRENCY_WORDS: Final = re.compile(
    r"asyncio\.Lock|\bR?Lock\(|Semaphore\(|create_task\(|asyncio\.gather|TaskGroup|"
    r"expected_(?:last|head)|with_transaction|start_session|find_one_and_update|\$inc|retry_limit|"
    r"update[-_]ref|\.transaction\(|lock_ref\(|\.set_target\(|transaction\.remove\(|"
    r"(?i:ref[-_ ]?lock|archive[-_ ]?ref|locked by another|while[-_]locked)"
)
# A module under server/tests named in a string: pytest_plugins, importlib.import_module.
_DOTTED_TEST_MODULE: Final = re.compile(r"(?<![\w.])tests(?:\.\w+)+")

type Imports = Mapping[str, frozenset[str]]
"""Each module under server/tests, relative to server/, and the modules there it imports."""


class Level(IntEnum):
    """Ordered: a raise takes the higher level; nothing lowers one."""

    L0 = 0
    L1 = 1
    L2 = 2
    L3 = 3


class Tag(StrEnum):
    """A `[risks]` tag. The first five are the L3 triggers; concurrency comes from added lines."""

    GATE_RUNTIME = "gate-runtime"
    STORED_DATA = "stored-data"
    CONTRACT = "contract"
    SECURITY = "security"
    CONCURRENCY = "concurrency"
    DOCS = "docs"
    TEST = "test"
    GENERATED = "generated"
    DEPENDENCY = "dependency"
    GATE_RECIPES = "gate-recipes"
    EXCHANGE = "exchange"
    PACKAGED_BROAD = "packaged-broad"
    PACKAGED_NARROW = "packaged-narrow"
    TRAY = "tray"


TRIGGERS: Final = frozenset(list(Tag)[:5])
# These lower a level, so only the integration tip's table grants them (Sol r1 S1).
EXEMPTIONS: Final = frozenset({Tag.DOCS, Tag.TEST, Tag.GENERATED})
# The stages a builder's gate adds at the tip, each its own lane (plan.units_for).
TIP_STAGES: Final = frozenset({Tag.TRAY, Tag.EXCHANGE, Tag.PACKAGED_NARROW})
type Table = Mapping[Tag, tuple[str, ...]]


def read_table(text: str | None) -> Table | None:
    """A `[risks]` table: empty when the file has none (before BV-2); None when it is present
    but empty or doesn't read, including a value that is not a list of path strings (Sol r2: a
    scalar would become one-character globs)."""
    try:
        parsed = tomllib.loads(text or "")
        if "risks" not in parsed:
            return {}
        table = parsed["risks"]
        if not all(
            isinstance(globs, list) and all(isinstance(glob, str) for glob in globs)
            for globs in table.values()
        ):
            return None
        return {Tag(name): tuple(globs) for name, globs in table.items()} or None
    except (tomllib.TOMLDecodeError, ValueError, AttributeError, TypeError):
        return None


@dataclass(frozen=True, slots=True)
class PathRules:
    """The table at the integration tip and at the change's tip. Risks combine from both, so a
    change can tag its own paths, never untag them; without a table at the change's tip, every
    path carries every tag but the exemptions (Sol r1 S2: fail closed)."""

    base: Table
    head: Table | None

    def tags(self, path: str) -> frozenset[Tag]:
        if self.head is None:
            return frozenset(Tag) - EXEMPTIONS
        return _matching(self.base, path) | (_matching(self.head, path) - EXEMPTIONS)


def _matching(table: Table, path: str) -> frozenset[Tag]:
    """The tags one of whose paths or globs matches the path or a folder above it, both in lower
    case, so a table entry keeps its file's own spelling (and the table's existence check holds
    on case-sensitive hosts)."""
    lowered = PurePosixPath(path.lower())
    return frozenset(
        tag
        for tag, globs in table.items()
        if any(
            lowered.full_match(glob.lower()) or lowered.full_match(f"{glob.lower()}/**")
            for glob in globs
        )
    )


@dataclass(frozen=True, slots=True)
class ChangedFile:
    path: str
    lines: int  # added plus removed, as numstat counts them; 0 for a binary file
    diff: tuple[str, ...] = ()  # its `git diff -U0` hunk headers and signed changed lines


@dataclass(frozen=True, slots=True)
class Change:
    base: str
    head: str
    files: tuple[ChangedFile, ...]


@dataclass(frozen=True, slots=True)
class Classification:
    change: Change
    computed: Level
    hand_written_lines: int
    triggers: Mapping[Tag, tuple[str, ...]]  # each trigger with the paths that set it
    floor: tuple[str, ...]  # dependency changes, at least L2
    stages_at_tip: frozenset[Tag]
    packaged_in_full_gate: bool  # the broad scope, Markdown included as before
    tray_in_full_gate: bool
    focused_tests: tuple[str, ...]
    level: Level
    table_read: bool = True
    raised_because: str | None = None
    # Each changed module under server/tests and the focused test modules that import it.
    consumers: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    server_tests: frozenset[str] = frozenset()  # at the tip, under server/: plan.py sizes by it


def classify(
    change: Change,
    rules: PathRules,
    server_tests: frozenset[str] = frozenset(),
    imports: Imports | None = None,
) -> Classification:
    """A docs path sets no trigger, floor or tip stage; a test path no trigger but gate runtime.
    `server_tests`: the tracked files under server/tests at the tip, relative to server/;
    `imports`: what each of them imports there (test_imports)."""
    tags = {file.path: rules.tags(file.path) for file in change.files}
    code = [file for file in change.files if Tag.DOCS not in tags[file.path]]
    triggers: dict[Tag, list[str]] = {}
    for file in code:
        own = tags[file.path]
        found = set(own & TRIGGERS) & ({Tag.GATE_RUNTIME} if Tag.TEST in own else TRIGGERS)
        if Tag.GATE_RECIPES in own and any(map(_names_the_gate, file.diff)):
            found.add(Tag.GATE_RUNTIME)
        if not own & EXEMPTIONS and any(
            line.startswith("+") and CONCURRENCY_WORDS.search(line) for line in file.diff
        ):
            found.add(Tag.CONCURRENCY)
        for trigger in found:
            triggers.setdefault(trigger, []).append(file.path)
    floor = tuple(file.path for file in code if Tag.DEPENDENCY in tags[file.path])
    lines = sum(file.lines for file in code if Tag.GENERATED not in tags[file.path])
    small = not floor and lines < SMALL_CHANGE_LINES
    level = Level.L0 if not code else Level.L3 if triggers else Level.L1 if small else Level.L2
    code_tags = frozenset().union(*(tags[file.path] for file in code))
    paths = [file.path for file in code]
    importers = _importers(paths, imports or {})
    focused = _focused_tests(paths, server_tests, frozenset().union(*importers.values()))
    return Classification(
        change=change,
        computed=level,
        hand_written_lines=lines,
        triggers={trigger: tuple(paths) for trigger, paths in sorted(triggers.items())},
        floor=floor,
        stages_at_tip=code_tags & TIP_STAGES,
        packaged_in_full_gate=any(Tag.PACKAGED_BROAD in found for found in tags.values()),
        tray_in_full_gate=Tag.TRAY in code_tags,
        focused_tests=focused,
        level=level,
        server_tests=server_tests,
        table_read=rules.head is not None,
        consumers={
            changed: shown
            for changed, tests in importers.items()
            if (shown := tuple(sorted(test for test in tests if test in focused)))
        },
    )


def _names_the_gate(line: str) -> bool:
    """A changed justfile line, or a hunk's recipe, that names the gate; comments don't."""
    text = line.rpartition("@@")[2] if line.startswith("@@") else line[1:].strip()
    return not text.startswith("#") and bool(GATE_WORDS.search(text))


def _importers(paths: list[str], imports: Imports) -> dict[str, frozenset[str]]:
    """Each changed module under server/tests and the test modules that import it, directly or
    through other modules there: what uses changed test plumbing (tooling follow-ups, 2 Nov)."""
    imported_by: dict[str, set[str]] = {}
    for module, imported in imports.items():
        for each in imported:
            imported_by.setdefault(each, set()).add(module)
    found: dict[str, frozenset[str]] = {}
    for changed in (path.removeprefix("server/") for path in paths):
        reached, waiting = {changed}, deque([changed])
        while waiting:
            for importer in imported_by.get(waiting.popleft(), ()):
                if importer not in reached:
                    reached.add(importer)
                    waiting.append(importer)
        tests = frozenset(test for test in reached - {changed} if is_test_module(test))
        if tests:
            found[changed] = tests
    return found


def test_imports(sources: Mapping[str, str], server_tests: frozenset[str]) -> Imports:
    """What each module under server/tests imports there, from its source (by its path from the
    repository's root): its import statements, relative ones too, and a module a string names. A
    name resolves to its module or package file when that is one of `server_tests`, which are
    relative to server/."""
    found: dict[str, frozenset[str]] = {}
    for path, source in sources.items():
        module = path.removeprefix("server/")
        files = frozenset(
            file
            for name in _named_modules(module, source)
            for file in (f"{name.replace('.', '/')}.py", f"{name.replace('.', '/')}/__init__.py")
            if file in server_tests and file != module
        )
        if files:
            found[module] = files
    return found


def _named_modules(module: str, source: str) -> set[str]:
    """The dotted names `module`'s source imports or names in a string, with the packages above
    each: `tests.a.b.VALUE` names `tests.a.b`, and importing `tests.a.b` loads `tests.a`."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return set()  # pytest collects nothing from it either
    named: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            named.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                package = PurePosixPath(module).parents[node.level - 1].as_posix().replace("/", ".")
                base = f"{package}.{base}" if base else package
            named.add(base)
            named.update(f"{base}.{alias.name}" for alias in node.names)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            named.update(_DOTTED_TEST_MODULE.findall(node.value))
    return {
        ".".join(name.split(".")[:end]) for name in named for end in range(2, name.count(".") + 2)
    }


def read_test_imports(repository: Path, tip: str, server_tests: frozenset[str]) -> Imports:
    """test_imports of every module under server/tests at `tip`, its source read with one
    `git grep` that prints each line after its file's name."""
    grep = ("grep", "-I", "--null", "-e", "^", tip, "--", "server/tests/*.py")
    answer = capture([tool("git"), "-c", "core.quotePath=false", *grep], cwd=repository)
    if answer.returncode not in {0, 1}:  # 1: no file
        message = f"git could not read the server tests at {tip}: {answer.stderr.strip()}"
        raise GateError(message)
    lines: dict[str, list[str]] = {}
    for found in answer.stdout.split("\n"):
        name, separator, text = found.partition("\0")
        if separator:
            lines.setdefault(name.removeprefix(f"{tip}:"), []).append(text)
    return test_imports({path: "\n".join(text) for path, text in lines.items()}, server_tests)


def _focused_tests(
    paths: list[str], server_tests: frozenset[str], consumers: frozenset[str]
) -> tuple[str, ...]:
    """Changed test modules, folders mirroring changed server modules, tests of changed seed data
    (SEED_TESTS) and importers of changed plumbing; no opt-in exclusion: pytest runs it if named."""
    folders = {str(PurePosixPath(test).parent) for test in server_tests}
    mirrored = folders & {
        f"tests/{PurePosixPath(path).parent.relative_to(SERVER_SOURCE)}"
        for path in paths
        if PurePosixPath(path).is_relative_to(SERVER_SOURCE) and path.endswith(".py")
    }
    changed = {
        test
        for path in paths
        if (test := path.removeprefix("server/")) in server_tests and is_test_module(test)
    }
    seeded = {test for path in paths for seed, test in SEED_TESTS if path.startswith(seed)}
    modules = {
        test
        for test in (changed | seeded | consumers).difference(common.OPT_IN_EXCLUSIONS)
        if test in server_tests and not any(test.startswith(f"{folder}/") for folder in mirrored)
    }
    return tuple(sorted(mirrored | modules))


def raised(classification: Classification, to: Level, reason: str) -> Classification:
    """The level a builder raises to, with the reason; never below the computed one."""
    if not reason.strip():
        message = "--raise needs --reason: say why the change asks more than its paths show."
        raise GateError(message)
    if to < classification.computed:
        message = f"the computed level {classification.computed.name} stands: --raise never lowers."
        raise GateError(message)
    return replace(classification, level=to, raised_because=reason)


def _git(repository: Path, *args: str) -> str | None:
    answer = capture([tool("git"), "-c", "core.quotePath=false", *args], cwd=repository)
    return answer.stdout if answer.returncode == 0 else None


def integration_base(repository: Path, tip: str, integration: str) -> str | None:
    """`tip`'s merge base with the integration commit; at that commit itself, the first parent
    of its last merge. None when neither can be read."""
    base = _git(repository, "merge-base", integration, tip)
    if base is None:
        return None
    if base.strip() == tip:
        parent = _git(repository, "rev-parse", f"{tip}^")
        return None if parent is None else parent.strip()
    return base.strip()


def read_change(base: str, repository: Path, tip: str) -> Change:
    """`tip`'s committed change against `base`, file by file, from one `git diff -U0`."""
    git_diff = ("diff", "-U0", "--no-renames", "--no-color", "--no-ext-diff", base, tip)
    patch = _git(repository, *git_diff)
    if patch is None:
        message = f"git could not diff {tip} against {base}"
        raise GateError(message)
    found: dict[str, list[str]] = {}
    current: list[str] = []
    in_hunk = False
    for line in patch.splitlines():
        if line.startswith("diff --git a/"):
            # Without renames both sides name one path: `a/<path> b/<path>`.
            both, in_hunk = line.removeprefix("diff --git a/"), False
            current = found.setdefault(both[: (len(both) - 3) // 2], [])
        elif line.startswith("@@") or (in_hunk and line.startswith(("+", "-"))):
            in_hunk = True
            current.append(line)
    files = (
        ChangedFile(path, sum(not line.startswith("@@") for line in diff), tuple(diff))
        for path, diff in found.items()
    )
    return Change(base, tip, tuple(files))


def resolved(repository: Path, revision: str) -> str | None:
    """The full commit a name stands for now; None when it names none."""
    answer = _git(repository, "rev-parse", "--verify", "--quiet", f"{revision}^{{commit}}")
    return None if answer is None else answer.strip()


def classified(
    repository: Path = ROOT, tip: str | None = None, integration: str | None = None
) -> Classification | None:
    """The change at `tip` (HEAD resolved now, without one) against the integration commit
    (origin/v2 resolved now); None without one. A caller that submits the change passes both,
    resolved once, so what is classified is what is gated (Sol r1, 31 Oct 2026). A base
    without the table (before BV-2) is fine; a malformed one at the base, or none readable at
    the tip, fails closed (Sol r3: a malformed base table must not lose its protections)."""
    tip = tip or resolved(repository, "HEAD")
    integration = integration or resolved(repository, INTEGRATION_REF)
    if tip is None or integration is None:
        return None
    if (base := integration_base(repository, tip, integration)) is None:
        return None
    table = INPUT_FILE.as_posix()
    base_table = read_table(_git(repository, "show", f"{base}:{table}"))
    head_table = read_table(_git(repository, "show", f"{tip}:{table}")) or None
    rules = PathRules(base_table or {}, head_table if base_table is not None else None)
    listing = _git(repository, "ls-tree", "-r", "--name-only", tip, "server/tests") or ""
    tests = frozenset(path.removeprefix("server/") for path in listing.splitlines())
    imports = read_test_imports(repository, tip, tests)
    return classify(read_change(base, repository, tip), rules, tests, imports)


_CHECKS: Final = "static stage, focused tests, selected stages"
_MERGE: Final = "the batch's merge gate"
# What each level asks (§4.1): per aspect, the phrase for L0, L1, L2 and L3.
DEPTHS: Final[Mapping[str, tuple[str, str, str, str]]] = {
    "Sol rounds": (
        "none",
        "one, all three jobs; a finding above a nit gets its fix and one narrow round",
        "three",
        "three; five while a blocker or should is open",
    ),
    "Checks at the merged tip": ("the doc leaves", _CHECKS, _CHECKS, f"{_CHECKS}, the extras"),
    "Gate": ("rides the next gated push", _MERGE, _MERGE, f"{_MERGE}, or an extra's"),
    "Walk": ("none", "none", "targeted (web app, Workflows)", "targeted; full before a deploy"),
    "Ships": ("with the next push", "next batch", "next batch", "next batch; gate runtime first"),
}
# What each L3 trigger adds (§4.2).
EXTRAS: Final[Mapping[Tag, str]] = {
    Tag.GATE_RUNTIME: "a full gate at the tip where it merges",
    Tag.STORED_DATA: "the upgrade proven on a disposable database",
    Tag.CONTRACT: "its consumers' tests; their owners told before the merge",
    Tag.SECURITY: "the 5-round budget",
    Tag.CONCURRENCY: "the focused tests three times at 2 workers",
}


def plan_text(found: Classification) -> str:
    """What `just gate --plan` prints about the change; the lanes each gate runs follow it
    (cli.change_plan)."""
    change = found.change
    raised_from = f", raised from {found.computed.name}: {found.raised_because}"
    lines = [
        f"HEAD {change.head[:9]} against {change.base[:9]}: {len(change.files)} paths, "
        f"{found.hand_written_lines} hand-written lines.",
        f"Level {found.level.name}{raised_from if found.raised_because else ''}.",
        *(f"  {trigger}: {_listed(paths)}" for trigger, paths in found.triggers.items()),
    ]
    if not found.table_read:
        lines.append(f"  No readable [risks] in {INPUT_FILE} at HEAD: every path is every risk.")
    if Tag.CONTRACT in found.triggers:
        lines.append("  An editorial-only ontology change is not told apart yet.")
    if found.floor:
        lines.append(f"  At least L2, a dependency change: {_listed(found.floor)}")
    # Why a seeded test is in the focused lane, which no path of the change names (Sol r3).
    lines += [
        f"  Focused {test}: it loads the changed {seed}"
        for seed, test in SEED_TESTS
        if test in found.focused_tests and any(file.path.startswith(seed) for file in change.files)
    ]
    lines += [
        f"  Focused through the changed {changed}: {_listed(tests)}"
        for changed, tests in sorted(found.consumers.items())
    ]
    lines += [
        f"What {found.level.name} asks:",
        *(f"  {aspect}: {phrases[found.level]}." for aspect, phrases in DEPTHS.items()),
        *(f"  Extra for {trigger}: {EXTRAS[trigger]}." for trigger in found.triggers),
    ]
    return "\n".join(line for line in lines if line)


def _listed(paths: tuple[str, ...]) -> str:
    return ", ".join(paths[:5]) + (f" and {len(paths) - 5} more" if len(paths) > 5 else "")
