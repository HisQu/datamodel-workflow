"""Which shapes violations at a change set's head the change introduces (reviews.md R-3).

Johannes, 29 Oct (Q-40 revised): a SHACL violation blocks a merge; the change set is revised,
its shapes or its model. Only what the change brings blocks, as a ratchet: a violation the
base already had is listed and does not block, so a project is never stopped by data it
already holds. The comparison is pure; the service gathers the two check runs.

A violation is identified by its check's item (a check ID is the shapes item's `VersionRef`,
so a new version of the same shapes item is the same check), its focus, its rule and its
message, with every item version IRI read as its item's: a change that writes a new version
of an item does not make the violations the older version already had new. Blank node labels
are left out, since each check run gives its own. A violation counts once per occurrence (a
multiset). Only `sh:Violation` counts; warnings and infos never block, and neither do checks
that did not run (they need the acknowledgement, R-3).

The engine lists at most `maximum_findings_per_check` findings of a check, violations first.
Against a base whose violations are all listed, a listed head violation it lacks is new, and
blocks, even where the head's list is cut; the violations a cut head list hides can't be
judged, so such a check is also named as not compared. Against a base whose violations are
not all listed nothing can be judged: counts can't tell a new violation from a moved one. Such
a check is named as not compared and blocks nothing; its failing check needs the
acknowledgement, as before.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.project.check_requests import check_key
from dmw.kernel.checks import CheckKind, FindingSeverity

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Sequence

    from dmw.kernel.checks import CheckFinding, CheckResult
    from dmw.kernel.ids import ItemId

type ViolationIdentity = tuple[ItemId | str, str, str, str]

_BLANK_NODE_LABEL: Final = re.compile(r"_:[A-Za-z0-9_.\-]+")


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
    uncompared_check_ids: tuple[str, ...] = ()
    """Checks whose violations are not all listed, at the head or the base: not compared."""

    @property
    def blocks(self) -> bool:
        return bool(self.introduced)


NO_SHAPE_VIOLATIONS = ShapeViolations(introduced=(), pre_existing=())


def has_shape_violations(results: Iterable[CheckResult]) -> bool:
    """Whether any shapes check found a violation: only then is the base compared."""
    return any(_listed_violations(result) or _violations_unlisted(result) for result in results)


def shape_violations(
    head: Sequence[CheckResult],
    base: Sequence[CheckResult],
    *,
    same_item: Callable[[str], str],
) -> ShapeViolations:
    """Split the head's shapes violations against the base's. `same_item` rewrites every item
    version IRI in a text to its item's IRI (`InstanceIris.without_versions`)."""
    base_by_check: dict[ItemId | str, list[CheckResult]] = {}
    for result in base:
        if result.kind is CheckKind.SHAPES:
            base_by_check.setdefault(check_key(result.check_id), []).append(result)
    introduced: list[ShapeViolation] = []
    pre_existing: list[ShapeViolation] = []
    uncompared: list[str] = []
    for result in head:
        if result.kind is not CheckKind.SHAPES:
            continue
        violations = _listed_violations(result)
        if not violations and not _violations_unlisted(result):
            continue
        key = check_key(result.check_id)
        at_base = base_by_check.get(key, [])
        if _violations_unlisted(result) or any(map(_violations_unlisted, at_base)):
            uncompared.append(result.check_id)
        if any(map(_violations_unlisted, at_base)):
            continue
        remaining = Counter(
            _identity(key, finding, same_item)
            for base_result in at_base
            for finding in _listed_violations(base_result)
        )
        for finding in violations:
            violation = ShapeViolation(result.check_id, result.title, finding)
            identity = _identity(key, finding, same_item)
            if remaining[identity] > 0:
                remaining[identity] -= 1
                pre_existing.append(violation)
            else:
                introduced.append(violation)
    return ShapeViolations(
        introduced=tuple(introduced),
        pre_existing=tuple(pre_existing),
        uncompared_check_ids=tuple(uncompared),
    )


def _listed_violations(result: CheckResult) -> tuple[CheckFinding, ...]:
    if result.kind is not CheckKind.SHAPES:
        return ()
    return tuple(f for f in result.findings if f.severity is FindingSeverity.VIOLATION)


def _violations_unlisted(result: CheckResult) -> bool:
    """Whether violations may hide beyond the list: it is cut, and holds only violations,
    which the engine lists first."""
    return (
        result.kind is CheckKind.SHAPES
        and result.finding_count > len(result.findings)
        and all(f.severity is FindingSeverity.VIOLATION for f in result.findings)
    )


def _identity(
    key: ItemId | str, finding: CheckFinding, same_item: Callable[[str], str]
) -> ViolationIdentity:
    def stable(text: str) -> str:
        return _BLANK_NODE_LABEL.sub("_:", same_item(text))

    return (key, stable(finding.focus or ""), finding.rule or "", stable(finding.message))
