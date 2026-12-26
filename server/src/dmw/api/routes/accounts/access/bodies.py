"""Request and response bodies of groups as permission sets (permissions revision 3, R3-3;
accepted by Johannes on 1 Nov 2026): a scope's ordered list of groups, its people, a person's
access panel, and the changes.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from collections.abc import Iterable
from typing import Self

from pydantic import Field

from dmw.accounts import (
    AccessDecision,
    AccessListView,
    AccessRefusal,
    AccountsModule,
    AccountState,
    AllowedBy,
    Block,
    Grant,
    Group,
    GroupId,
    ItemKindName,
    KeptMember,
    Override,
    Permission,
    PersonPanelView,
    StarterGroupView,
    SystemGroup,
    User,
)
from dmw.accounts import ListedGroup as ListedGroupValue
from dmw.api.routes.accounts.requests import RequestBody
from dmw.api.routes.accounts.responses import ResponseBody
from dmw.kernel.ids import UserId


class PersonBody(ResponseBody):
    user_id: str
    display_name: str | None = Field(description="None if the account no longer exists.")


async def display_names(accounts: AccountsModule, user_ids: Iterable[UserId]) -> dict[UserId, str]:
    """The current display names of these users, for `person_body`."""
    return await accounts.users.display_names(set(user_ids))


def person_body(user_id: UserId, names: dict[UserId, str]) -> PersonBody:
    return PersonBody(user_id=str(user_id), display_name=names.get(user_id))


class GrantBody(ResponseBody):
    permission: Permission
    item_kind: str | None = Field(
        default=None, description="For `curate`, the item kind; None for every other permission."
    )

    @classmethod
    def of(cls, grant: Grant) -> Self:
        return cls(
            permission=grant.permission, item_kind=None if grant.kind is None else grant.kind.name
        )


class StarterGroupBody(ResponseBody):
    """One of the groups every new project starts with (GS-5)."""

    system: SystemGroup
    name: str
    grants: list[GrantBody]

    @classmethod
    def of(cls, starter: StarterGroupView) -> Self:
        return cls(
            system=starter.system,
            name=starter.name,
            grants=[GrantBody.of(grant) for grant in sorted(starter.grants, key=str)],
        )


class GrantChoiceBody(RequestBody):
    permission: Permission
    item_kind: str | None = None

    def grant(self) -> Grant:
        return Grant(
            self.permission, None if self.item_kind is None else ItemKindName(self.item_kind)
        )


class OverrideBody(ResponseBody):
    permission: Permission
    item_kind: str | None = None
    override: Override = Field(description="`on`: switched on here; `off`: switched off here.")


class OverrideChoiceBody(RequestBody):
    permission: Permission
    item_kind: str | None = None
    override: Override

    def grant(self) -> Grant:
        return Grant(
            self.permission, None if self.item_kind is None else ItemKindName(self.item_kind)
        )


class AccessPersonBody(ResponseBody):
    user_id: str
    display_name: str
    email: str = Field(description="Shown to those who may read the project, as people lists do.")
    active: bool = Field(description="False: the account can't sign in, so it may do nothing.")

    @classmethod
    def of(cls, user: User) -> Self:
        return cls(
            user_id=str(user.id),
            display_name=str(user.display_name),
            email=str(user.email),
            active=user.state is AccountState.ACTIVE,
        )


class ListedGroupBody(ResponseBody):
    group_id: str
    name: str
    project_id: str | None = Field(description="None for an installation group.")
    parent_id: str | None = Field(description="The installation group it sits in.")
    system: SystemGroup | None = Field(description="Which of DMW's own groups it is, if any.")
    grants: list[GrantBody] = Field(
        description="The group's own set; for an installation group, the installation's."
    )
    overrides: list[OverrideBody] = Field(
        description="In a project, what it switched on or off for this installation group."
    )
    effective: list[GrantBody] = Field(description="What the group gives in this scope.")
    fixed: list[GrantBody] = Field(description="What can't be switched off here.")
    member_ids: list[str] = Field(description="The people put into it themselves.")
    people_ids: list[str] = Field(
        description="Everyone it reaches: its members and those of the groups inside it. Empty "
        "for Everyone, which is every account."
    )
    manageable: bool = Field(description="The viewer may change it and its set in this list.")
    members_manageable: bool = Field(
        description="The viewer may put people into it: by the group's own scope, so an "
        "installation group's members by the installation's rule, in a project's list too."
    )
    removable_member_ids: list[str] = Field(description="Its members the viewer may take out.")


class ItemCurationBody(ResponseBody):
    item_kind: str
    item_id: str


class ListedPersonBody(ResponseBody):
    user_id: str
    group_ids: list[str] = Field(
        description="The groups of the list that reach them, highest first."
    )
    item_curations: list[ItemCurationBody] = Field(description="Items they curate on their own.")
    paths: list[list[str]] = Field(
        description="For each listed group that reaches them through a group inside it, the "
        "chain of group IDs from it down to their own group; named in `named_groups`."
    )


class GroupNameBody(ResponseBody):
    group_id: str
    name: str
    parent_id: str | None
    project_id: str | None

    @classmethod
    def of(cls, group: Group) -> Self:
        return cls(
            group_id=str(group.id),
            name=group.name.text,
            parent_id=None if group.parent_id is None else str(group.parent_id),
            project_id=None if group.project_id is None else str(group.project_id),
        )


class AccessListBody(ResponseBody):
    project_id: str | None = Field(description="None for the installation's list.")
    revision: int = Field(description="Send it back with a new order.")
    groups: list[ListedGroupBody] = Field(description="First on top.")
    people: list[ListedPersonBody]
    includable_group_ids: list[str] = Field(
        description="Installation groups the project could include (for those who manage it)."
    )
    givable: list[Permission] = Field(description="What the viewer may switch on here.")
    item_kinds: list[str] = Field(description="Every kind Curate can name.")
    named_groups: list[GroupNameBody] = Field(
        description="Every group the list names, for paths and names: listed, includable and "
        "the groups inside them."
    )
    named_people: list[AccessPersonBody]

    @classmethod
    def of(cls, view: AccessListView) -> Self:
        listed = view.access
        return cls(
            project_id=None if listed.project_id is None else str(listed.project_id),
            revision=listed.revision,
            groups=[_listed_group(group) for group in listed.groups],
            people=[
                ListedPersonBody(
                    user_id=str(person.user_id),
                    group_ids=[str(group_id) for group_id in person.group_ids],
                    item_curations=[
                        ItemCurationBody(item_kind=scope.item_kind.name, item_id=str(scope.item_id))
                        for scope in sorted(
                            person.item_curations,
                            key=lambda scope: (scope.item_kind.name, str(scope.item_id)),
                        )
                    ],
                    paths=[[str(group_id) for group_id in path] for path in person.paths],
                )
                for person in listed.people
            ],
            includable_group_ids=[str(group_id) for group_id in listed.includable],
            givable=sorted(listed.givable),
            item_kinds=[kind.name for kind in view.item_kinds],
            named_groups=[
                GroupNameBody.of(group)
                for group in sorted(view.groups.values(), key=lambda group: str(group.id))
                if group.project_id is None or group.project_id == listed.project_id
            ],
            named_people=[
                AccessPersonBody.of(user)
                for user in sorted(view.people.values(), key=lambda user: str(user.id))
            ],
        )


class RefusalBody(ResponseBody):
    block: Block | None = Field(description="What stops it whatever anyone holds.")
    missing: GrantBody | None = Field(description="The grant it needs.")

    @classmethod
    def of(cls, refusal: AccessRefusal) -> Self:
        return cls(
            block=refusal.block,
            missing=None if refusal.missing is None else GrantBody.of(refusal.missing),
        )


class GrantSourceBody(ResponseBody):
    group_id: str
    path: list[str] = Field(description="From the giving group down to the person's own group.")
    here: bool = Field(description="Switched on by this project for an included group.")


class PanelLineBody(ResponseBody):
    grant: GrantBody
    allowed: bool
    allowed_by: AllowedBy | None = Field(description="A source that is none of their groups.")
    refusal: RefusalBody | None
    sources: list[GrantSourceBody]
    with_it: list[str] = Field(description="Groups here that give it, for a line they lack.")


class KeptGroupBody(ResponseBody):
    group_id: str
    reason: KeptMember = Field(description="Why they stay in it whoever asks.")


class GroupChangesBody(ResponseBody):
    addable_group_ids: list[str] = Field(
        description="The groups the viewer may put them into, first on top."
    )
    removable_group_ids: list[str] = Field(
        description="The groups the viewer may take them out of."
    )
    kept: list[KeptGroupBody] = Field(
        description="The groups the viewer could take them out of but that keep them whoever asks."
    )


class PersonPanelBody(ResponseBody):
    person: AccessPersonBody
    lines: list[PanelLineBody]
    group_changes: GroupChangesBody = Field(
        description="What the viewer may change of their groups here, as the member routes "
        "decide it."
    )
    manager_group_ids: list[str] = Field(
        description="The groups whose people may change this person's access here."
    )
    managers: list[PersonBody] = Field(
        description="The people in those groups, which rank above the person's: who may "
        "change their access here."
    )
    may_curate_items: bool = Field(
        description="They can be made the curator of single items here: their groups let them "
        "view the project."
    )
    named_groups: list[GroupNameBody]

    @classmethod
    def of(cls, view: PersonPanelView) -> Self:
        panel = view.panel
        named: set[GroupId] = set(panel.managers)
        for line in panel.lines:
            named |= set(line.with_it)
            for source in line.sources:
                named |= set(source.path)
        return cls(
            person=AccessPersonBody.of(view.user),
            lines=[
                PanelLineBody(
                    grant=GrantBody.of(line.grant),
                    allowed=line.decision.allowed,
                    allowed_by=line.decision.allowed_by,
                    refusal=_refusal(line.decision),
                    sources=[
                        GrantSourceBody(
                            group_id=str(source.group_id),
                            path=[str(group_id) for group_id in source.path],
                            here=source.here,
                        )
                        for source in line.sources
                    ],
                    with_it=[str(group_id) for group_id in line.with_it],
                )
                for line in panel.lines
            ],
            group_changes=GroupChangesBody(
                addable_group_ids=[str(group_id) for group_id in panel.group_changes.addable],
                removable_group_ids=[str(group_id) for group_id in panel.group_changes.removable],
                kept=[
                    KeptGroupBody(group_id=str(group_id), reason=reason)
                    for group_id, reason in panel.group_changes.kept.items()
                ],
            ),
            manager_group_ids=[str(group_id) for group_id in panel.managers],
            managers=[
                PersonBody(user_id=str(manager.id), display_name=manager.display_name.text)
                for manager in sorted(view.managers, key=lambda manager: manager.display_name.text)
            ],
            may_curate_items=view.may_curate_items,
            named_groups=[
                GroupNameBody.of(group)
                for group_id in sorted(named, key=str)
                if (group := view.groups.get(group_id)) is not None
            ],
        )


class GroupCreationBody(RequestBody):
    name: str
    parent_id: str | None = Field(default=None, description="An installation group to sit in.")
    grants: list[GrantChoiceBody] = Field(
        default_factory=list, description="Its set; a new group usually starts from a starter's."
    )


class GroupChangeBody(RequestBody):
    name: str
    parent_id: str | None


class GroupGrantsBody(RequestBody):
    grants: list[GrantChoiceBody] = Field(description="The group's whole set from now on.")
    reason: str | None = Field(
        default=None, description="Needed when it switches on the server's keys (spending)."
    )


class GroupMemberBody(RequestBody):
    user_id: str


class GroupOrderBody(RequestBody):
    group_ids: list[str] = Field(description="The whole list, first on top.")
    revision: int = Field(description="The revision the list was read at.")


class GroupOrderResultBody(ResponseBody):
    revision: int


class InclusionBody(RequestBody):
    overrides: list[OverrideChoiceBody] = Field(
        default_factory=list, description="What the project switches on or off for this group."
    )
    reason: str | None = Field(
        default=None, description="Needed when it switches on the server's keys (spending)."
    )


class CreatedGroupBody(ResponseBody):
    group_id: str
    name: str


def _listed_group(group: ListedGroupValue) -> ListedGroupBody:
    return ListedGroupBody(
        group_id=str(group.group.id),
        name=group.group.name.text,
        project_id=None if group.group.project_id is None else str(group.group.project_id),
        parent_id=None if group.group.parent_id is None else str(group.group.parent_id),
        system=group.system,
        grants=_grants(group.grants),
        overrides=[
            OverrideBody(
                permission=grant.permission,
                item_kind=None if grant.kind is None else grant.kind.name,
                override=override,
            )
            for grant, override in sorted(group.overrides.items(), key=lambda item: str(item[0]))
        ],
        effective=_grants(group.effective),
        fixed=_grants(group.fixed),
        member_ids=sorted(str(user_id) for user_id in group.members),
        people_ids=sorted(str(user_id) for user_id in group.people),
        manageable=group.manageable,
        members_manageable=group.members_manageable,
        removable_member_ids=sorted(str(user_id) for user_id in group.removable_members),
    )


def _grants(grants: frozenset[Grant]) -> list[GrantBody]:
    return [GrantBody.of(grant) for grant in sorted(grants, key=str)]


def _refusal(decision: AccessDecision) -> RefusalBody | None:
    return None if decision.refusal is None else RefusalBody.of(decision.refusal)
