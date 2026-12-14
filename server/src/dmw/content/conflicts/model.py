"""Values of the conflict check: levels, rules, term changes, findings and runs (R-5)."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.ids import TypedIdentifier

if TYPE_CHECKING:
    from collections.abc import Mapping
    from datetime import datetime

    from dmw.content.ontology.model_graph import TermLabel
    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.kernel.config import ConflictRuleSettings
    from dmw.kernel.ids import ChangeSetId, ItemId
    from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef


class ConflictLevel(StrEnum):
    """Requirements §6.10, most severe first."""

    CONFLICT = "conflict"
    """Review needed: something the item relies on is gone or now contradicts it."""
    CHECK = "check"
    """Look at it: something the item relies on changed meaning, nothing is broken."""
    INFO = "info"
    """No action: the change touches nothing the item uses."""

    @property
    def severity(self) -> int:
        return _SEVERITY[self]


_SEVERITY: Final = {ConflictLevel.CONFLICT: 2, ConflictLevel.CHECK: 1, ConflictLevel.INFO: 0}


class TermChangeKind(StrEnum):
    REMOVED = "removed"
    RENAMED = "renamed"
    ADDED = "added"
    SIGNATURE_CHANGED = "signature_changed"
    HIERARCHY_CHANGED = "hierarchy_changed"
    WORDING_CHANGED = "label_changed"
    """Its labels, notes, examples or descriptions (`WORDING_PREDICATES`), nothing it means.
    Stored as `label_changed`, its name from before notes counted here."""
    DEFINITION_CHANGED = "definition_changed"
    OTHER_CHANGED = "other_changed"

    @property
    def changes_meaning(self) -> bool:
        """Whether what uses the term may now read it differently (reviews.md R-5)."""
        return self is not TermChangeKind.WORDING_CHANGED


class FindingKind(StrEnum):
    POSSIBLE_DUPLICATE = "possible_duplicate"
    """A new process item may duplicate a reusable existing item."""
    TERM_USED = "term_used"
    """A connected item uses a changed term."""
    UNUSED_TERM_CHANGED = "unused_term_changed"
    """A changed term no connected item uses."""
    CHECK_REGRESSED = "check_regressed"
    """A check passed at the base and fails at the head."""
    DERIVED_SOURCE_CHANGED = "derived_source_changed"
    """An artifact nobody keeps up to date is built from an item the change changes
    (ADR-0044): run what built it again after the merge."""


@dataclass(frozen=True, slots=True)
class ConflictRules:
    """The levels per finding, from `[content.conflict_rules]` (configuration, not code)."""

    rules_version: str
    term_levels: Mapping[TermChangeKind, ConflictLevel]
    check_regressed: ConflictLevel
    unused_term_changed: ConflictLevel

    def level_of(self, kinds: tuple[TermChangeKind, ...]) -> ConflictLevel | None:
        """The most severe level of the term's change kinds; none when only its wording
        changed, which tells nothing that uses it of a change."""
        levels = [self.term_levels[kind] for kind in kinds if kind.changes_meaning]
        return max(levels, key=lambda level: level.severity) if levels else None


@dataclass(frozen=True, slots=True)
class TermChange:
    """How one term changed between the base and the head model."""

    iri: str
    kinds: tuple[TermChangeKind, ...]
    labels: tuple[TermLabel, ...]
    """Its labels at the head, or at the base if it was removed, each with its language, so a
    view names the term in its reader's language."""
    renamed_to: str | None


@dataclass(frozen=True, slots=True)
class FindingItem:
    """The connected item a finding is about, at the head."""

    kind: ProjectItemKind
    item_id: ItemId
    name: str
    reference: VersionRef


