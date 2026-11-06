"""Content read admission shared by API surfaces, independent of route packages."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.accounts import AccountsModule, Action, Principal, ProjectResource
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.versioning import CollectionRecord
    from dmw.kernel.ids import ProjectId


@dataclass(frozen=True, slots=True)
class ContentReads:
    """Who reads content, through the same project and pinned-library admission."""

    principal: Principal
    accounts: AccountsModule
    content: ContentModule

    async def require(self, action: Action, project_id: ProjectId) -> None:
        """Return if permitted in the project; otherwise `PERMISSION_DENIED`."""
        await self.accounts.access.require(self.principal, action, ProjectResource(project_id))

    async def readable_corpus(self, reference: VersionRef) -> CollectionRecord:
        """The corpus that holds the referenced document, once the caller may read its project."""
        corpus = await self.content.corpora.corpus_of_item(reference.item_id)
        await self.require(Action.READ_PROJECT, corpus.project_id)
        return corpus

    async def require_readable_item(self, reference: VersionRef) -> None:
        """Return if the caller may read this item version: they read its project, or a
        project they may read that may name it, through a library version its `main` pins
        (JD-2: what is pinned into a project is visible to its members). A project listed
        but not readable, such as the DMW core for a member who is no administrator (F62),
        names nothing for them. Otherwise `PERMISSION_DENIED`, as for its project."""
        record = await self.content.project_content.collection_of_item(reference.item_id)
        resource = ProjectResource(record.project_id)
        access = self.accounts.access
        if await access.can(self.principal, Action.READ_PROJECT, resource):
            return
        libraries = self.content.project_libraries
        for project in await self.accounts.projects.list_readable(self.principal):
            if project.id != record.project_id and await libraries.may_reference(
                project.id, reference
            ):
                return
        await self.accounts.access.require(self.principal, Action.READ_PROJECT, resource)

    async def model_version(
        self, project_id: ProjectId, commit: str | None
    ) -> CollectionVersionRef:
        """The project's model version with this commit ID, or its latest without one;
        `RESOURCE_NOT_FOUND` if the project content has no such commit."""
        project_content = self.content.project_content
        if commit is None:
            return await project_content.latest_version(project_id)
        record = await project_content.project_content(project_id)
        resolved = await self.content.collection_versions.resolve_version(
            record.collection_id, GitObjectId.parse(commit)
        )
        return resolved.reference
