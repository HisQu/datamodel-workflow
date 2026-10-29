"""Opening the connector's own page on its PC, feature `pages/1` (F85).

The person picks one of their online PCs in the web app; the server asks that PC's
connector to open its page in that PC's browser at a section. The connector makes the
one-time sign-in link itself, so the server never sees it, and answers what came of it.
Opening a page authorises nothing: tool approvals stay on the page (D38).
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final

from dmw.threads.protocol.values import ProtocolModel

PAGES_FEATURE: Final = "pages/1"


class PageSection(StrEnum):
    AGENTS = "agents"
    """The agents on that PC: bundled or own program, download, sign-in."""
    APPROVALS = "approvals"
    """The tool versions waiting for the PC owner's approval."""
    KEYS = "keys"
    """The API keys that PC's routes use: entered there, checked with the provider (DR-C-08)."""


class PageOpening(StrEnum):
    """What came of a `page.open`, as the connector reports it."""

    OPENED = "opened"
    TOO_SOON = "too_soon"
    """Opened a moment ago already; it opens at most every few seconds."""
    BROWSER_NEVER = "browser_never"
    """The PC owner set `open_browser = "never"`; the link went to the connector's window."""
    NO_BROWSER = "no_browser"
    """No browser started: no desktop to open one on, or its program is missing."""
    NO_PAGE = "no_page"
    """The page is turned off or could not start."""


class PageOpen(ProtocolModel):
    section: PageSection


class PageOpened(ProtocolModel):
    outcome: PageOpening
