# ruff: noqa: T201
"""Inside a proof's fleet job (proof.py): its named tests on the proof commit, then one verdict.
Red as expected only when every named test was found, ran and failed on its own. A pass, a skip,
an error (collection, import, setup; a vitest file that failed to load, which vitest's JUnit
report writes as a failure named after the file) or nothing found is not red (Johannes, 7 Nov
2026: each test fails with its own message, not a build error)."""

from __future__ import annotations

import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final
from xml.etree import ElementTree

import mongo_search

from .common import OUTCOME_REPORT, TEST_TIMEOUT_SECONDS, GateError, default_workers, run, tool
from .containers import Exchange, test_against_databases
from .plan import LANES, needs_web_packages
from .snapshot import install_node_packages, remove_tree

if TYPE_CHECKING:
    from collections.abc import Sequence

    from .phases import PhaseLog
    from .plan import GateUnit
    from .runs import GateRun

__all__ = ["OUTCOME_REPORT", "VITEST_REPORT", "ItemOutcome", "body", "judged", "steps"]

VITEST_REPORT: Final = ".gate-proof-vitest.xml"
# Each vitest run's report: the first is VITEST_REPORT, the others numbered after it.
VITEST_REPORTS: Final = ".gate-proof-vitest*.xml"
NODE_PACKAGES: Final = ("connector", "frontend")
# vitest's JUnit suite for errors no test owns.
UNHANDLED_SUITE: Final = "vitest unhandled errors"
VERDICT: Final = "red as expected: each named test failed on its own (listed above)"


@dataclass(frozen=True, slots=True)
class Case:
    """One test as its JUnit report names it, and how it ended."""

    package: str
    classname: str
    name: str
    outcome: str  # passed, failed, error or skipped
    message: str
    unhandled: bool = False  # vitest's error no test owns: it counts against each named test


@dataclass(frozen=True, slots=True)
class ItemOutcome:
    """A named test's verdict: red, or why not."""

    item: str
    red: bool
    why: str


def steps(unit: GateUnit) -> list[str]:
    named = ", ".join(unit.tests)
    return [
        f"the named tests on the proof commit: {named}",
        "vitest in each Node package named, its JUnit report kept; the server's named tests "
        "beside the run's own MongoDB stack, no rerun",
        "red only when every named test was found, ran and failed on its own",
    ]


def body(checkout: Path, phases: PhaseLog, *, unit: GateUnit, gate_run: GateRun) -> None:
    """Run the unit's named tests, print each item's verdict, and fail unless all are red."""
    items = unit.tests
    packages = [package for package in NODE_PACKAGES if any_in(items, package)]
    # A named server test that reads TypeScript needs the web app's packages too (plan.py).
    web = ["frontend"] if needs_web_packages(unit) and "frontend" not in packages else []
    if packages or web:
        with phases.phase("node-packages") as phase:
            install_node_packages(checkout, phase, packages=[*packages, *web])
    # vitest takes every CPU unless told the job's share, as the static lane tells it.
    environment = {**os.environ, "CHECK_WORKERS": str(unit.workers or default_workers())}
    for package in packages:
        vitest(checkout, package, vitest_runs(tool("npm"), items, package), phases, environment)
    if server := [item.removeprefix("server/") for item in items if item.startswith("server/")]:
        server_tests(checkout, server, unit, gate_run, phases)
    outcomes = judged(items, checkout)
    print("\nThe proof, test by test:")
    for outcome in outcomes:
        print(f"  {'red' if outcome.red else 'NOT RED':>7}  {outcome.item}: {outcome.why}")
    if not_red := [outcome.item for outcome in outcomes if not outcome.red]:
        message = f"not red as expected: {', '.join(not_red)}"
        raise GateError(message)


def any_in(items: Sequence[str], package: str) -> bool:
    return any(item.startswith(f"{package}/") for item in items)


def vitest_runs(npm: str, items: Sequence[str], package: str) -> list[list[str]]:
    """The vitest runs that run exactly what `items` name in `package` (Sol r1 S7, r2): one for
    the files named whole, and one for each file whose tests are named, matching each by its
    whole name (`-t`, against vitest 5's fullTestName: its suites joined by " > "); each writes a
    JUnit report of its own."""
    prefix = f"{package}/"
    pairs = [item.removeprefix(prefix).partition("::") for item in items if item.startswith(prefix)]
    whole = sorted({file for file, _, test in pairs if not test})
    named: dict[str, list[str]] = {}
    for file, _, test in pairs:
        if test and file not in whole:
            named.setdefault(file, []).append(test)
    selections: list[tuple[list[str], list[str]]] = [([], whole)] if whole else []
    selections += [(tests, [file]) for file, tests in sorted(named.items())]
    runs: list[list[str]] = []
    for number, (tests, files) in enumerate(selections):
        report = VITEST_REPORT if number == 0 else f".gate-proof-vitest-{number}.xml"
        argv = [npm, "exec", "--", "vitest", "run", "--reporter=default", "--reporter=junit"]
        argv.append(f"--outputFile.junit={report}")
        if tests:
            names = "|".join(re.sub(r"[\\^$.*+?()[\]{}|/]", r"\\\g<0>", test) for test in tests)
            argv += ["-t", f"(^| > )({names})$"]
        runs.append([*argv, *files])
    return runs


