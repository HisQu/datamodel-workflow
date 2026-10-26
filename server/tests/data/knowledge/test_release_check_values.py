"""The values of a release's check report (D4) that keep it storable and readable."""

from __future__ import annotations

from dmw.data import MemberProblem
from dmw.data.knowledge.domain.release_checks import MAXIMUM_REASON


def test_a_long_reason_from_the_checker_is_shortened_not_a_server_error() -> None:
    """A shapes message may quote a long literal; the report keeps its start."""
    quoted = "Shapes violation at <urn:dmw:entity:ada>: " + "x" * (3 * MAXIMUM_REASON)

    problem = MemberProblem.of(0, quoted)

    assert len(problem.reason) == MAXIMUM_REASON
    assert problem.reason.startswith("Shapes violation at <urn:dmw:entity:ada>")
    assert MemberProblem.of(None, "short").reason == "short"
