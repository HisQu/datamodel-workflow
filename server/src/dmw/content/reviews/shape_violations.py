"""Which shapes violations at a change set's head the change introduces (reviews.md R-3).

Johannes, 29 Oct (Q-40 revised): a SHACL violation blocks a merge; the change set is revised,
its shapes or its model. Only what the change brings blocks, as a ratchet: a violation the
base already had is listed and does not block, so a project is never stopped by data it
already holds. The comparison is pure; the service gathers the two check runs.

A violation is identified by its check's item (a check ID is the shapes item's `VersionRef`,
so a new version of the same shapes item is the same check), its focus, its rule and its
message, with every item version IRI read as its item's: a change that writes a new version
of an item does not make the violations the older version already had new. A focus that is a
blank node is read without its label, in the message too, since each check run gives its own.
A violation counts once per occurrence (a multiset). Only `sh:Violation` counts; warnings and
infos never block, and neither do checks that did not run (they need the acknowledgement,
R-3).

The engine lists at most `maximum_findings_per_check` findings of a check, violations first,
and counts every violation (`CheckResult.violation_count`). A listed head violation that a
fully listed base lacks is new. Beyond the lists the counts decide: a head with more
violations than its base has at least that many new ones, whatever the lists show. What
neither can decide is named as not compared and blocks nothing; its failing check needs the
acknowledgement, as before. So does a check whose base did not run.

Warnings and infos are split by the same rule (`ShapeViolations.non_blocking`), so a review
says which of them the change brought and which were already there (Johannes, 3 Dec 12:05,
on warnings shown without their cause: "some of these warnigns do not make sense and are not
actionable"). They never block. Their total is the check's finding count less its violations.

A finding about a term an upstream owner brings in this change (`pin_brought_terms`: a pin the
change adds or moves, such as a third-party vocabulary the project now holds) is that owner's:
it is listed apart (`upstream`) and never counts as introduced, so holding a vocabulary never
blocks on the vocabulary's own faults (package ontology-imports; the orchestrator's decision
of 10 Dec, built provisionally, awaiting acceptance). They are set apart at the head and the base
alike, so the counts compare the rest. Only listed findings can be set apart: in a list the
engine cut, the counts still decide, and an unlisted finding blocks as before.

Test data (checks.md X-05) is held to the same ratchet, by check (the orchestrator's D-3,
30 Oct): an example whose expected violations held at the base and no longer hold at the head
was broken by the change, so its findings block. One that already failed at the base is
listed; one the base lacks or did not run is not compared.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final, Self, override

from dmw.content.project.check_requests import check_key
from dmw.kernel.checks import CheckKind, CheckStatus, FindingSeverity

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Iterable, Sequence

    from dmw.kernel.checks import CheckFinding, CheckResult
    from dmw.kernel.ids import ItemId

type ViolationIdentity = tuple[ItemId | str, str, str, str, FindingSeverity]

_BLANK_NODE: Final = re.compile(r"_:[A-Za-z0-9_.\-]+")


@dataclass(frozen=True, slots=True)
class ShapeViolation:
    """One finding at the head, with the shapes check that found it: a violation, or in
    `ShapeViolations.non_blocking` a warning or info."""

    check_id: str
    check_title: str | None
    finding: CheckFinding


@dataclass(frozen=True, slots=True)
class FindingSplit:
    """The head's findings of one kind, split by whether its base had them."""

    introduced: tuple[ShapeViolation, ...]
    """Not at the base: the change brought them."""
    pre_existing: tuple[ShapeViolation, ...]
    """At the base already."""
    upstream: tuple[ShapeViolation, ...] = ()
    """About a term an upstream owner brings in this change: theirs, never blocking."""
    unlisted_introduced: int = 0
    """New findings the counts prove beyond the listed ones."""
    uncompared_check_ids: tuple[str, ...] = ()
    """Checks neither the lists nor the counts could compare with the base, or whose base did
    not run."""

    def __add__(self, other: Self) -> Self:
        """Both reports' splits: the model's and the process graph's."""
        return replace(
            self,
            introduced=(*self.introduced, *other.introduced),
            pre_existing=(*self.pre_existing, *other.pre_existing),
            upstream=(*self.upstream, *other.upstream),
            unlisted_introduced=self.unlisted_introduced + other.unlisted_introduced,
            uncompared_check_ids=(*self.uncompared_check_ids, *other.uncompared_check_ids),
        )


