"""The browser-session table (accounts.md, "Browser-session binding"): for the door a request
comes in at, what it names and the state of its credential, one outcome. The rows here are the
spec's, written out; the route tests show each medium renders them."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.api.browser_sessions import Credential, Door, Named, Outcome, outcome_of

PROCEED, REFUSE, RELOAD, ASK, SIGN_IN = (
    Outcome.PROCEED,
    Outcome.REFUSE,
    Outcome.RELOAD,
    Outcome.ASK,
    Outcome.SIGN_IN,
)
CREDENTIALS: Final = (Credential.CURRENT, Credential.OTHER, Credential.MISSING, Credential.ENDED)
IMPOSSIBLE: Final = None
"""Only a request that names a session can find another one in the cookie."""

# Door, what it names: the outcome for a credential that is current, other, missing, ended.
TABLE: Final = {
    # A tab's request: REST, a download, a picture, the live socket's upgrade.
    (Door.API, Named.TAG): (PROCEED, REFUSE, REFUSE, REFUSE),
    # A tab of a build from before tags.
    (Door.API, Named.NOTHING): (RELOAD, IMPOSSIBLE, REFUSE, REFUSE),
    # The session check of a tab that opens: it learns its session.
    (Door.SESSION_CHECK, Named.NOTHING): (PROCEED, IMPOSSIBLE, REFUSE, REFUSE),
    # The session check of a page a browser entry handed on to: it names the entry's session,
    # so a session another tab signed in meanwhile is refused, not taken over.
    (Door.SESSION_CHECK, Named.TAG): (PROCEED, REFUSE, REFUSE, REFUSE),
    # The sign-in engine's redirect to the companion bridge, a link to an IRI.
    (Door.BROWSER_ENTRY, Named.NOTHING): (ASK, IMPOSSIBLE, SIGN_IN, SIGN_IN),
    # The sign-in page's continuation to the bridge or the IRI.
    (Door.BROWSER_ENTRY, Named.TAG): (PROCEED, REFUSE, REFUSE, REFUSE),
    # An API client's bearer token, at any door: the cookie is not read.
    **{(door, Named.BEARER): (PROCEED, IMPOSSIBLE, REFUSE, REFUSE) for door in Door},
}


@pytest.mark.parametrize(("door", "named"), list(TABLE))
def test_each_entry_has_one_outcome_per_credential_state(door: Door, named: Named) -> None:
    for credential, outcome in zip(CREDENTIALS, TABLE[door, named], strict=True):
        if outcome is not IMPOSSIBLE:
            assert outcome_of(door, named, credential) is outcome, (door, named, credential)


def test_the_table_covers_every_door_and_what_a_request_names() -> None:
    assert set(TABLE) == {(door, named) for door in Door for named in Named}


# Spec: Sol re-check 6 P1: only an entry naming no session may go to the sign-in page; a
# continuation whose session is gone (missing or ended cookie) is refused, never resumed.
def test_only_an_entry_naming_no_session_goes_to_the_sign_in_page() -> None:
    to_sign_in = {
        (door, named)
        for door in Door
        for named in Named
        for credential in CREDENTIALS
        if outcome_of(door, named, credential) in {ASK, SIGN_IN}
    }
    assert to_sign_in == {(Door.BROWSER_ENTRY, Named.NOTHING)}
