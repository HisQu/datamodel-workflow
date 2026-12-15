"""Findings and their levels, from term changes, item usages and check results (R-5). Pure.

One finding per connected item and changed term it uses; one per changed term nobody uses;
one per check that passed at the base and fails at the head; one per other module's
dependent and changed term it uses (`dependent_findings`). Levels come from the rules
only. Findings are sorted by level, item kind (examples first), item name and term.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.conflicts.model import (
    ConflictFinding,
    ConflictLevel,
    ConflictOutcome,
    DependentFinding,
    FindingKind,
)
from dmw.content.project.check_requests import check_key
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.checks import CheckStatus

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from dmw.content.conflicts.item_usage import ItemUsage
    from dmw.content.conflicts.model import (
        ConflictRules,
        FindingItem,
        TermChange,
        TermDependent,
    )
    from dmw.kernel.checks import CheckReport

_ITEM_KIND_ORDER: Final = (
    ProjectItemKind.FEW_SHOT_EXAMPLE,
    ProjectItemKind.COMPETENCY_QUESTION,
    ProjectItemKind.SHAPES,
    ProjectItemKind.DERIVATION_RULE,
    ProjectItemKind.LABEL_LIST,
    ProjectItemKind.ONTOLOGY_MODULE,
    ProjectItemKind.PROMPT,
    ProjectItemKind.SKILL,
    ProjectItemKind.TOOL,
    ProjectItemKind.STEP,
    ProjectItemKind.WORKFLOW,
    ProjectItemKind.ARTIFACT,
    ProjectItemKind.CAPABILITY_OVERRIDES,
)
"""Requirements FR-VERSION-5: few-shot examples first. Every item kind has a place."""


@dataclass(frozen=True, slots=True)
class CheckRegression:
    check_id: str
    item: FindingItem | None
    """The checked item at the head; `None` for the consistency checks."""


def check_regressions(
    base: CheckReport, head: CheckReport, item_of: Callable[[str], FindingItem | None]
) -> tuple[CheckRegression, ...]:
    """Checks that passed at the base and fail at the head, matched by item ID (a check ID
    is the checked item's `VersionRef`) or by the consistency checks' fixed IDs. `item_of`
    gives the item a head check ID names."""
    passed_at_base = {
        check_key(result.check_id) for result in base.results if result.status is CheckStatus.PASSED
    }
    regressions: list[CheckRegression] = []
    for result in head.results:
        if result.status is not CheckStatus.FAILED:
            continue
        key = check_key(result.check_id)
        if key in passed_at_base:
            item = item_of(result.check_id) if not isinstance(key, str) else None
            regressions.append(CheckRegression(check_id=result.check_id, item=item))
    return tuple(regressions)


def conflict_outcome(  # noqa: PLR0913 - the inputs and bounds of one pure check
    term_changes: Sequence[TermChange],
    usages: Sequence[ItemUsage],
    regressions: Sequence[CheckRegression],
    *,
    rules: ConflictRules,
    maximum_listed: int,
    additional_findings: Sequence[ConflictFinding] = (),
) -> ConflictOutcome:
    findings = list(additional_findings)
    # A term whose wording alone changed has no level: nothing is told of it.
    changes = {
        change.iri: (change, level)
        for change in term_changes
        if (level := rules.level_of(change.kinds)) is not None
    }
    used: set[str] = set()
    for usage in usages:
        for term in sorted(usage.terms):
            if term not in changes:
                continue
            change, level = changes[term]
            used.add(term)
            findings.append(
                ConflictFinding(
                    level=level,
                    kind=FindingKind.TERM_USED,
                    item=usage.item,
                    term=term,
                    term_change_kinds=change.kinds,
                    renamed_to=change.renamed_to,
                    via=usage.via.get(term),
                    check_id=None,
                )
            )
    findings.extend(
        ConflictFinding(
            level=rules.unused_term_changed,
            kind=FindingKind.UNUSED_TERM_CHANGED,
            item=None,
            term=change.iri,
            term_change_kinds=change.kinds,
            renamed_to=change.renamed_to,
            via=None,
            check_id=None,
        )
        for change, _ in changes.values()
        if change.iri not in used
    )
    findings.extend(
        ConflictFinding(
            level=rules.check_regressed,
            kind=FindingKind.CHECK_REGRESSED,
            item=regression.item,
            term=None,
            term_change_kinds=(),
            renamed_to=None,
            via=None,
            check_id=regression.check_id,
        )
        for regression in regressions
    )
    findings.sort(key=_finding_sort_key)
    counts = {
        level: sum(1 for finding in findings if finding.level is level) for level in ConflictLevel
    }
    regression_counts = {
        level: sum(
            1
            for finding in findings
            if finding.level is level and finding.kind is FindingKind.CHECK_REGRESSED
        )
        for level in ConflictLevel
    }
    return ConflictOutcome(
        term_changes=tuple(term_changes),
        findings=tuple(findings[:maximum_listed]),
        counts=counts,
        regression_counts={level: count for level, count in regression_counts.items() if count},
    )


def dependent_findings(
    term_changes: Sequence[TermChange],
    dependents: Sequence[TermDependent],
    *,
    rules: ConflictRules,
) -> tuple[DependentFinding, ...]:
    """One finding per dependent and changed term it uses, at the level of that term's
    change, as for a connected item; most severe first, then by dependent and term."""
    changes = {change.iri: change for change in term_changes}
    findings = [
        DependentFinding(
            level=level,
            dependent=dependent,
            term=term,
            term_change_kinds=change.kinds,
            renamed_to=change.renamed_to,
        )
        for dependent in dependents
        for term in sorted(dependent.terms)
        if (change := changes.get(term)) is not None
        and (level := rules.level_of(change.kinds)) is not None
    ]
    findings.sort(
        key=lambda finding: (
            -finding.level.severity,
            finding.dependent.module,
            finding.dependent.kind,
            finding.dependent.identifier,
            finding.term,
        )
    )
    return tuple(findings)


def findings_beside(
    outcome: ConflictOutcome, dependents: Sequence[DependentFinding]
) -> tuple[ConflictFinding, ...]:
    """The run's findings as listed beside these dependents: a changed term a dependent
    uses is no longer one that nothing uses."""
    used = {finding.term for finding in dependents}
    return tuple(
        finding
        for finding in outcome.findings
        if finding.kind is not FindingKind.UNUSED_TERM_CHANGED or finding.term not in used
    )


def _finding_sort_key(finding: ConflictFinding) -> tuple[int, int, str, str, str]:
    item = finding.item
    kind_rank = _ITEM_KIND_ORDER.index(item.kind) if item is not None else len(_ITEM_KIND_ORDER)
    return (
        -finding.level.severity,
        kind_rank,
        item.name.casefold() if item is not None else "",
        finding.term or "",
        finding.check_id or "",
    )
