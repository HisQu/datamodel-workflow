"""Spec: usability audit A3-3 (the orchestrator's run-recovery brief, 26 Nov): a reply that
failed after it may have reached the provider is never sent again on its own (T-11), but the
person who asked can try again, and that turn hands over the same messages, with their
original text, rather than asking them to write it again. Pure tables over synthetic logs.
Fictional data only."""

from __future__ import annotations

from dmw.content.public.process import NOTHING_NEEDED
from dmw.kernel.ids import TurnId
from dmw.threads.domain.answering import turn_covers
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.viewer_actions import ViewerActionName, ViewerPermissions, thread_viewer
from dmw.threads.protocol.turns import ProviderContact, TurnKind, TurnOutcome
from tests.threads.log_builder import HOST, OTHER, LogBuilder


def _failed_reply() -> tuple[LogBuilder, int, int]:
    log = LogBuilder().started(workflow=False).attached()
    asked = log.message("What does the fictional charter say?")
    turn = TurnId.generate()
    request = log.requested(turn, step_key=None, covers=(asked,))
    log.finished(turn, request, outcome=TurnOutcome.FAILED, contact=ProviderContact.POSSIBLE)
    return log, asked, request


def _retry_target(log: LogBuilder) -> str | None:
    view = fold_path(log.entries, None, first_own_number=1)
    viewer = thread_viewer(
        view,
        str(HOST),
        None,
        permissions=ViewerPermissions(may_comment=True, may_propose=True, may_remove=False),
        serves_participants=False,
        needed_steps=NOTHING_NEEDED,
    )
    return next(
        action.target
        for action in viewer.actions
        if action.action is ViewerActionName.REQUEST_REPLY
    )


def test_trying_a_failed_reply_again_hands_over_its_messages() -> None:
    log, asked, _request = _failed_reply()
    view = fold_path(log.entries, None, first_own_number=1)

    assert [message.number for message in turn_covers(view, str(HOST), TurnKind.REPLY)] == [asked]
    assert [message.text for message in turn_covers(view, str(HOST), TurnKind.REPLY)] == [
        "What does the fictional charter say?"
    ]
    # Only the asker's own: no one's request is answered, or paid for, as another's.
    assert turn_covers(view, str(OTHER), TurnKind.REPLY) == ()


def test_a_new_message_after_the_failed_reply_goes_with_it() -> None:
    log, asked, _request = _failed_reply()
    again = log.message("Please answer briefly.")
    view = fold_path(log.entries, None, first_own_number=1)

    assert [message.number for message in turn_covers(view, str(HOST), TurnKind.REPLY)] == [
        asked,
        again,
    ]


def test_try_again_is_offered_at_the_failed_reply_until_another_turn_runs() -> None:
    log, _asked, request = _failed_reply()

    assert _retry_target(log) == str(request)
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key=None))
    assert _retry_target(log) is None
