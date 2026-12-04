"""Spec: usability audit A3-3 (the orchestrator's run-recovery brief, 26 Nov): a reply that
failed after it may have reached the provider is never sent again on its own (T-11), but the
person who asked can try again, and that turn hands over the same messages, with their
original text, rather than asking them to write it again. Pure tables over synthetic logs.
Fictional data only."""

from __future__ import annotations

import pytest

from dmw.content.public.process import NOTHING_NEEDED
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import TurnId
from dmw.threads.domain.answering import require_retried_reply, turn_covers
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


def test_a_retry_that_fails_again_keeps_the_message_for_the_next_try() -> None:
    """Sol r1 R1-01: the retry covers the message the failed reply covered; when it fails too,
    the next Try again still hands it over."""
    log, asked, _request = _failed_reply()
    turn = TurnId.generate()
    retry = log.requested(turn, step_key=None, covers=(asked,))
    log.finished(turn, retry, outcome=TurnOutcome.FAILED, contact=ProviderContact.POSSIBLE)

    assert _retry_target(log) == str(retry)
    view = fold_path(log.entries, None, first_own_number=1)
    assert [message.number for message in turn_covers(view, str(HOST), TurnKind.REPLY)] == [asked]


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


def test_try_again_tries_only_the_failed_reply_it_was_offered_at() -> None:
    """Sol r1 R1-02: a Try again from a page that still shows an older failed reply, after
    that reply was tried again, starts no turn: it would answer nothing, or another try."""
    log, asked, request = _failed_reply()
    view = fold_path(log.entries, None, first_own_number=1)
    require_retried_reply(view, request, TurnKind.REPLY, str(HOST))

    turn = TurnId.generate()
    retry = log.requested(turn, step_key=None, covers=(asked,))
    log.finished(turn, retry, outcome=TurnOutcome.FAILED, contact=ProviderContact.POSSIBLE)
    view = fold_path(log.entries, None, first_own_number=1)
    with pytest.raises(DmwError) as refused:
        require_retried_reply(view, request, TurnKind.REPLY, str(HOST))
    assert refused.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    require_retried_reply(
        view, None, TurnKind.REPLY, str(HOST)
    )  # a reply asked for without a retry


def test_only_the_asker_tries_their_failed_reply_again() -> None:
    """Sol r2 R2-02: the command keeps the viewer's rule: another participant's named retry is
    refused, so it neither runs empty nor clears the asker's Try again."""
    log, _asked, request = _failed_reply()
    view = fold_path(log.entries, None, first_own_number=1)

    with pytest.raises(DmwError):
        require_retried_reply(view, request, TurnKind.REPLY, str(OTHER))
    require_retried_reply(view, request, TurnKind.REPLY, str(HOST))
