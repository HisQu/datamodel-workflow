"""One shape for "may this person do it, and why not" (SOT-02, D-1): every module serves its
decisions on its read bodies as `ActionDecision`s, so the web offers exactly what the server
accepts and words every refusal from one table.

Each module names its actions and refusals with its own enums and subclasses the generic with
them (C's `ViewerAction`, B's `ReviewAction`, A's `AccessAction`). Its refusal enum extends
`DecisionRefusal` and says which codes are about the viewer. `allowed` and `concern` follow
from the refusal and are never set on their own. Refusal codes are unique across modules, so
one words table serves them all.
"""

from __future__ import annotations

from enum import StrEnum
from typing import get_args

from pydantic import BaseModel, ConfigDict, model_validator


class RefusalConcern(StrEnum):
    """What a refusal is about, so the web knows whether to offer the action at all."""

    VIEWER = "viewer"
    """Who the person is: the action stays in view, unavailable, with its reason."""
    PREREQUISITE = "prerequisite"
    """The action applies to this person but waits for something first, such as a merge for
    its approvals: it stays in view, unavailable, with what must happen."""
    STATE = "state"
    """Where the thing is now: the action isn't offered."""


class DecisionRefusal(StrEnum):
    """Base of each module's refusal codes."""

    @property
    def concern(self) -> RefusalConcern:
        """Which concern this code is; each module's enum says."""
        raise NotImplementedError


class AccessRemedy(BaseModel):
    """What would open a refused action, where the refusal is a permission the viewer lacks.
    Only module A fills it, cut to what the viewer may read."""

    model_config = ConfigDict(frozen=True, extra="forbid", use_attribute_docstrings=True)

    needs: str
    """The missing grant, as module A names it."""
    holders: list[str]
    """The groups that hold it."""
    deciders: list[str]
    """The people who can grant it."""
    can_request: bool
    """Whether the viewer may ask for it here."""


class ActionDecision[NameT: StrEnum, RefusalT: DecisionRefusal](BaseModel):
    """Whether the person may take `action` now and, if not, why."""

    model_config = ConfigDict(frozen=True, extra="forbid", use_attribute_docstrings=True)

    action: NameT
    target: str | None = None
    """What the action is for, where a view offers it more than once."""
    allowed: bool = True
    """Set from `refusal`, never on its own."""
    refusal: RefusalT | None = None
    """Why it is not open to this person now; `None` when it is."""
    concern: RefusalConcern | None = None
    """What the refusal is about: set from `refusal`, never on its own."""
    remedy: AccessRemedy | None = None
    """What would open it, on a viewer refusal about a missing permission (module A only)."""

    @model_validator(mode="before")
    @classmethod
    def _derived(cls, data: object) -> object:
        if not isinstance(data, dict):
            return data
        refusal = data.get("refusal")
        if refusal is None:
            return data | {"allowed": True, "concern": None}
        return data | {"allowed": False, "concern": cls._refusal_type()(refusal).concern}

    @classmethod
    def _refusal_type(cls) -> type[DecisionRefusal]:
        return next(
            argument
            for argument in get_args(cls.model_fields["refusal"].annotation)
            if isinstance(argument, type) and issubclass(argument, DecisionRefusal)
        )
