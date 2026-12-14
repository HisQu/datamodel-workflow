"""Response bodies of `GET /threads/{t}/route-options` (Q-63; capabilities.md CAP-3) and of
`GET /threads/{t}/automatic-host` (F55, BA12-02).

Each route carries every capability DMW knows of it with the source of the value, what
later sources say where they disagree, and per turn of the default route how each
requirement was decided. The web app shows them without deciding anything itself.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Literal, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.threads import (
    AutomaticHost,
    CapabilityClaim,
    CapabilitySource,
    OfferedPermissionMode,
    RequirementBasis,
    RequirementOutcome,
    ResolvedCapability,
    RouteOption,
    RouteOptionListing,
    RouteUnavailability,
    ThreadSettings,
    TurnRoute,
)

if TYPE_CHECKING:
    from dmw.kernel.capability_vocabulary import CapabilityVocabulary


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class CapabilityClaimBody(_Body):
    value: bool | int | str
    source: CapabilitySource
    observed_at: datetime | None
    evidence: str
    override: str | None
    """The `capability_overrides` item version, for a project override."""

    @classmethod
    def of(cls, claim: CapabilityClaim) -> Self:
        return cls(
            value=claim.value,
            source=claim.source,
            observed_at=claim.observed_at,
            evidence=claim.evidence,
            override=claim.override,
        )


class ResolvedCapabilityBody(_Body):
    key: str
    description: str | None
    """The vocabulary's description; `None` for a reported key outside the vocabulary,
    which is shown but cannot be required (CAP-5)."""
    decided: CapabilityClaimBody | None
    """`None` when nothing stated says it, or overrides of the same source disagree: the
    capability is then unknown."""
    hint: CapabilityClaimBody | None = None
    """When nothing stated decides, an estimate an agent reported: shown, never matched
    (D17)."""
    disagreeing: list[CapabilityClaimBody]
    """Later sources whose value differs, shown next to the decision (CAP-3)."""

    @classmethod
    def of(cls, resolved: ResolvedCapability, vocabulary: CapabilityVocabulary) -> Self:
        definition = vocabulary.definition(resolved.key)
        return cls(
            key=resolved.key,
            description=definition.description if definition is not None else None,
            decided=CapabilityClaimBody.of(resolved.decided)
            if resolved.decided is not None
            else None,
            disagreeing=[CapabilityClaimBody.of(claim) for claim in resolved.disagreeing],
            hint=CapabilityClaimBody.of(resolved.hint) if resolved.hint is not None else None,
        )


class CapabilityGapBody(_Body):
    capability: str
    known: Literal["no", "unknown"]


class TurnFitBody(_Body):
    step_key: str | None
    """`None` stands for `reply` turns."""
    requirements: list[RequirementBasis]
    """Every requirement of the turn, with the value, source and evidence that decided it."""
    gaps: list[CapabilityGapBody]
    """The requirements not met: lacking (`no`), which blocks, or not known (`unknown`),
    which warns."""


class RouteOptionBody(_Body):
    """One route a connector offers, as a Thread's default route (Q-63)."""

    route: TurnRoute
    available: bool
    """The agent or API route is ready and offers the model."""
    unavailable_reason: RouteUnavailability | None
    """Why the connector can't run it now (CP-11); `null` when it can."""
    route_identity: str | None
    """The agent's own name or the API's host: what overrides match."""
    capabilities: list[ResolvedCapabilityBody]
    fits: list[TurnFitBody]
    runs_every_turn: bool
    """Available, and no turn lacks a capability it requires. Gaps that are only unknown
    may remain: they are warnings, not blocks (D17)."""
    drops_default_reply_tools: bool
    """The route has no tools and the reply tools are only the defaults: they come off it,
    and `fits` match the replies without them."""
    standard_reasoning_effort: str | None
    """An agent route's reasoning level for "Standard": your preferred one for the agent, else
    the installation's, where the agent offers it for its default LLM; `null`: the agent's
    own."""

    permission_modes: list[OfferedPermissionMode] | None = None
    """The permission modes an agent route's agent offers on the PC, in its own words (TA-3);
    empty until a session showed them; `null` for an API-key route, or a connector that
    predates the Run's choice and runs its owner's own mode."""

    @classmethod
    def of(cls, option: RouteOption, vocabulary: CapabilityVocabulary) -> Self:
        known = option.capabilities
        return cls(
            route=option.route,
            available=known.available,
            unavailable_reason=known.unavailable_reason,
            route_identity=known.route_identity,
            capabilities=[
                ResolvedCapabilityBody.of(resolved, vocabulary)
                for _, resolved in sorted(known.capabilities.items())
            ],
            fits=[
                TurnFitBody(
                    step_key=fit.step_key,
                    requirements=[evaluation.basis() for evaluation in fit.evaluations],
                    gaps=[
                        CapabilityGapBody(
                            capability=gap.capability,
                            known="unknown" if gap.outcome is RequirementOutcome.UNKNOWN else "no",
                        )
                        for gap in fit.gaps
                    ],
                )
                for fit in option.fits
            ],
            runs_every_turn=option.runs_every_turn,
            drops_default_reply_tools=option.drops_default_reply_tools,
            standard_reasoning_effort=option.standard_reasoning_effort,
            permission_modes=(
                None if option.permission_modes is None else list(option.permission_modes)
            ),
        )


class RouteOptionsBody(_Body):
    report_received_at: datetime | None
    """When the connector's capability report arrived; `None` before its first."""
    overrides_used: list[str]
    """The bound content's `capability_overrides` item versions the options consulted."""
    options: list[RouteOptionBody]
    workspace_file_steps: list[str]
    """Steps that ask the host for a file in their workspace: the Thread needs a permission
    profile whose `item_tools_workspace` opens it (Q-81)."""
    suggested_permission_profile: str
    """The profile to preselect: the Thread's own if this connector offers it and it serves
    those steps, else the first that does (the server's `suggested_profile`)."""
    needs_route: bool
    """An agent step is left to run: without one the Thread goes live with no route, and its
    tool and person steps run without an LLM."""

    @classmethod
    def of(cls, listing: RouteOptionListing, vocabulary: CapabilityVocabulary) -> Self:
        return cls(
            report_received_at=listing.report_received_at,
            overrides_used=list(listing.overrides_used),
            workspace_file_steps=list(listing.workspace_file_steps),
            suggested_permission_profile=listing.suggested_permission_profile,
            needs_route=listing.needs_route,
            options=[RouteOptionBody.of(option, vocabulary) for option in listing.options],
        )


class AutomaticHostBody(_Body):
    """Where the Thread would run for you without asking (F55), as the server decides it
    alone (BA12-02): your online connector and its route, and the Thread's settings with
    that choice; `settings` is left out when the choice changes none."""

    connector_id: str
    route: TurnRoute | None
    """`null`: no agent step is left to run, so the Thread goes live with no route."""
    settings: ThreadSettings | None
    last_entry_number: int | None = Field(
        default=None,
        description="A Thread's: the entry its settings were read at; send it as the expected "
        "entry with them.",
    )

    @classmethod
    def of(cls, host: AutomaticHost) -> Self:
        return cls(
            connector_id=str(host.connector_id),
            route=host.route,
            settings=host.settings if host.changes_settings else None,
            last_entry_number=host.based_on_entry,
        )
