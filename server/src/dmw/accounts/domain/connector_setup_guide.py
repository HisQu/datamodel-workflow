"""Whether a person has met the guided connector setup, and whether they put it away
(onboarding.md OB-2, the stored part).

Only what cannot be derived is stored. How far the setup got (paired, running, a usable
route) is derived from the connectors' facts by whoever shows it; it is never stored here.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.kernel.state_machine import StateMachine, Transition

if TYPE_CHECKING:
    from datetime import datetime


class ConnectorSetupGuideState(StrEnum):
    NOT_INTRODUCED = "not_introduced"
    """The person has not opened the guide yet; the first sign-in opens it once."""
    ACTIVE = "active"
    """The guide was opened and not put away."""
    DISMISSED = "dismissed"
    """Put away ("Not now"); the Setup guide link on Profile, Connectors brings it back."""


class ConnectorSetupGuideEvent(StrEnum):
    INTRODUCE = "introduce"
    """The guide opened for the first time."""
    DISMISS = "dismiss"
    RESUME = "resume"


CONNECTOR_SETUP_GUIDE_STATE_MACHINE: Final = StateMachine[
    ConnectorSetupGuideState, ConnectorSetupGuideEvent
](
    name="connector_setup_guide",
    transitions=[
        Transition(
            ConnectorSetupGuideState.NOT_INTRODUCED,
            ConnectorSetupGuideEvent.INTRODUCE,
            ConnectorSetupGuideState.ACTIVE,
        ),
        Transition(
            ConnectorSetupGuideState.NOT_INTRODUCED,
            ConnectorSetupGuideEvent.DISMISS,
            ConnectorSetupGuideState.DISMISSED,
        ),
        Transition(
            ConnectorSetupGuideState.ACTIVE,
            ConnectorSetupGuideEvent.DISMISS,
            ConnectorSetupGuideState.DISMISSED,
        ),
        Transition(
            ConnectorSetupGuideState.DISMISSED,
            ConnectorSetupGuideEvent.RESUME,
            ConnectorSetupGuideState.ACTIVE,
        ),
    ],
)


@dataclass(frozen=True, slots=True, kw_only=True)
class ConnectorSetupGuide:
    """The guide's stored state on the user record. A record without one has not met it."""

    state: ConnectorSetupGuideState = ConnectorSetupGuideState.NOT_INTRODUCED
    changed_at: datetime | None = None
    """When the last event was applied; `None` before the first."""
