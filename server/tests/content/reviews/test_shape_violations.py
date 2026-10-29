"""Which shapes violations a change introduces (reviews.md R-3; Q-40 revised 29 Oct): only
those its base did not have block a merge, so a project is never stopped by what it already
holds. The pure comparison; fictional IRIs only."""

from __future__ import annotations

from typing import Final

from dmw.content.reviews.shape_violations import shape_violations
from dmw.kernel.checks import (
    CannotRunReason,
    CheckFinding,
    CheckKind,
    CheckResult,
    CheckStatus,
    FindingSeverity,
)
from dmw.kernel.ids import ItemId
from dmw.kernel.instance_iris import InstanceIris
from dmw.kernel.refs import GitObjectId, VersionRef

IRIS: Final = InstanceIris("https://dmw.example.invalid/id")
SHAPES: Final = ItemId.generate()
PROMPT: Final = ItemId.generate()
OLD: Final = GitObjectId("1" * 40)
NEW: Final = GitObjectId("2" * 40)
MIN_COUNT: Final = "sh:MinCountConstraintComponent"


def _version(item: ItemId, blob: GitObjectId) -> str:
    return f"<{IRIS.item_version(VersionRef(item_id=item, version=blob)).value}>"


def _finding(
    focus: str, message: str = "every version has a description", *, severity: FindingSeverity
) -> CheckFinding:
    return CheckFinding(
        message=message, severity=severity, focus=focus, rule=MIN_COUNT, involved_triples=()
    )


def _violation(focus: str, message: str = "every version has a description") -> CheckFinding:
    return _finding(focus, message, severity=FindingSeverity.VIOLATION)


def _shapes(
    *findings: CheckFinding,
    shapes_version: GitObjectId = OLD,
    shapes_item: ItemId = SHAPES,
    finding_count: int | None = None,
) -> CheckResult:
    failed = any(finding.severity is FindingSeverity.VIOLATION for finding in findings)
    return CheckResult(
        check_id=str(VersionRef(item_id=shapes_item, version=shapes_version)),
        kind=CheckKind.SHAPES,
        status=CheckStatus.FAILED if failed else CheckStatus.PASSED,
        summary="",
        cannot_run_reason=None,
        findings=findings,
        finding_count=len(findings) if finding_count is None else finding_count,
        solution_count=None,
        title="Fictional process shapes",
    )


def test_a_violation_the_base_had_is_listed_and_never_blocks() -> None:
    # The prompt's new version has the description problem its old version had: the change
    # rewrote the item, it did not bring the violation (the version IRI is read as the item's).
    old, new = _version(PROMPT, OLD), _version(PROMPT, NEW)

    split = shape_violations(
        [_shapes(_violation(new), shapes_version=NEW)],
        [_shapes(_violation(old))],
        same_item=IRIS.without_versions,
    )

    assert not split.blocks
    assert [violation.finding.focus for violation in split.pre_existing] == [new]


def test_a_violation_the_base_did_not_have_blocks_and_is_named() -> None:
    other = ItemId.generate()
    split = shape_violations(
        [_shapes(_violation(_version(PROMPT, NEW)), _violation(_version(other, NEW)))],
        [_shapes(_violation(_version(PROMPT, OLD)))],
        same_item=IRIS.without_versions,
    )

    assert split.blocks
    assert [violation.finding.focus for violation in split.introduced] == [_version(other, NEW)]
    assert split.introduced[0].check_title == "Fictional process shapes"
    assert len(split.pre_existing) == 1


def test_a_violation_counts_per_occurrence() -> None:
    # Twice at the head where the base had it once: one of them is new.
    focus = _version(PROMPT, OLD)
    split = shape_violations(
        [_shapes(_violation(focus), _violation(focus))],
        [_shapes(_violation(focus))],
        same_item=IRIS.without_versions,
    )

    assert (len(split.introduced), len(split.pre_existing)) == (1, 1)


def test_a_violation_on_a_blank_node_is_the_same_whatever_its_label() -> None:
    # Each check run labels blank nodes anew.
    split = shape_violations(
        [_shapes(_violation("_:b7", "no name on _:b7"))],
        [_shapes(_violation("_:n41", "no name on _:n41"))],
        same_item=IRIS.without_versions,
    )

    assert not split.blocks


