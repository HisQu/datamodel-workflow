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
