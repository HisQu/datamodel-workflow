"""Spec: package 2's attack RA-5 and Sol round 2, S4 (ADR-0044): an open review reloads
when the rebuild of its kept-up-to-date items changes without the head moving (it starts,
moves to another PC, fails). The presence heartbeat's activity changes with the rebuild's
revision, and stays the review's own where no rebuild is recorded. Fictional values."""

from __future__ import annotations

from dmw.api.routes.content.reviews.review_collaboration_bodies import PresenceBody
from dmw.content.public.services import PresenceView
from dmw.kernel.refs import GitObjectId


def test_the_presence_activity_changes_with_the_rebuild_at_the_same_head() -> None:
    view = PresenceView(head=GitObjectId.parse("a" * 40), activity="0123456789abcdef", present=())

    running = PresenceBody.of(view, rebuild_revision=3)
    failed = PresenceBody.of(view, rebuild_revision=4)

    assert PresenceBody.of(view).activity == view.activity
    assert running.head == failed.head == "a" * 40
    assert len({view.activity, running.activity, failed.activity}) == 3
