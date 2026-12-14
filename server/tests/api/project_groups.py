"""Putting people into a project's groups over HTTP, for tests (permissions revision 3, GS-5):
people join a project through its groups, found in `GET /api/projects/{p}/access`, whose
`system` field names the starter groups; a whole item kind is curated through a group's Curate
grant. Fictional people only."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.accounts import SystemGroup
from tests.support import at, each

if TYPE_CHECKING:
    import httpx2


def starter_group_in(access: object, system: SystemGroup) -> str:
    """The ID of the starter group `system` in a project's access list as the API returns it
    (`GET /api/projects/{p}/access`), for clients of any kind."""
    project_id = at(access, "project_id")
    (group_id,) = (
        at(group, "group_id")
        for group in each(access, "groups")
        if at(group, "system") == system.value and at(group, "project_id") == project_id
    )
    return str(group_id)


def project_group_id(
    client: httpx2.Client, headers: dict[str, str], project_id: str, system: SystemGroup
) -> str:
    """The ID of the project's starter group `system`, as the access list names it."""
    access = client.get(f"/api/projects/{project_id}/access", headers=headers)
    assert access.status_code == 200, access.text
    return starter_group_in(access.json(), system)


def join_project_group(
    client: httpx2.Client,
    headers: dict[str, str],
    project_id: str,
    system: SystemGroup,
    user_id: str,
) -> None:
    """Put `user_id` into the project's starter group `system`, as `headers` signs in."""
    group_id = project_group_id(client, headers, project_id, system)
    added = client.post(
        f"/api/accounts/groups/{group_id}/members", headers=headers, json={"user_id": user_id}
    )
    assert added.status_code == 204, added.text


def leave_project_group(
    client: httpx2.Client,
    headers: dict[str, str],
    project_id: str,
    system: SystemGroup,
    user_id: str,
) -> None:
    """Take `user_id` out of the project's starter group `system`."""
    group_id = project_group_id(client, headers, project_id, system)
    removed = client.delete(f"/api/accounts/groups/{group_id}/members/{user_id}", headers=headers)
    assert removed.status_code == 204, removed.text


def curate_kind(
    client: httpx2.Client, headers: dict[str, str], project_id: str, user_id: str, kind: str
) -> str:
    """Let `user_id` curate the item kind `kind` in the project: through a project group that
    curates that kind only, made the first time it is needed; its ID. Curate counts only for
    someone who may view the project (GS-2)."""
    name = f"Curators of {kind}"
    access = client.get(f"/api/projects/{project_id}/access", headers=headers)
    assert access.status_code == 200, access.text
    found = [
        str(at(group, "group_id"))
        for group in each(access.json(), "groups")
        if at(group, "name") == name and at(group, "project_id") == project_id
    ]
    if found:
        (group_id,) = found
    else:
        made = client.post(
            f"/api/projects/{project_id}/groups",
            headers=headers,
            json={"name": name, "grants": [{"permission": "curate", "item_kind": kind}]},
        )
        assert made.status_code == 201, made.text
        group_id = str(at(made.json(), "group_id"))
    added = client.post(
        f"/api/accounts/groups/{group_id}/members", headers=headers, json={"user_id": user_id}
    )
    assert added.status_code == 204, added.text
    return group_id


def let_sole_curators_merge(
    client: httpx2.Client, headers: dict[str, str], project_id: str, *kinds: str
) -> None:
    """Set the project's merge-rule rows of the change classes `kinds` to
    `only_without_other_curator` in both columns (ADR-0028-D3): an item's only curator then
    merges their own change to it, though the project has other members."""
    set_merge_rows(client, headers, project_id, "only_without_other_curator", *kinds)


def set_merge_rows(
    client: httpx2.Client, headers: dict[str, str], project_id: str, value: str, *kinds: str
) -> None:
    """Set the project's merge-rule rows of the change classes `kinds` to `value` in both
    columns (ADR-0028-D3); `only_when_alone` is how a team project asks for review, as every
    project did by default before 14 Dec."""
    path = f"/api/projects/{project_id}/settings"
    rules = client.get(path, headers=headers).json()["rules"]
    row = {"contributor": value, "project_administrator": value}
    merge_rules = {**rules["merge_rules"], **dict.fromkeys(kinds, row)}
    changed = client.put(
        path,
        headers=headers,
        json={"rules": {**rules, "merge_rules": merge_rules}, "reason": "Fictional."},
    )
    assert changed.status_code == 200, changed.text


def stop_curating_kind(
    client: httpx2.Client, headers: dict[str, str], project_id: str, kind: str
) -> None:
    """Switch Curate for `kind` off on the project's Curators, keeping its other kinds: their
    members no longer curate that kind through it."""
    access = client.get(f"/api/projects/{project_id}/access", headers=headers)
    assert access.status_code == 200, access.text
    (curators,) = (
        group
        for group in each(access.json(), "groups")
        if at(group, "system") == SystemGroup.CURATORS.value
        and at(group, "project_id") == project_id
    )
    kept = [
        {"permission": at(grant, "permission"), "item_kind": at(grant, "item_kind")}
        for grant in each(curators, "grants")
        if at(grant, "item_kind") != kind
    ]
    changed = client.put(
        f"/api/accounts/groups/{at(curators, 'group_id')}/grants",
        headers=headers,
        json={"grants": kept, "reason": None},
    )
    assert changed.status_code == 204, changed.text


def curates(
    client: httpx2.Client, headers: dict[str, str], project_id: str, user_id: str, kind: str
) -> bool:
    """Whether one of the project's groups that reach `user_id` gives Curate for `kind`."""
    access = client.get(f"/api/projects/{project_id}/access", headers=headers)
    assert access.status_code == 200, access.text
    reaching = {
        str(group_id)
        for person in each(access.json(), "people")
        if at(person, "user_id") == user_id
        for group_id in each(person, "group_ids")
    }
    return any(
        at(grant, "permission") == "curate" and at(grant, "item_kind") == kind
        for group in each(access.json(), "groups")
        if at(group, "group_id") in reaching
        for grant in each(group, "effective")
    )