NO_FINDINGS = FindingSplit(introduced=(), pre_existing=())


@dataclass(frozen=True, slots=True)
class ShapeViolations(FindingSplit):
    """The head's shapes violations, split by whether its base had them: the new ones block
    the merge, the ones already there never do. Beside them its warnings and infos, split by
    the same rule, which never block."""

    non_blocking: FindingSplit = NO_FINDINGS

    @property
    def blocks(self) -> bool:
        return bool(self.introduced) or self.unlisted_introduced > 0

    @override
    def __add__(self, other: Self) -> Self:
        return replace(
            FindingSplit.__add__(self, other), non_blocking=self.non_blocking + other.non_blocking
        )


NO_SHAPE_VIOLATIONS = ShapeViolations(introduced=(), pre_existing=())


def compares_with_base(results: Iterable[CheckResult]) -> bool:
    """Whether a shapes check found anything, a warning or info included, or test data
    failed: only then is the base compared."""
    return any(
        (result.kind is CheckKind.SHAPES and result.finding_count != 0)
        or (result.kind is CheckKind.TEST_DATA and result.status is CheckStatus.FAILED)
        for result in results
    )


def shape_violations(
    head: Sequence[CheckResult],
    base: Sequence[CheckResult],
    *,
    same_item: Callable[[str], str],
    upstream_terms: Collection[str] = frozenset(),
) -> ShapeViolations:
    """Split one report's shapes violations, the model's or the process graph's, against the
    same report at the base. `same_item` rewrites every item version IRI in a text to its
    item's IRI (`InstanceIris.without_versions`); a finding whose focus is one of
    `upstream_terms` is set apart as the upstream owner's."""
    head, upstream = _upstream_apart(head, upstream_terms)
    # The base loses the same findings, so the counts compare what is left on both sides.
    base, _ = _upstream_apart(base, upstream_terms)
    base_stopped = any(
        result.kind is CheckKind.RUN and result.status is CheckStatus.CANNOT_RUN for result in base
    )
    base_by_check: dict[ItemId | str, list[CheckResult]] = {}
    for result in base:
        if result.kind is CheckKind.SHAPES:
            base_by_check.setdefault(check_key(result.check_id), []).append(result)
    violations = _split(head, base_by_check, base_stopped, same_item, blocking=True)
    non_blocking = _split(head, base_by_check, base_stopped, same_item, blocking=False)
    return ShapeViolations(
        introduced=violations.introduced,
        pre_existing=violations.pre_existing,
        upstream=tuple(entry for entry in upstream if _blocking(entry.finding)),
        unlisted_introduced=violations.unlisted_introduced,
        uncompared_check_ids=violations.uncompared_check_ids,
        non_blocking=replace(
            non_blocking,
            upstream=tuple(entry for entry in upstream if not _blocking(entry.finding)),
        ),
    )


def _upstream_apart(
    head: Sequence[CheckResult], upstream_terms: Collection[str]
) -> tuple[tuple[CheckResult, ...], tuple[ShapeViolation, ...]]:
    """`head` without the listed shapes findings whose focus is an upstream term, its counts
    lowered by as many, and those findings."""
    foci = {f"<{iri}>" for iri in upstream_terms}
    if not foci:
        return tuple(head), ()
    kept: list[CheckResult] = []
    apart: list[ShapeViolation] = []
    for result in head:
        theirs = [f for f in result.findings if result.kind is CheckKind.SHAPES and f.focus in foci]
        if not theirs:
            kept.append(result)
            continue
        apart.extend(ShapeViolation(result.check_id, result.title, f) for f in theirs)
        violations = sum(1 for f in theirs if _blocking(f))
        kept.append(
            replace(
                result,
                findings=tuple(f for f in result.findings if f not in theirs),
                finding_count=result.finding_count - len(theirs),
                violation_count=(
                    None if result.violation_count is None else result.violation_count - violations
                ),
            )
        )
    return tuple(kept), tuple(apart)


def _blocking(finding: CheckFinding) -> bool:
    return finding.severity is FindingSeverity.VIOLATION


