"""Spec (threads.md T-3b, "A turn that reaches its time limit"): what a turn hands in at its
time limit is the draft its last check passed, exactly that one. A submission marks only the
draft it recorded; a check that ends after its turn has its result keeps nothing."""

from __future__ import annotations

from dmw.kernel.ids import TurnId, generate_uuid7
from dmw.threads import read_instance_data_draft
from dmw.threads.services.mcp_calls.clean_drafts import CleanDraft, CleanDrafts


def _draft(name: str) -> CleanDraft:
    text = f'{{"turtle": "entity:{name} a ex:Person .", "evidence": []}}\n'
    digest = f"sha256:{name:0>64}"
    return CleanDraft(read_instance_data_draft(text, sha256=digest, size_bytes=len(text)), None)


def test_a_submission_marks_only_the_draft_it_recorded() -> None:
    turn = TurnId(generate_uuid7())
    drafts = CleanDrafts()
    first, second = _draft("a"), _draft("b")
    drafts.checked(turn, first)
    drafts.checked(turn, second)  # checked while the first one's submission was recorded
    drafts.recorded(turn, first.draft)
    last = drafts.last(turn)
    assert last is not None
    assert last.draft is second.draft
    assert not last.recorded, "the later draft is still to hand in"


def test_a_failed_check_drops_the_clean_draft() -> None:
    turn = TurnId(generate_uuid7())
    drafts = CleanDrafts()
    drafts.checked(turn, _draft("a"))
    drafts.checked(turn, None)
    assert drafts.last(turn) is None


def test_a_check_that_ends_after_its_turn_keeps_nothing() -> None:
    turn = TurnId(generate_uuid7())
    drafts = CleanDrafts()
    drafts.forget(turn)
    drafts.checked(turn, _draft("a"))
    assert drafts.last(turn) is None
