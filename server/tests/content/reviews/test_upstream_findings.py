"""A shapes finding about a term an upstream owner brings in this change is theirs (package
ontology-imports, the orchestrator's decision 2(a) of 10 Dec, built provisionally, awaiting
acceptance): listed apart, never counted as introduced. The pure comparison; fictional IRIs
only."""

from __future__ import annotations

from dmw.content.reviews.shape_violations import shape_violations
from dmw.kernel.checks import FindingSeverity
from tests.content.reviews.test_shape_violations import IRIS, _finding, _shapes, _violation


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


def test_in_a_cut_list_the_projects_own_new_violation_still_blocks() -> None:
    # Spec: the same decision, and R-3's counts beyond a cut list: the upstream findings are
    # set apart at the base and the head alike, so a violation of the project's own that the
    # engine did not list still shows in the counts. Base: three upstream violations, two
    # listed; head: the same three and one of the project's own, the same two listed.
    theirs = [f"<http://example.invalid/vocabulary#T{n}>" for n in range(3)]
    upstream = frozenset(term.strip("<>") for term in theirs)
    listed = [_violation(term) for term in theirs[:2]]

    split = shape_violations(
        [_shapes(*listed, finding_count=4, violation_count=4)],
        [_shapes(*listed, finding_count=3, violation_count=3)],
        same_item=IRIS.without_versions,
        upstream_terms=upstream,
    )

    assert [entry.finding.focus for entry in split.upstream] == theirs[:2]
    assert split.blocks
