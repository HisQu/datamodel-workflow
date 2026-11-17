"""One shape for "may this person do it, and why not" (SOT-02, D-1): every module serves its
decisions on its read bodies as `ActionDecision`s, so the web offers exactly what the server
accepts and words every refusal from one table.

Each module names its actions and refusals with its own enums and subclasses the generic with
them (C's `ViewerAction`, B's `ReviewAction`, A's `AccessAction`). Its refusal enum extends
`DecisionRefusal` and says each code's concern. `allowed` and `concern` follow from the
refusal and are never set on their own. A per-item precondition, such as each review unit's
bulk eligibility, serves its refusal alone beside the item. Refusal codes are unique across
modules, so one words table serves them all.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final, override

from pydantic import BaseModel, ConfigDict, Field, model_validator


class RefusalConcern(StrEnum):
    """What a refusal is about, so the web knows whether to offer the action at all."""

    VIEWER = "viewer"
    """Who the person is: the action stays in view, unavailable, with its reason."""
    PREREQUISITE = "prerequisite"
    """The action applies to this person but waits for something first, such as a merge for
    its approvals: it stays in view, unavailable, with what must happen."""
    STATE = "state"
    """Where the thing is now: the action isn't offered."""


_CODES: Final[dict[str, type[DecisionRefusal]]] = {}
"""Every refusal code served, by the enum that has it."""


class DecisionRefusal(StrEnum):
    """Base of each module's refusal codes. An enum that doesn't say each code's concern, or
    repeats a code another enum has, is refused where it is defined."""

    @override
    def __init_subclass__(cls) -> None:
        super().__init_subclass__()
        if "concern" not in vars(cls):
            message = f"{cls.__qualname__} doesn't say which concern each refusal is."
            raise TypeError(message)
        if taken := [
            f"'{code}' ({_CODES[code].__module__}.{_CODES[code].__qualname__})"
            for code in cls
            if code in _CODES
        ]:
            message = f"{cls.__qualname__} repeats refusal codes: {', '.join(taken)}."
            raise TypeError(message)
        _CODES.update(dict.fromkeys(cls, cls))

    @property
    def concern(self) -> RefusalConcern:
        """Which concern this code is; each module's enum says."""
        raise NotImplementedError


class PermissionRefusal(DecisionRefusal):
    """Module A's refusal, served by every module that asks A (decided by A's access owner,
    1 Nov): the person lacks a permission the action needs, which A's `remedy` names. Here
    until A serves its own decisions (SOT-02 slice 3)."""

    MISSING_PERMISSION = "missing_permission"

    @property
    @override
    def concern(self) -> RefusalConcern:
        return RefusalConcern.VIEWER


class StepRefusal(DecisionRefusal):
    """Module C's refusal, served by B's review decisions, which a Run's step answers
    (ADR-0026-D6): the step isn't waiting for the answer, or its Run is closed. Here because B
    may not import C; built provisionally, awaiting acceptance."""

    STEP_NOT_ANSWERABLE = "step_not_answerable"

    @property
    @override
    def concern(self) -> RefusalConcern:
        return RefusalConcern.STATE


class RemedyGroup(BaseModel):
    """A group that gives a refused action's missing grant, as its refusal names it."""

    model_config = ConfigDict(frozen=True, extra="forbid", use_attribute_docstrings=True)

    name: str
    """The group's name as stored: people's own name for it, DMW's English name for its own."""
    system: str | None
    """Which of DMW's own groups it is, as module A names them (`administrators`, `readers`),
    so a screen names it in the reader's language (walk 4 of 17 Nov); None for people's own."""


class AccessRemedy(BaseModel):
    """What would open a refused action, where the refusal is a permission the viewer lacks.
    Only module A fills it, cut to what the viewer may read."""

    model_config = ConfigDict(frozen=True, extra="forbid", use_attribute_docstrings=True)

    needs: str
    """The missing grant, as module A names it."""
    holders: list[str]
    """The groups that hold it, by stored name; kept for web builds older than
    `holder_groups`, which names the same groups in the same order."""
    holder_groups: list[RemedyGroup] = Field(default_factory=list)
    """The groups that hold it, each saying whether it is one of DMW's own. Built without it,
    the remedy names `holders` as people's own groups, so the two never disagree."""
    deciders: list[str]
    """The people who can grant it."""
    can_request: bool
    """Whether the viewer may ask for it here."""

    @model_validator(mode="before")
    @classmethod
    def _holder_groups_from_names(cls, data: object) -> object:
        if not isinstance(data, dict) or "holder_groups" in data:
            return data
        names = data.get("holders")
        if not isinstance(names, list):
            return data
        return data | {"holder_groups": [{"name": name, "system": None} for name in names]}

    @model_validator(mode="after")
    def _holders_agree(self) -> AccessRemedy:
        """Given both, they name the same groups in the same order (Sol, 17 Nov)."""
        if self.holders != [group.name for group in self.holder_groups]:
            message = "holders and holder_groups name different groups"
            raise ValueError(message)
        return self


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
    """What would open it, on a viewer refusal about a missing permission (module A only); on a
    step whose host lacks what it needs, what would open that for the host."""

    @model_validator(mode="before")
    @classmethod
    def _derived(cls, data: object) -> object:
        if not isinstance(data, dict):
            return data
        refusal = data.get("refusal")
        if refusal is None:
            return data | {"allowed": True, "concern": None}
        # A code no enum has leaves `concern` unset; the refusal's own validation refuses it.
        codes = _CODES.get(refusal) if isinstance(refusal, str) else None
        return data | {"allowed": False, "concern": codes(refusal).concern if codes else None}