def _split(
    head: Sequence[CheckResult],
    base_by_check: dict[ItemId | str, list[CheckResult]],
    base_stopped: bool,  # noqa: FBT001 - read once from the base
    same_item: Callable[[str], str],
    *,
    blocking: bool,
) -> FindingSplit:
    """The head's violations (`blocking`) or its warnings and infos, against the base's."""
    introduced: list[ShapeViolation] = []
    pre_existing: list[ShapeViolation] = []
    unlisted = 0
    uncompared: list[str] = []
    for result in head:
        head_total = _total(result, blocking=blocking)
        if result.kind is not CheckKind.SHAPES or head_total == 0:
            continue
        key = check_key(result.check_id)
        at_base = base_by_check.get(key, [])
        if base_stopped or any(r.status is CheckStatus.CANNOT_RUN for r in at_base):
            uncompared.append(result.check_id)
            continue
        base_totals = [_total(base_result, blocking=blocking) for base_result in at_base]
        base_listed = sum(len(_listed(r, blocking=blocking)) for r in at_base)
        # How many base findings the base's lists do not show: where a head finding the
        # lists lack may hide. Unknown for a cut list stored before the engine counted.
        hidden_at_base = (
            sum(t for t in base_totals if t is not None) - base_listed
            if None not in base_totals
            else None
        )
        remaining = Counter(
            _identity(key, finding, same_item)
            for base_result in at_base
            for finding in _listed(base_result, blocking=blocking)
        )
        unmatched: list[ShapeViolation] = []
        for finding in _listed(result, blocking=blocking):
            violation = ShapeViolation(result.check_id, result.title, finding)
            identity = _identity(key, finding, same_item)
            if remaining[identity] > 0:
                remaining[identity] -= 1
                pre_existing.append(violation)
            else:
                unmatched.append(violation)
        # Two lower bounds on the new ones: the listed ones the base's hidden part cannot
        # hold, and the head's surplus over the base. Named only where the base hides none.
        by_lists = 0 if hidden_at_base is None else max(0, len(unmatched) - hidden_at_base)
        by_counts = (
            head_total - sum(t for t in base_totals if t is not None)
            if head_total is not None and None not in base_totals
            else 0
        )
        named = unmatched if hidden_at_base == 0 else []
        introduced.extend(named)
        unlisted += max(0, by_lists, by_counts) - len(named)
        listed_whole = head_total == len(_listed(result, blocking=blocking))
        if (
            not named
            and max(by_lists, by_counts) <= 0
            and not (listed_whole and hidden_at_base == 0)
        ):
            uncompared.append(result.check_id)
    return FindingSplit(
        introduced=tuple(introduced),
        pre_existing=tuple(pre_existing),
        unlisted_introduced=unlisted,
        uncompared_check_ids=tuple(uncompared),
    )


def brought_by_data(
    head: Sequence[CheckResult], model: Sequence[CheckResult]
) -> tuple[CheckResult, ...]:
    """`head`, the checks of instance data with its data model, with each shapes check's
    warnings and infos narrowed to those the data brought: compared with the same check of
    the data model alone (`model`), by the review's rule above. A warning the data model has
    without the data is the data model's own (its terms, its labels): counted in the summary,
    not listed. Violations, the status and the acceptance gate stay as the engine gave them
    (K-9): a finding's identity can match two constraints, so no refusal rests on it (Sol r1).
    Only where both lists are whole is a check narrowed; else it stays as it is."""
    return tuple(_brought(result, model) for result in head)