@dataclass(frozen=True, slots=True)
class ConflictFinding:
    level: ConflictLevel
    kind: FindingKind
    item: FindingItem | None
    term: str | None
    term_change_kinds: tuple[TermChangeKind, ...]
    renamed_to: str | None
    via: VersionRef | None
    """For steps and Workflows: the pinned prompt or step that connects them."""
    check_id: str | None
    """For regressions: the check that now fails."""
    message: str | None = None


@dataclass(frozen=True, slots=True)
class TermDependent:
    """Work another module keeps that uses terms of a project's data model, such as an
    accepted result (module D's). A data-model change set's review lists it beside the
    connected items; it is read with the review, never stored with the check (#247)."""

    module: str
    kind: str
    identifier: str
    """The owning module's key for it: a result's key."""
    document: VersionRef
    """The document version it rests on, which names it on screen."""
    terms: frozenset[str]
    """The terms it uses among those asked for."""


@dataclass(frozen=True, slots=True)
class DependentFinding:
    """A dependent that uses a changed term, at the level the rules give that change. The
    unit a later re-check would queue; how that is stored is still open (#247)."""

    level: ConflictLevel
    dependent: TermDependent
    term: str
    term_change_kinds: tuple[TermChangeKind, ...]
    renamed_to: str | None


@dataclass(frozen=True, slots=True)
class ConflictOutcome:
    """What the pure check computes; the run adds where and when."""

    term_changes: tuple[TermChange, ...]
    findings: tuple[ConflictFinding, ...]
    """Sorted and bounded; the counts are complete."""
    counts: Mapping[ConflictLevel, int]
    regression_counts: Mapping[ConflictLevel, int] = field(default_factory=dict)
    """The checks that regressed among `counts`, by level; none in a run stored before
    they were counted apart."""

    def counts_besides_regressions(self) -> Mapping[ConflictLevel, int]:
        """The counts without the checks that regressed: the review list shows those once,
        through its check status (R-9)."""
        return {
            level: count - self.regression_counts.get(level, 0)
            for level, count in self.counts.items()
        }


@final
class ConflictCheckId(TypedIdentifier):
    """One run of the conflict check on one change-set head."""

    __slots__ = ()


@dataclass(frozen=True, slots=True)
class ConflictCheckRun:
    """One conflict check, for exactly one change-set head (reviews.md invariant 4)."""

    conflict_check_id: ConflictCheckId
    change_set_id: ChangeSetId
    version: CollectionVersionRef
    base_commit: GitObjectId
    ran_at: datetime
    rules: ConflictRules
    outcome: ConflictOutcome
    base_checked: bool
    """Whether check results of the base were there to find regressions."""

    @property
    def derived_artifacts(self) -> tuple[ItemId, ...]:
        """The artifacts it found built from what the change set changes: what a review
        offers to keep up to date (`maintain_offers.py`)."""
        return tuple(
            finding.item.item_id
            for finding in self.outcome.findings
            if finding.kind is FindingKind.DERIVED_SOURCE_CHANGED and finding.item is not None
        )


def conflict_rules_of(settings: ConflictRuleSettings) -> ConflictRules:
    """The rules of `[content.conflict_rules]` as the conflict check's values."""
    return ConflictRules(
        rules_version=settings.rules_version,
        term_levels={
            TermChangeKind.REMOVED: ConflictLevel(settings.term_removed),
            TermChangeKind.RENAMED: ConflictLevel(settings.term_renamed),
            TermChangeKind.SIGNATURE_CHANGED: ConflictLevel(settings.term_signature_changed),
            TermChangeKind.HIERARCHY_CHANGED: ConflictLevel(settings.term_hierarchy_changed),
            TermChangeKind.DEFINITION_CHANGED: ConflictLevel(settings.term_definition_changed),
            TermChangeKind.OTHER_CHANGED: ConflictLevel(settings.term_other_changed),
            TermChangeKind.ADDED: ConflictLevel(settings.term_added),
        },
        check_regressed=ConflictLevel(settings.check_regressed),
        unused_term_changed=ConflictLevel(settings.unused_term_changed),
    )
