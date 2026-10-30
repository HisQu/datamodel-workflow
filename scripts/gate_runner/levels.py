"""A change's level (L0-L3), its L3 triggers, the stages its paths select and its focused server
tests, from its diff against the integration tip (design BV-2). Path risks are the `[risks]` table
of scripts/code_map.toml, read at both tips and joined; this module keeps no path table. The
threshold and what each level asks (`DEPTHS`, `EXTRAS`) are the one copy of §4.1 and §4.2."""

from __future__ import annotations

import dataclasses
import re
import tomllib
from dataclasses import dataclass
from enum import IntEnum, StrEnum
from pathlib import Path, PurePosixPath
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from . import packaged_install
from .common import CHECK_RECIPE, EXCHANGE_TEST, ROOT, VISIBLE_IDS_RECIPE, GateError, capture, tool

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

# D2: a code change under this many hand-written lines is L1 unless a floor or trigger applies.
SMALL_CHANGE_LINES: Final = 100
INTEGRATION_REF: Final = "origin/v2"
RISKS_FILE: Final = "scripts/code_map.toml"
SERVER_SOURCE: Final = PurePosixPath("server/src/dmw")
SERVER_TESTS: Final = PurePosixPath("server/tests")
# A justfile line or recipe that names the gate, verify, the static list or the check workers.
GATE_WORDS: Final = re.compile(
    rf"(?<![\w-])(gate|verify|check-leaves|CHECK_WORKERS|stack_labels|{CHECK_RECIPE}|"
    rf"{VISIBLE_IDS_RECIPE}|{packaged_install.RECIPE})(?![\w-])"
)
# Added lines that take a lock, start or gather tasks, append conditionally, run a transaction or
# count atomically (§4.2).
CONCURRENCY_WORDS: Final = re.compile(
    r"asyncio\.Lock|Semaphore\(|create_task\(|asyncio\.gather|TaskGroup|expected_last|"
    r"with_transaction|start_session|find_one_and_update|\$inc|retry_limit"
)


class Level(IntEnum):
    """Ordered: a raise takes the higher level, and nothing lowers one."""

    L0 = 0
    L1 = 1
    L2 = 2
    L3 = 3


class Trigger(StrEnum):
    GATE_RUNTIME = "gate runtime"
    STORED_DATA = "stored data"
    CONTRACT = "published contract"
    SECURITY = "security"
    CONCURRENCY = "concurrency"


class Stage(StrEnum):
    """A stage a builder runs at the merged tip when the change's paths select it (§4.3)."""

    EXCHANGE = "exchange"
    PACKAGED = "packaged"


# How a builder runs each stage: the gate's existing routes, no stage of their own.
STAGE_COMMANDS: Final = {
    Stage.EXCHANGE: f"`just gate --on this-pc --tests {EXCHANGE_TEST}`",
    Stage.PACKAGED: "`just gate --on this-pc`, a full gate; its packaged stage runs first",
}


class Tag(StrEnum):
    """The tags of the code map's `[risks]` table."""

    DOCS = "docs"
    GENERATED = "generated"
    TEST = "test"
    DEPENDENCY = "dependency"
    GATE_RUNTIME = "gate-runtime"
    GATE_RECIPES = "gate-recipes"
    STORED_DATA = "stored-data"
    CONTRACT = "contract"
    SECURITY = "security"
    EXCHANGE = "exchange"
    PACKAGED_BROAD = "packaged-broad"
    PACKAGED_NARROW = "packaged-narrow"


_TRIGGER_TAGS: Final = {
    Tag.GATE_RUNTIME: Trigger.GATE_RUNTIME,
    Tag.STORED_DATA: Trigger.STORED_DATA,
    Tag.CONTRACT: Trigger.CONTRACT,
    Tag.SECURITY: Trigger.SECURITY,
}
_STAGE_TAGS: Final = {Stage.EXCHANGE: Tag.EXCHANGE, Stage.PACKAGED: Tag.PACKAGED_NARROW}