def _brought(result: CheckResult, model: Sequence[CheckResult]) -> CheckResult:
    key = check_key(result.check_id)
    at_model = [r for r in model if r.kind is CheckKind.SHAPES and check_key(r.check_id) == key]
    if (
        result.kind is not CheckKind.SHAPES
        or result.status not in {CheckStatus.PASSED, CheckStatus.FAILED}
        or not _whole(result)
        or len(at_model) != 1
        or not _whole(at_model[0])
    ):
        return result
    split = shape_violations((result,), at_model, same_item=lambda text: text).non_blocking
    if not split.pre_existing:
        return result
    inherited = Counter(entry.finding for entry in split.pre_existing)
    findings: list[CheckFinding] = []
    for finding in result.findings:  # in the engine's order, violations first
        if inherited[finding] > 0:
            inherited[finding] -= 1
        else:
            findings.append(finding)
    kept = Counter(finding.severity for finding in findings)
    violations = kept[FindingSeverity.VIOLATION]
    summary = (
        f"{_counted(violations, 'violation')} of the shapes."
        if violations
        else "This data conforms to the shapes."
    )
    others = [
        _counted(kept[severity], noun)
        for severity, noun in ((FindingSeverity.WARNING, "warning"), (FindingSeverity.INFO, "info"))
        if kept[severity]
    ]
    if others:
        summary += f" Not blocking: {', '.join(others)}."
    models = _counted(len(split.pre_existing), "more warning or info", "more warnings or infos")
    return replace(
        result,
        summary=f"{summary} {models} the data model has without this data: the Data model page"
        " lists them.",
        findings=tuple(findings),
        finding_count=len(findings),
    )


def _counted(count: int, noun: str, nouns: str | None = None) -> str:
    return f"{count} {noun if count == 1 else nouns or noun + 's'}"


def _whole(result: CheckResult) -> bool:
    """Whether a check ran to its end and lists every finding it counted."""
    return result.status is not CheckStatus.CANNOT_RUN and result.finding_count == len(
        result.findings
    )


def broken_test_data(head: Sequence[CheckResult], base: Sequence[CheckResult]) -> ShapeViolations:
    """Split one report's failing test data against the same report at the base (D-3)."""
    base_stopped = any(
        result.kind is CheckKind.RUN and result.status is CheckStatus.CANNOT_RUN for result in base
    )
    at_base = {
        check_key(result.check_id): result.status
        for result in base
        if result.kind is CheckKind.TEST_DATA
    }
    introduced: list[ShapeViolation] = []
    pre_existing: list[ShapeViolation] = []
    unlisted = 0
    uncompared: list[str] = []
    for result in head:
        if result.kind is not CheckKind.TEST_DATA or result.status is not CheckStatus.FAILED:
            continue
        listed = [ShapeViolation(result.check_id, result.title, f) for f in result.findings]
        match None if base_stopped else at_base.get(check_key(result.check_id)):
            case CheckStatus.PASSED:
                introduced.extend(listed)
                # A failing check lists at least one finding; the count holds the rest.
                unlisted += max(result.finding_count - len(listed), 0 if listed else 1)
            case CheckStatus.FAILED:
                pre_existing.extend(listed)
            case _:
                uncompared.append(result.check_id)
    return ShapeViolations(
        introduced=tuple(introduced),
        pre_existing=tuple(pre_existing),
        unlisted_introduced=unlisted,
        uncompared_check_ids=tuple(uncompared),
    )


def _listed(result: CheckResult, *, blocking: bool) -> tuple[CheckFinding, ...]:
    """A shapes check's listed violations (`blocking`), or its listed warnings and infos."""
    if result.kind is not CheckKind.SHAPES:
        return ()
    return tuple(
        f for f in result.findings if (f.severity is FindingSeverity.VIOLATION) is blocking
    )


def _total(result: CheckResult, *, blocking: bool) -> int | None:
    """How many violations (`blocking`), or warnings and infos, a shapes check found: from
    the engine's violation count, or, for a run stored before it counted, from its list.
    Violations come first, so a list that shows one other finding shows every violation;
    only a cut list of violations alone leaves both totals unknown (`None`)."""
    if result.violation_count is not None:
        return result.violation_count if blocking else result.finding_count - result.violation_count
    listed_violations = len(_listed(result, blocking=True))
    if result.finding_count > len(result.findings) and listed_violations == len(result.findings):
        return None
    return listed_violations if blocking else result.finding_count - listed_violations


def _identity(
    key: ItemId | str, finding: CheckFinding, same_item: Callable[[str], str]
) -> ViolationIdentity:
    focus = finding.focus or ""
    message = same_item(finding.message)
    if _BLANK_NODE.fullmatch(focus):
        message = message.replace(focus, "_:").replace(focus.removeprefix("_:"), "_:")
        focus = "_:"
    # Severity too: a warning never takes the base match of an info on the same node (Sol r1).
    return (key, same_item(focus), finding.rule or "", message, finding.severity)