def test_warnings_infos_and_checks_that_did_not_run_never_block() -> None:
    focus = _version(PROMPT, NEW)
    not_run = CheckResult(
        check_id=str(VersionRef(item_id=ItemId.generate(), version=NEW)),
        kind=CheckKind.SHAPES,
        status=CheckStatus.CANNOT_RUN,
        summary="",
        cannot_run_reason=CannotRunReason.TIME_LIMIT_EXCEEDED,
        findings=(),
        finding_count=0,
        solution_count=None,
    )
    split = shape_violations(
        [
            _shapes(
                _finding(focus, severity=FindingSeverity.WARNING),
                _finding(focus, severity=FindingSeverity.INFO),
            ),
            not_run,
        ],
        [],
        same_item=IRIS.without_versions,
    )

    assert not split.blocks
    assert split.pre_existing == ()


def test_a_violation_that_was_a_warning_at_the_base_is_new() -> None:
    # A shape that turns a warning into a violation where the change touches an item
    # (PS-7, PS-13, PS-14) means the change must fix it: the base had no violation.
    focus = _version(PROMPT, OLD)
    split = shape_violations(
        [_shapes(_violation(focus))],
        [_shapes(_finding(focus, severity=FindingSeverity.WARNING))],
        same_item=IRIS.without_versions,
    )

    assert split.blocks


def test_the_violations_of_shapes_the_change_adds_are_new() -> None:
    # A new shapes item, or a library version that brings one, finds what its base never
    # checked: the change set is revised, its shapes or its model.
    split = shape_violations(
        [_shapes(_violation(_version(PROMPT, OLD)), shapes_item=ItemId.generate())],
        [_shapes()],
        same_item=IRIS.without_versions,
    )

    assert split.blocks


def test_a_check_whose_violations_are_cut_is_not_compared() -> None:
    # The engine lists violations first and at most so many findings. Where the list holds
    # only violations and is cut, at the head or the base, more may hide, and counts can't
    # tell a new violation from a moved one: the check is named, compared with nothing, and
    # blocks nothing; its failing check needs the acknowledgement (Sol R1 S1).
    listed = tuple(_violation(_version(ItemId.generate(), NEW)) for _ in range(2))
    cut_head = _shapes(*listed, finding_count=3)
    whole_base = _shapes(listed[0])

    at_head = shape_violations([cut_head], [whole_base], same_item=IRIS.without_versions)
    at_base = shape_violations(
        [_shapes(*listed)], [_shapes(listed[0], finding_count=5)], same_item=IRIS.without_versions
    )

    # Against the whole base, the listed head violation it lacks is new: it blocks.
    assert [v.finding for v in at_head.introduced] == [listed[1]]
    assert at_head.uncompared_check_ids == (cut_head.check_id,)
    # Against a cut base nothing can be judged.
    assert not at_base.blocks
    assert at_base.uncompared_check_ids == (cut_head.check_id,)
    assert at_base.introduced == at_base.pre_existing == ()


def test_a_clean_base_never_lets_a_cut_list_of_new_violations_through() -> None:
    # Sol R2 S1's witness: a clean base, more new violations than the engine lists.
    many = tuple(_violation(_version(ItemId.generate(), NEW)) for _ in range(3))

    split = shape_violations(
        [_shapes(*many, finding_count=101)], [_shapes()], same_item=IRIS.without_versions
    )

    assert split.blocks
    assert len(split.introduced) == 3


def test_a_new_warning_beyond_a_full_list_of_old_violations_blocks_nothing() -> None:
    # Sol R1 S1's first witness: the base's violations unchanged, one new warning; the head's
    # list is cut only by findings that are no violations.
    old = tuple(_violation(_version(ItemId.generate(), OLD)) for _ in range(2))
    head = _shapes(
        *old, _finding(_version(PROMPT, NEW), severity=FindingSeverity.WARNING), finding_count=4
    )

    split = shape_violations([head], [_shapes(*old)], same_item=IRIS.without_versions)

    assert not split.blocks
    assert split.uncompared_check_ids == ()


def test_without_versions_reads_every_version_iri_as_its_items() -> None:
    step = f"{IRIS.item_version(VersionRef(item_id=PROMPT, version=NEW)).value}/steps/plan"

    assert IRIS.without_versions(f"<{step}> pins {_version(PROMPT, OLD)}") == (
        f"<{IRIS.item(PROMPT).value}/steps/plan> pins <{IRIS.item(PROMPT).value}>"
    )
