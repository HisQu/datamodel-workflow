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

Test data (checks.md X-05) is held to the same ratchet, by check (the orchestrator's D-3,
30 Oct): an example whose expected violations held at the base and no longer hold at the head
was broken by the change, so its findings block. One that already failed at the base is
listed; one the base lacks or did not run is not compared.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.project.check_requests import check_key
from dmw.kernel.checks import CheckKind, CheckStatus, FindingSeverity

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Sequence

    from dmw.kernel.checks import CheckFinding, CheckResult
    from dmw.kernel.ids import ItemId

type ViolationIdentity = tuple[ItemId | str, str, str, str]

_BLANK_NODE: Final = re.compile(r"_:[A-Za-z0-9_.\-]+")


@dataclass(frozen=True, slots=True)
class ShapeViolation:
    """One violation at the head, with the shapes check that found it."""

    check_id: str
    check_title: str | None
    finding: CheckFinding


@dataclass(frozen=True, slots=True)
class ShapeViolations:
    """The head's shapes violations, split by whether its base had them."""

    introduced: tuple[ShapeViolation, ...]
    """Not at the base: they block the merge."""
    pre_existing: tuple[ShapeViolation, ...]
    """At the base already: listed, never blocking."""
    unlisted_introduced: int = 0
    """New violations the counts prove beyond the listed ones: they block too."""
    uncompared_check_ids: tuple[str, ...] = ()
    """Checks neither the lists nor the counts could compare with the base, or whose base did
    not run: they block nothing."""

    @property
    def blocks(self) -> bool:
        return bool(self.introduced) or self.unlisted_introduced > 0

    def __add__(self, other: ShapeViolations) -> ShapeViolations:
        """Both reports' splits: the model's and the process graph's."""
        return ShapeViolations(
            introduced=(*self.introduced, *other.introduced),
            pre_existing=(*self.pre_existing, *other.pre_existing),
            unlisted_introduced=self.unlisted_introduced + other.unlisted_introduced,
            uncompared_check_ids=(*self.uncompared_check_ids, *other.uncompared_check_ids),
        )


NO_SHAPE_VIOLATIONS = ShapeViolations(introduced=(), pre_existing=())


def compares_with_base(results: Iterable[CheckResult]) -> bool:
    """Whether a shapes check found a violation or test data failed: only then is the base
    compared."""
    return any(
        (result.kind is CheckKind.SHAPES and _violation_total(result) != 0)
        or (result.kind is CheckKind.TEST_DATA and result.status is CheckStatus.FAILED)
        for result in results
    )


def shape_violations(
    head: Sequence[CheckResult],
    base: Sequence[CheckResult],
    *,
    same_item: Callable[[str], str],
) -> ShapeViolations:
    """Split one report's shapes violations, the model's or the process graph's, against the
    same report at the base. `same_item` rewrites every item version IRI in a text to its
    item's IRI (`InstanceIris.without_versions`)."""
    base_stopped = any(
        result.kind is CheckKind.RUN and result.status is CheckStatus.CANNOT_RUN for result in base
    )
    base_by_check: dict[ItemId | str, list[CheckResult]] = {}
    for result in base:
        if result.kind is CheckKind.SHAPES:
            base_by_check.setdefault(check_key(result.check_id), []).append(result)
    introduced: list[ShapeViolation] = []
    pre_existing: list[ShapeViolation] = []
    unlisted = 0
    uncompared: list[str] = []
    for result in head:
        head_total = _violation_total(result)
        if result.kind is not CheckKind.SHAPES or head_total == 0:
            continue
        key = check_key(result.check_id)
        at_base = base_by_check.get(key, [])
        if base_stopped or any(r.status is CheckStatus.CANNOT_RUN for r in at_base):
            uncompared.append(result.check_id)
            continue
        base_totals = [_violation_total(base_result) for base_result in at_base]
        base_listed = sum(len(_listed_violations(r)) for r in at_base)
        # How many base violations the base's lists do not show: where a head violation the
        # lists lack may hide. Unknown for a cut list stored before the engine counted.
        hidden_at_base = (
            sum(t for t in base_totals if t is not None) - base_listed
            if None not in base_totals
            else None
        )
        remaining = Counter(
            _identity(key, finding, same_item)
            for base_result in at_base
            for finding in _listed_violations(base_result)
        )
        unmatched: list[ShapeViolation] = []
        for finding in _listed_violations(result):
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
        listed_whole = head_total == len(_listed_violations(result))
        if (
            not named
            and max(by_lists, by_counts) <= 0
            and not (listed_whole and hidden_at_base == 0)
        ):
            uncompared.append(result.check_id)
    return ShapeViolations(
        introduced=tuple(introduced),
        pre_existing=tuple(pre_existing),
        unlisted_introduced=unlisted,
        uncompared_check_ids=tuple(uncompared),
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


def _listed_violations(result: CheckResult) -> tuple[CheckFinding, ...]:
    if result.kind is not CheckKind.SHAPES:
        return ()
    return tuple(f for f in result.findings if f.severity is FindingSeverity.VIOLATION)


def _violation_total(result: CheckResult) -> int | None:
    """How many violations a shapes check found: the engine's count, or, for a run stored
    before it counted, the listed ones where the list is not cut; `None` if unknown."""
    if result.violation_count is not None:
        return result.violation_count
    listed = _listed_violations(result)
    cut = result.finding_count > len(result.findings) and len(listed) == len(result.findings)
    return None if cut else len(listed)


def _identity(
    key: ItemId | str, finding: CheckFinding, same_item: Callable[[str], str]
) -> ViolationIdentity:
    focus = finding.focus or ""
    message = same_item(finding.message)
    if _BLANK_NODE.fullmatch(focus):
        message = message.replace(focus, "_:").replace(focus.removeprefix("_:"), "_:")
        focus = "_:"
    return (key, same_item(focus), finding.rule or "", message)