@dataclass(frozen=True, slots=True)
class PathRules:
    """Each tag with the paths or globs that carry it."""

    globs: Mapping[Tag, tuple[str, ...]]

    @classmethod
    def read(cls, text: str) -> PathRules:
        try:
            table = tomllib.loads(text).get("risks", {})
            return cls({Tag(name): tuple(globs) for name, globs in table.items()})
        except (tomllib.TOMLDecodeError, ValueError) as error:
            message = f"{RISKS_FILE} [risks]: {error}"
            raise GateError(message) from error

    def tags(self, path: str) -> frozenset[Tag]:
        """Every tag one of whose entries matches the path or a folder above it, in lower case."""
        lowered = PurePosixPath(path.lower())
        return frozenset(
            tag
            for tag, globs in self.globs.items()
            if any(lowered.full_match(glob) or lowered.full_match(f"{glob}/**") for glob in globs)
        )

    def joined(self, other: PathRules) -> PathRules:
        tags = dict.fromkeys([*self.globs, *other.globs])
        return PathRules(
            {tag: (*self.globs.get(tag, ()), *other.globs.get(tag, ())) for tag in tags}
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
    triggers: Mapping[Trigger, tuple[str, ...]]  # each with the paths that set it
    dependency_floor: tuple[str, ...]  # dependency files that make it at least L2
    stages_at_tip: frozenset[Stage]
    packaged_in_full_gate: bool  # the broad scope, Markdown included as before
    focused_tests: tuple[str, ...]  # changed test modules, test folders mirroring changed modules
    level: Level
    raised_because: str | None = None


def classify(
    change: Change, rules: PathRules, server_tests: frozenset[str] = frozenset()
) -> Classification:
    """A docs path sets no trigger, floor or tip stage; a test path no trigger but gate runtime.
    `server_tests`: the tracked files under server/tests at the tip, relative to server/."""
    tags = {file.path: rules.tags(file.path) for file in change.files}
    code = [file for file in change.files if Tag.DOCS not in tags[file.path]]
    triggers: dict[Trigger, list[str]] = {}
    for file in code:
        own = tags[file.path]
        found = {
            trigger
            for tag, trigger in _TRIGGER_TAGS.items()
            if tag in own and (Tag.TEST not in own or trigger is Trigger.GATE_RUNTIME)
        }
        if Tag.GATE_RECIPES in own and any(_names_the_gate(line) for line in file.diff):
            found.add(Trigger.GATE_RUNTIME)
        if not own & {Tag.TEST, Tag.GENERATED} and any(
            line.startswith("+") and CONCURRENCY_WORDS.search(line) for line in file.diff
        ):
            found.add(Trigger.CONCURRENCY)
        for trigger in found:
            triggers.setdefault(trigger, []).append(file.path)
    floor = tuple(file.path for file in code if Tag.DEPENDENCY in tags[file.path])
    lines = sum(file.lines for file in code if Tag.GENERATED not in tags[file.path])
    small = not floor and lines < SMALL_CHANGE_LINES
    level = Level.L0 if not code else Level.L3 if triggers else Level.L1 if small else Level.L2
    code_tags = frozenset().union(*(tags[file.path] for file in code))
    return Classification(
        change=change,
        computed=level,
        hand_written_lines=lines,
        triggers={trigger: tuple(paths) for trigger, paths in sorted(triggers.items())},
        dependency_floor=floor,
        stages_at_tip=frozenset(stage for stage, tag in _STAGE_TAGS.items() if tag in code_tags),
        packaged_in_full_gate=any(Tag.PACKAGED_BROAD in path_tags for path_tags in tags.values()),
        focused_tests=_focused_tests([file.path for file in code], server_tests),
        level=level,
    )


def _names_the_gate(line: str) -> bool:
    """A changed justfile line, or a hunk's recipe, that names the gate; comments don't."""
    if line.startswith("@@"):
        return bool(GATE_WORDS.search(line.rpartition("@@")[2]))
    text = line[1:].strip()
    return not text.startswith("#") and bool(GATE_WORDS.search(text))


def _focused_tests(paths: Iterable[str], server_tests: frozenset[str]) -> tuple[str, ...]:
    folders = {str(PurePosixPath(test).parent) for test in server_tests}
    mirrored, modules = set(), set()
    for path in map(PurePosixPath, paths):
        if path.is_relative_to(SERVER_SOURCE) and path.suffix == ".py":
            package = path.parent.relative_to(SERVER_SOURCE)
            if package.parts and (folder := f"tests/{package}") in folders:
                mirrored.add(folder)
        elif path.is_relative_to(SERVER_TESTS) and path.name.startswith("test_"):
            # A deleted test module is not tracked at the tip, so it is not listed.
            if (test := str(path.relative_to("server"))) in server_tests:
                modules.add(test)
    inside = {test for test in modules if any(test.startswith(f"{folder}/") for folder in mirrored)}
    return tuple(sorted(mirrored | (modules - inside)))


def raised(classification: Classification, to: Level, reason: str) -> Classification:
    """The level a builder raises to, with the reason; never below the computed one."""
    if not reason.strip():
        message = "--raise needs --reason: say why the change asks more than its paths show."
        raise GateError(message)
    if to < classification.computed:
        message = f"the computed level {classification.computed.name} stands: --raise never lowers."
        raise GateError(message)
    return dataclasses.replace(classification, level=to, raised_because=reason)


def _git(repository: Path, *args: str) -> str | None:
    answer = capture([tool("git"), "-c", "core.quotePath=false", *args], cwd=repository)
    return answer.stdout if answer.returncode == 0 else None


def integration_base(repository: Path) -> str | None:
    """What HEAD is compared with: its merge base with the integration tip; at that tip itself,
    the first parent of its last merge. None when neither can be read."""
    base = _git(repository, "merge-base", INTEGRATION_REF, "HEAD")
    head = _git(repository, "rev-parse", "HEAD")
    if base is None or head is None:
        return None
    if base.strip() == head.strip():
        parent = _git(repository, "rev-parse", "HEAD^")
        return None if parent is None else parent.strip()
    return base.strip()


def read_change(base: str, repository: Path) -> Change:
    """HEAD's committed change against `base`, file by file, from one `git diff -U0`."""
    git_diff = ("diff", "-U0", "--no-renames", "--no-color", "--no-ext-diff", base, "HEAD")
    patch, head = _git(repository, *git_diff), _git(repository, "rev-parse", "HEAD")
    if patch is None or head is None:
        message = f"git could not diff HEAD against {base}"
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
    return Change(base, head.strip(), tuple(files))


def classified(repository: Path = ROOT) -> Classification | None:
    """HEAD's change against the integration tip, with the joined rules; None without a base."""
    base = integration_base(repository)
    if base is None:
        return None
    rules = PathRules.read(_git(repository, "show", f"{base}:{RISKS_FILE}") or "")
    rules = rules.joined(PathRules.read(_git(repository, "show", f"HEAD:{RISKS_FILE}") or ""))
    listing = _git(repository, "ls-tree", "-r", "--name-only", "HEAD", str(SERVER_TESTS)) or ""
    tests = frozenset(path.removeprefix("server/") for path in listing.splitlines())
    return classify(read_change(base, repository), rules, tests)


def packaged_in_full_gate() -> bool:
    """Whether a full gate runs the packaged stage; without a base, it does (fail closed)."""
    found = classified()
    return found is None or found.packaged_in_full_gate


def stages_at_tip() -> frozenset[Stage]:
    """The stages HEAD's paths select at a builder's tip; without a base, all of them."""
    found = classified()
    return frozenset(Stage) if found is None else found.stages_at_tip


_TIP_CHECKS: Final = "the static stage (`just gate --on linux`), the focused tests, the stages"
_ASPECTS: Final = ("Sol rounds", "Builder's checks at the merged tip", "Gate", "Walk", "Ships")
# What each level asks (§4.1), in the order of `_ASPECTS`.
DEPTHS: Final[Mapping[Level, tuple[str, str, str, str, str]]] = MappingProxyType(
    {
        Level.L0: (
            "none",
            "the leaves that read docs (`just check-agents-size`, `just check-code-map`)",
            "rides the next gated push; a batch of only L0 changes needs no gate",
            "none",
            "with the next push",
        ),
        Level.L1: (
            "one, covering all three jobs; a finding above a nit gets its fix and one narrow round",
            _TIP_CHECKS,
            "the batch's merge gate",
            "none (the merge gate's visible-ids run saves en and de screenshots)",
            "next batch",
        ),
        Level.L2: (
            "three: as it will merge, the merged part, the bigger picture",
            _TIP_CHECKS,
            "the batch's merge gate",
            "a web-app or Workflow change: a targeted walk of its features and Workflows",
            "next batch",
        ),
        Level.L3: (
            "three, extended to 5 while a blocker or should stays open",
            f"{_TIP_CHECKS}, each trigger's extra",
            "the batch's merge gate, unless an extra asks for more",
            "targeted; a batch with data, security or contract changes: a full walk before deploy",
            "next batch; gate runtime first, after its own full gate",
        ),
    }
)
# What each trigger adds (§4.2).
EXTRAS: Final[Mapping[Trigger, str]] = MappingProxyType(
    {
        Trigger.GATE_RUNTIME: "a full gate at the tip where it merges, shared by packages that "
        "land together",
        Trigger.STORED_DATA: "the upgrade proven on a disposable database: a fresh install at the "
        "05:30 group tip plus the RG load, then the package tip over it",
        Trigger.CONTRACT: "its consumers' tests by name, their owners told before the merge; "
        "compatibility stays the owner's decision, never the diff's",
        Trigger.SECURITY: "the 5-round budget",
        Trigger.CONCURRENCY: "the focused tests three times at 2 workers",
    }
)


def plan_text(found: Classification) -> str:
    """What `just gate --plan` prints."""
    change, triggers = found.change, found.triggers
    raised_note = f", raised from {found.computed.name}: {found.raised_because}"
    lines = [
        f"HEAD {change.head[:9]} against {change.base[:9]} ({INTEGRATION_REF} or its last merge): "
        f"{len(change.files)} paths, {found.hand_written_lines} hand-written lines.",
        f"Level {found.level.name}{raised_note if found.raised_because else ''}.",
        *(f"  {trigger}: {_listed(paths)}" for trigger, paths in triggers.items()),
    ]
    if Trigger.CONTRACT in triggers:
        lines.append("  An editorial-only ontology change is not told apart yet.")
    if found.dependency_floor:
        lines.append(f"  At least L2, a dependency change: {_listed(found.dependency_floor)}")
    tip, tests = found.stages_at_tip, found.focused_tests
    lines += [
        *(f"Stage at your tip, {stage}: {STAGE_COMMANDS[stage]}" for stage in sorted(tip)),
        *(["Stages at your tip: none."] if not tip else []),
        "Focused server tests: "
        + (f"`just gate --on docker-pytest --tests {' '.join(tests)}`" if tests else "none."),
        f"The merge gate {'runs' if found.packaged_in_full_gate else 'skips'} the packaged stage.",
        f"What {found.level.name} asks:",
        *(
            f"  {aspect}: {text}."
            for aspect, text in zip(_ASPECTS, DEPTHS[found.level], strict=True)
        ),
        *(f"  Extra for {trigger}: {EXTRAS[trigger]}." for trigger in triggers),
    ]
    return "\n".join(lines)


def _listed(paths: tuple[str, ...]) -> str:
    shown = ", ".join(paths[:5])
    return f"{shown} and {len(paths) - 5} more" if len(paths) > 5 else shown
