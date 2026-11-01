"""The seeding user curates what a seed's merges need: through the project's Curators, which
curates every kind (permissions revision 3), unless their groups let them curate each kind
already."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from pydantic import BaseModel, ConfigDict

if TYPE_CHECKING:
    from dmw.seeding.api_client import DmwApiClient, SignedInUser

_CURATE: Final = "curate"
_CURATORS: Final = "curators"


class _Read(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")


class _GrantRead(_Read):
    permission: str
    item_kind: str | None


class _GroupRead(_Read):
    group_id: str
    system: str | None
    effective: list[_GrantRead]


class _PersonRead(_Read):
    user_id: str
    group_ids: list[str]


class _AccessRead(_Read):
    groups: list[_GroupRead]
    people: list[_PersonRead]


def curate_seeded_kinds(
    api: DmwApiClient, project_id: str, user: SignedInUser, kinds: set[str]
) -> tuple[str, ...]:
    """Put `user` into the project's Curators if their groups miss one of `kinds`; the kinds
    that were missing."""
    access = _AccessRead.model_validate(api.json("GET", f"/projects/{project_id}/access"))
    reaching = next((set(p.group_ids) for p in access.people if p.user_id == user.id), set())
    curated = {
        grant.item_kind
        for group in access.groups
        if group.group_id in reaching
        for grant in group.effective
        if grant.permission == _CURATE
    }
    missing = tuple(sorted(kinds - curated))
    if missing:
        curators = next(group.group_id for group in access.groups if group.system == _CURATORS)
        api.json("POST", f"/accounts/groups/{curators}/members", json_body={"user_id": user.id})
    return missing