def vitest(
    checkout: Path,
    package: str,
    runs: list[list[str]],
    phases: PhaseLog,
    environment: dict[str, str],
) -> None:
    """The vitest `runs` (vitest_runs) in `package`; a failing run is what a proof expects, so
    only their reports say how they went."""
    folder = checkout / package
    for report in folder.glob(VITEST_REPORTS):
        report.unlink()
    with phases.phase(f"vitest-{package}") as phase:
        for argv in runs:
            try:
                run(argv, folder, environment, phase=phase)
            except GateError as ended:
                print(f"vitest in {package}: {ended}; its report judges.", flush=True)


def server_tests(
    checkout: Path, tests: list[str], unit: GateUnit, gate_run: GateRun, phases: PhaseLog
) -> None:
    """The named server tests beside the run's own MongoDB stack, in one process, no rerun."""
    temporary = Path(tempfile.gettempdir()) / gate_run.run_id
    pytest = [
        tool("uv"),
        *("run", "--no-sync", "--directory", "server", "pytest", "-q", "-rsx"),
        f"--junitxml={OUTCOME_REPORT}",
        *("-p", "no:cacheprovider"),
        f"--basetemp={temporary}",
        f"--override-ini=faulthandler_timeout={TEST_TIMEOUT_SECONDS}",
        "--override-ini=faulthandler_exit_on_timeout=true",
        *tests,
    ]
    exchange = Exchange.read((checkout / "compose.exchange.yml").read_text(encoding="utf-8"))
    profile = mongo_search.PROFILES[LANES[unit.lane].profile]
    try:
        test_against_databases(
            checkout,
            pytest,
            exchange,
            "",
            gate_run,
            phases,
            rerun=[],
            with_exchange=False,
            profile=profile,
            expect_failures=True,
        )
    finally:
        remove_tree(temporary)


def judged(items: Sequence[str], checkout: Path) -> list[ItemOutcome]:
    """Each named test's verdict from the JUnit reports the run left in `checkout`."""
    cases = cases_in(checkout / "server" / OUTCOME_REPORT, "server")
    for package in NODE_PACKAGES:
        for report in sorted((checkout / package).glob(VITEST_REPORTS)):
            cases += cases_in(report, package)
    return [judge(item, [case for case in cases if belongs(item, case)]) for item in items]


def cases_in(report: Path, package: str) -> list[Case]:
    """The tests a JUnit report names; none when there is no report to read."""
    try:
        root = ElementTree.parse(report).getroot()  # noqa: S314 - the run's own report
    except (OSError, ElementTree.ParseError):
        return []
    cases: list[Case] = []
    for suite in root.iter("testsuite"):
        unhandled = suite.get("name") == UNHANDLED_SUITE
        for case in suite.iter("testcase"):
            classname = (case.get("classname") or "").replace("\\", "/")
            name = case.get("name") or ""
            outcome, message = "passed", ""
            for child, word in (("error", "error"), ("failure", "failed"), ("skipped", "skipped")):
                if (found := case.find(child)) is not None:
                    outcome, message = word, found.get("message") or (found.text or "")
                    break
            # vitest writes a file that failed to load as a failure named after the file.
            loaded = package == "server" or not (unhandled or name == classname)
            if outcome == "failed" and not loaded:
                outcome = "error"
            cases.append(Case(package, classname, name, outcome, message, unhandled=unhandled))
    return cases


def belongs(item: str, case: Case) -> bool:
    """Whether `case` is one of the tests `item` names: its file, folder or `::test`."""
    file, _, test = item.partition("::")
    package, _, inner = file.partition("/")
    if case.package != package:
        return False
    if case.unhandled:
        return True  # an error no test owns counts against each named test of its package
    if package == "server":
        return in_pytest(inner, test, case)
    if case.classname != inner and not case.classname.startswith(f"{inner.rstrip('/')}/"):
        return False
    # The file's load failure belongs to each of its tests; vitest names a test by its suites.
    loading = case.name == case.classname
    return not test or loading or case.name == test or case.name.endswith(f" > {test}")


def in_pytest(path: str, test: str, case: Case) -> bool:
    """Whether a pytest `case` lies in `path` (under server/), or is its `::test`."""
    module = path.removesuffix(".py").replace("/", ".")
    if case.classname == "" and case.name == module:
        return True  # pytest's collection error of that module
    if case.classname != module and not case.classname.startswith(f"{module}."):
        return False
    if not test:
        return True
    *classes, function = test.split("::")
    named = case.name == function or case.name.startswith(f"{function}[")
    return case.classname == ".".join([module, *classes]) and named


def judge(item: str, cases: list[Case]) -> ItemOutcome:
    if not cases:
        return ItemOutcome(item, red=False, why="no test found: is its name right, did it load?")
    for outcome, word in (
        ("error", "error"),
        ("passed", "passed on the base"),
        ("skipped", "skipped"),
    ):
        if hit := [case for case in cases if case.outcome == outcome]:
            # 17 Nov: a file named whole ran a test already on the base; the new ones were red.
            hint = "; if those were on the base already, name the new tests with `::`"
            hint = hint if outcome == "passed" and "::" not in item else ""
            return ItemOutcome(item, red=False, why=f"{word}: {listed(hit)}{hint}")
    return ItemOutcome(item, red=True, why=f"{len(cases)} failed: {listed(cases)}")


def listed(cases: list[Case]) -> str:
    return "; ".join(f"{case.name}: {first_line(case.message)}" for case in cases)


def first_line(text: str) -> str:
    return next((line.strip() for line in text.splitlines() if line.strip()), "")
