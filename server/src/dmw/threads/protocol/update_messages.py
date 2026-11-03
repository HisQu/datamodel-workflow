"""Installing the newer connector release on a PC when its owner asks in the web app, feature
`updates/1` (F159).

The person chooses Update for one of their online PCs on the Connectors page; the server asks
that PC's connector, which lists the feature only as a tray's sidecar (`run --tray`), and the
connector passes the request to its tray. The tray then asks the release channel, downloads the
newer release, checks its signature against the key it was built with, and installs it once the
connector's turns have ended. The server chooses nothing: not the release, not the moment.
Lossy and unanswered: the connector's next report after its restart names its new version.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final

UPDATES_FEATURE: Final = "updates/1"


class UpdateRequested(StrEnum):
    """What the server did with a person's Update."""

    SENT = "sent"
    """Sent to the connector, which passes it to its tray; the tray decides the rest."""
