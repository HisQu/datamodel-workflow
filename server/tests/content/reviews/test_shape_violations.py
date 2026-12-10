"""Which shapes violations a change introduces (reviews.md R-3; Q-40 revised 29 Oct): only
those its base did not have block a merge, so a project is never stopped by what it already
holds. The pure comparison; fictional IRIs only."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Final

import pytest

from dmw.content.domain.project_items import CheckRun, CheckRunId
from dmw.content.reviews.rules import merge_blocks
from dmw.content.reviews.shape_violations import compares_with_base, shape_violations
from dmw.kernel.checks import (
    CannotRunReason,
    CheckFinding,
    CheckKind,
    CheckReport,
    CheckResult,
    CheckStatus,
    FindingSeverity,
)
from dmw.kernel.ids import ChangeSetId, CollectionId, ItemId
from dmw.kernel.instance_iris import InstanceIris
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef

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
    violation_count: int | None = None,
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
        violation_count=violation_count,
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


OTHER_ITEM: Final = ItemId.generate()


@pytest.mark.parametrize(
    ("heads", "bases", "introduced"),
    [
        (
            [_shapes(_violation(_version(PROMPT, NEW)), _violation(_version(OTHER_ITEM, NEW)))],
            [_shapes(_violation(_version(PROMPT, OLD)))],
            [_version(OTHER_ITEM, NEW)],
        ),
        # A shape that turns a warning into a violation where the change touches an item
        # (PS-7, PS-13, PS-14) means the change must fix it: the base had no violation.
        (
            [_shapes(_violation(_version(PROMPT, OLD)))],
            [_shapes(_finding(_version(PROMPT, OLD), severity=FindingSeverity.WARNING))],
            None,
        ),
        # A new shapes item, or a library version that brings one, finds what its base never
        # checked: the change set is revised, its shapes or its model.
        (
            [_shapes(_violation(_version(PROMPT, OLD)), shapes_item=ItemId.generate())],
            [_shapes()],
            None,
        ),
    ],
    ids=["a new focus", "a warning at the base", "shapes the change adds"],
)
def test_a_violation_the_base_did_not_have_blocks_and_is_named(
    heads: list[CheckResult], bases: list[CheckResult], introduced: list[str] | None
) -> None:
    split = shape_violations(heads, bases, same_item=IRIS.without_versions)

    assert split.blocks
    if introduced is not None:
        assert [violation.finding.focus for violation in split.introduced] == introduced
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


def test_warnings_are_split_into_new_and_already_there_and_never_block() -> None:
    # Spec: Johannes, 3 Dec 12:05: an import that changed no module showed old warnings as if
    # they were its own. What the base had is already there; only the rest is the change's.
    old, new, other = _version(PROMPT, OLD), _version(PROMPT, NEW), _version(SHAPES, NEW)
    head = _shapes(
        _finding(new, severity=FindingSeverity.WARNING),
        _finding(other, severity=FindingSeverity.WARNING),
        shapes_version=NEW,
        violation_count=0,
    )
    base = _shapes(_finding(old, severity=FindingSeverity.WARNING), violation_count=0)

    split = shape_violations([head], [base], same_item=IRIS.without_versions)

    assert [entry.finding.focus for entry in split.non_blocking.pre_existing] == [new]
    assert [entry.finding.focus for entry in split.non_blocking.introduced] == [other]
    assert not split.blocks
    assert (split.introduced, split.pre_existing) == ((), ())


def test_a_new_warning_never_takes_the_base_match_of_an_info_on_its_node() -> None:
    # Spec: Sol r1 P2 witness: an info at the base, kept, plus a warning on the same node with
    # the same rule and message; the warning is the change's, the info was already there.
    focus = _version(PROMPT, OLD)
    info = _finding(focus, severity=FindingSeverity.INFO)
    warning = _finding(focus, severity=FindingSeverity.WARNING)

    split = shape_violations(
        [_shapes(warning, info, violation_count=0)],
        [_shapes(info, violation_count=0)],
        same_item=IRIS.without_versions,
    ).non_blocking

    assert [entry.finding.severity for entry in split.introduced] == [FindingSeverity.WARNING]
    assert [entry.finding.severity for entry in split.pre_existing] == [FindingSeverity.INFO]


def test_a_cut_list_stored_before_counts_still_proves_new_warnings() -> None:
    # Spec: Sol r1 P2 witness: no stored violation count, one finding listed of two at the base
    # and of three at the head; a listed warning shows every violation is listed, so the head
    # has at least one new warning.
    focus = _version(PROMPT, OLD)
    head = _shapes(_finding(focus, severity=FindingSeverity.WARNING), finding_count=3)
    base = _shapes(_finding(focus, severity=FindingSeverity.WARNING), finding_count=2)

    split = shape_violations([head], [base], same_item=IRIS.without_versions).non_blocking

    assert split.unlisted_introduced == 1


def test_a_head_with_only_warnings_is_compared_with_its_base() -> None:
    # Spec: 3 Dec 12:05: warnings alone must still say whether the change brought them.
    head = _shapes(_finding(_version(PROMPT, NEW), severity=FindingSeverity.WARNING))

    assert compares_with_base([head])
    assert not compares_with_base([_shapes()])


def _many(count: int, blob: GitObjectId = OLD) -> tuple[CheckFinding, ...]:
    return tuple(_violation(_version(ItemId.generate(), blob)) for _ in range(count))


def test_a_listed_head_violation_a_whole_base_lacks_is_new_even_if_the_list_is_cut() -> None:
    # Sol R2 S1's witness: a clean base, more new violations than the engine lists.
    listed = _many(2, NEW)

    split = shape_violations(
        [_shapes(*listed, finding_count=101, violation_count=101)],
        [_shapes()],
        same_item=IRIS.without_versions,
    )

    assert [violation.finding for violation in split.introduced] == list(listed)
    assert split.unlisted_introduced == 99


def test_the_counts_prove_new_violations_the_lists_hide() -> None:
    # Sol R3 S1's witness: a whole base of exactly as many violations as the head lists, and
    # one more past the head's cut. So too against a cut base, when the head has more.
    old = _many(2)
    whole_base = shape_violations(
        [_shapes(*old, finding_count=3, violation_count=3)],
        [_shapes(*old, violation_count=2)],
        same_item=IRIS.without_versions,
    )
    cut_base = shape_violations(
        [_shapes(*old, finding_count=6, violation_count=6)],
        [_shapes(*old, finding_count=5, violation_count=5)],
        same_item=IRIS.without_versions,
    )

    assert (whole_base.blocks, whole_base.unlisted_introduced) == (True, 1)
    assert (cut_base.blocks, cut_base.unlisted_introduced) == (True, 1)


CUT_BASE: Final = _many(2)


@pytest.mark.parametrize(
    ("head", "base"),
    [
        # A cut base as large as the head: a listed head violation it does not list may be one
        # it holds past its cut. Its failing check needs the acknowledgement, as before.
        (
            _shapes(
                CUT_BASE[0],
                _violation(_version(PROMPT, NEW)),
                finding_count=5,
                violation_count=5,
            ),
            _shapes(*CUT_BASE, finding_count=5, violation_count=5),
        ),
        # Sol R3 S6: a base that stopped is no clean base.
        (
            _shapes(_violation(_version(PROMPT, NEW))),
            CheckResult(
                check_id=_shapes().check_id,
                kind=CheckKind.SHAPES,
                status=CheckStatus.CANNOT_RUN,
                summary="",
                cannot_run_reason=CannotRunReason.TIME_LIMIT_EXCEEDED,
                findings=(),
                finding_count=0,
                solution_count=None,
            ),
        ),
        # Sol R4 S6: a base request refused before any check ran has one `run` result.
        (
            _shapes(_violation(_version(PROMPT, NEW))),
            CheckResult(
                check_id="run",
                kind=CheckKind.RUN,
                status=CheckStatus.CANNOT_RUN,
                summary="",
                cannot_run_reason=CannotRunReason.TOO_MANY_CHECKS,
                findings=(),
                finding_count=0,
                solution_count=None,
            ),
        ),
    ],
    ids=["a cut base", "the base's check stopped", "the base's request was refused"],
)
def test_what_neither_lists_nor_counts_decide_is_not_compared_and_blocks_nothing(
    head: CheckResult, base: CheckResult
) -> None:
    split = shape_violations([head], [base], same_item=IRIS.without_versions)

    assert not split.blocks
    assert split.uncompared_check_ids == (head.check_id,)


def test_a_literal_that_looks_like_a_blank_node_keeps_its_text() -> None:
    # Sol R3 S5: only a focus that is a blank node loses its label.
    split = shape_violations(
        [_shapes(_violation('"_:new"', "does not start with good"))],
        [_shapes(_violation('"_:old"', "does not start with good"))],
        same_item=IRIS.without_versions,
    )

    assert split.blocks


def test_a_new_warning_beyond_a_full_list_of_old_violations_blocks_nothing() -> None:
    # Sol R1 S1's first witness: the base's violations unchanged, one new warning.
    old = _many(2)
    head = _shapes(
        *old,
        _finding(_version(PROMPT, NEW), severity=FindingSeverity.WARNING),
        finding_count=4,
        violation_count=2,
    )

    split = shape_violations(
        [head], [_shapes(*old, violation_count=2)], same_item=IRIS.without_versions
    )

    assert not split.blocks
    assert split.uncompared_check_ids == ()


def test_without_versions_reads_every_version_iri_as_its_items() -> None:
    step = f"{IRIS.item_version(VersionRef(item_id=PROMPT, version=NEW)).value}/steps/plan"

    assert IRIS.without_versions(f"<{step}> pins {_version(PROMPT, OLD)}") == (
        f"<{IRIS.item(PROMPT).value}/steps/plan> pins <{IRIS.item(PROMPT).value}>"
    )


def test_listed_violations_a_cut_base_cannot_hide_are_new() -> None:
    # Sol R4 S1's witness, scaled down: base and head hold as many violations, each list is
    # cut, and the listed ones differ. The base hides only one; so all but one listed head
    # violation are new, whichever they are.
    base = _shapes(*_many(4), finding_count=5, violation_count=5)
    head = _shapes(*_many(4, NEW), finding_count=5, violation_count=5)

    split = shape_violations([head], [base], same_item=IRIS.without_versions)

    assert split.blocks
    assert (split.introduced, split.unlisted_introduced) == ((), 3)


def test_each_report_is_compared_with_its_own_at_the_base() -> None:
    # Sol R4 S6: a base model report that stopped as a whole leaves the model's checks
    # uncompared, and the process graph's still compared.
    refused = CheckResult(
        check_id="run",
        kind=CheckKind.RUN,
        status=CheckStatus.CANNOT_RUN,
        summary="",
        cannot_run_reason=CannotRunReason.TOO_MANY_CHECKS,
        findings=(),
        finding_count=0,
        solution_count=None,
    )
    model_check = _shapes(_violation(_version(PROMPT, NEW)))
    process_check = _shapes(
        _violation(_version(ItemId.generate(), NEW)), shapes_item=ItemId.generate()
    )

    blocks = merge_blocks(
        _run((model_check,), (process_check,)),
        _run((refused,), ()),
        same_item=IRIS.without_versions,
    )

    assert blocks.shape_violations.uncompared_check_ids == (model_check.check_id,)
    assert [v.check_id for v in blocks.shape_violations.introduced] == [process_check.check_id]


def _test_data(example: ItemId, blob: GitObjectId, *findings: CheckFinding) -> CheckResult:
    return CheckResult(
        check_id=str(VersionRef(item_id=example, version=blob)),
        kind=CheckKind.TEST_DATA,
        status=CheckStatus.FAILED if findings else CheckStatus.PASSED,
        summary="",
        cannot_run_reason=None,
        findings=findings,
        finding_count=len(findings),
        solution_count=None,
        title="Fictional claim without its source",
    )


def test_test_data_the_change_breaks_blocks_and_old_or_new_failures_do_not() -> None:
    # D-3 (30 Oct): an example whose expected violations held at the base and fail at the
    # head blocks like a new shapes violation; one that already failed is listed; one the
    # base lacks is not compared.
    broken, failing, added = ItemId.generate(), ItemId.generate(), ItemId.generate()
    unexpected = _violation(_version(PROMPT, NEW), "Not expected: a petition names a benefice")
    head = (
        _test_data(broken, NEW, unexpected),
        _test_data(failing, NEW, unexpected),
        _test_data(added, NEW, unexpected),
    )
    base = (_test_data(broken, OLD), _test_data(failing, OLD, unexpected))

    blocks = merge_blocks(_run(head, ()), _run(base, ()), same_item=IRIS.without_versions)
    violations = blocks.shape_violations

    assert blocks.any
    assert [v.check_id for v in violations.introduced] == [head[0].check_id]
    assert [v.check_id for v in violations.pre_existing] == [head[1].check_id]
    assert violations.uncompared_check_ids == (head[2].check_id,)
    assert not merge_blocks(_run(head, ()), _run(head, ()), same_item=IRIS.without_versions).any


def test_a_head_no_check_run_covers_blocks_its_merge() -> None:
    # R-3: an unchecked head cannot show it is consistent; no acknowledgement merges it.
    assert merge_blocks(None, None, same_item=IRIS.without_versions).any


def _run(model: tuple[CheckResult, ...], process: tuple[CheckResult, ...]) -> CheckRun:
    def report(results: tuple[CheckResult, ...]) -> CheckReport:
        return CheckReport(
            engine="", asserted_triple_count=0, inferred_triple_count=None, results=results
        )

    return CheckRun(
        check_run_id=CheckRunId.generate(),
        change_set_id=ChangeSetId.generate(),
        version=CollectionVersionRef(collection_id=CollectionId.generate(), commit=OLD),
        ran_at=datetime(2026, 10, 29, tzinfo=UTC),
        report=report(model),
        process_report=report(process),
    )


def test_a_finding_about_a_term_an_upstream_owner_brings_is_theirs_and_never_blocks() -> None:
    # Spec: package ontology-imports, the orchestrator's decision of 10 Dec: a file the change
    # pins brings its owner's faults; they are listed apart, and the project's own new
    # violation still blocks. The quality profile already leaves an imported ontology to its
    # owner; this is the case it cannot see: a pinned module nothing imports, such as RG's
    # OWL-Time, FCX or an RGO file, moved to a release with an unlabelled term.
    theirs, own = (
        "<http://example.invalid/vocabulary#Unlabelled>",
        "<http://example.invalid/own#Term>",
    )
    warning = _finding(theirs, "add a definition", severity=FindingSeverity.WARNING)

    split = shape_violations(
        [_shapes(_violation(theirs), _violation(own), warning, violation_count=2)],
        [_shapes(violation_count=0)],
        same_item=IRIS.without_versions,
        upstream_terms=frozenset({"http://example.invalid/vocabulary#Unlabelled"}),
    )

    assert [entry.finding.focus for entry in split.upstream] == [theirs]
    assert [entry.finding.focus for entry in split.non_blocking.upstream] == [theirs]
    assert [entry.finding.focus for entry in split.introduced] == [own]
    assert split.non_blocking.introduced == ()
    assert split.unlisted_introduced == 0


def test_without_upstream_terms_the_split_is_unchanged() -> None:
    # Spec: the same decision: a change that adds or moves no pin is judged as before (RG's
    # ordinary change sets): the same finding is introduced and blocks.
    focus = "<http://example.invalid/vocabulary#Unlabelled>"

    split = shape_violations(
        [_shapes(_violation(focus), violation_count=1)],
        [_shapes(violation_count=0)],
        same_item=IRIS.without_versions,
    )

    assert [entry.finding.focus for entry in split.introduced] == [focus]
    assert split.upstream == ()
    assert split.blocks
