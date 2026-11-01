"""What a turn relied on when it was matched to its route (capabilities.md CAP-3, CAP-4;
research IMP-008).

The `turn_requested` entry keeps, per requirement, the value it was matched against, where
that value came from and whether it was met, and the override items it used. A changing
provider does not change what the log says about why this turn ran where it ran.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Annotated

from pydantic import StrictBool, StrictInt, StringConstraints

from dmw.threads.domain.values import KeyName, ThreadsModel, VersionRefText

EvidenceText = Annotated[str, StringConstraints(min_length=1, max_length=400)]


class CapabilitySource(StrEnum):
    """Where a resolved capability came from, in resolution order (CAP-3)."""

    OVERRIDE_PROJECT = "override_project"
    OVERRIDE_INSTALLATION = "override_installation"
    OVERRIDE_HOST = "override_host"
    REPORTED = "reported"
    PROBED = "probed"
    OBSERVED = "observed"


class RouteUnavailability(StrEnum):
    """Why a connector can't run a route now (CP-11): the one answer route options, dispatch,
    the connector listing, setup, the provider cards and a Thread's facts give."""

    NOT_INSTALLED = "not_installed"
    NOT_LOGGED_IN = "not_logged_in"
    FAILED = "failed"
    NO_KEY = "no_key"
    BLOCKED = "blocked"
    """A refused key or no credit left (Q-93): a turn skips the route."""
    MODEL_UNAVAILABLE = "model_unavailable"


class RequirementOutcome(StrEnum):
    MET = "met"
    NOT_MET = "not_met"
    UNKNOWN = "unknown"
    """No fact and no override says it; the turn runs with a warning (D17)."""


class RequirementHint(ThreadsModel):
    """An estimate the agent reported for an unknown requirement: shown, never matched (D17)."""

    value: StrictBool | StrictInt | str
    source: CapabilitySource
    observed_at: datetime | None
    evidence: EvidenceText


class RequirementBasis(ThreadsModel):
    capability: KeyName
    equals: StrictBool | StrictInt | str | None
    at_least: StrictInt | None
    outcome: RequirementOutcome
    matched_key: KeyName | None
    """The key whose value decided: the capability itself, or an alternative the
    vocabulary names (`skills` met by `tools`)."""
    value: StrictBool | StrictInt | str | None
    source: CapabilitySource | None
    observed_at: datetime | None
    evidence: EvidenceText | None
    override: VersionRefText | None
    """The `capability_overrides` item version that decided, if a project override did."""
    hint: RequirementHint | None = None
    """For an unknown requirement, the estimate an agent reported, if any."""


class TurnCapabilityBasis(ThreadsModel):
    report_received_at: datetime
    """The connector's capability report the facts came from."""
    overrides_used: tuple[VersionRefText, ...]
    """Every override item version of the bound content that was consulted."""
    installation_overrides_file: bool
    """Whether the installation's override file was consulted."""
    requirements: tuple[RequirementBasis, ...]
