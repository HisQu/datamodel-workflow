"""Content read admission shared by API surfaces, independent of route packages."""

from __future__ import annotations

from contextlib import aclosing
from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.accounts import AccountsModule, Action, Principal, ProjectResource
from dmw.content.public.process import (
    ABOX_VIEW_SCHEMA,
    AboxView,
    RoleItemSelector,
    artifact_content_as,
)
from dmw.content.public.services import ClosureView
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator

    from dmw.content import ContentModule
    from dmw.content.public.project import ModelGraph
    from dmw.content.public.versioning import CollectionRecord
    from dmw.kernel.ids import ProjectId


@dataclass(frozen=True, slots=True)
class ItemShowing:
    """Where an item version shows to the caller (Q-37) and which of those projects holds it."""

    projects: list[ProjectId]
    """Every project the caller may read that shows it, its own first."""
    holder: ProjectId | None
    """Its own project, where the caller may read it; a form saves a change there, and a
    copy anywhere else (audit E3)."""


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
        """Return if the caller may read this item version: some project shows it to them
        (`_projects_showing`), and the first one found is enough. Otherwise
        `PERMISSION_DENIED`, as for its project."""
        record = await self.content.project_content.collection_of_item(reference.item_id)
        async with aclosing(self._projects_showing(reference, record)) as showing:
            async for _project in showing:
                return
        await self.require(Action.READ_PROJECT, record.project_id)

    async def projects_showing_item(self, reference: VersionRef) -> ItemShowing:
        """Every project that shows this item version to the caller, its own first (Q-37: a
        page of the item opens in one of them); none for an item they may not read."""
        record = await self.content.project_content.collection_of_item(reference.item_id)
        async with aclosing(self._projects_showing(reference, record)) as showing:
            projects = [project async for project in showing]
        holder = record.project_id if projects[:1] == [record.project_id] else None
        return ItemShowing(projects=projects, holder=holder)

    async def _projects_showing(
        self, reference: VersionRef, record: CollectionRecord
    ) -> AsyncGenerator[ProjectId]:
        """The projects the caller may read that show this item version: its own project,
        and each other one that may name it through a library version its `main` pins (JD-2:
        what is pinned into a project is visible to its members). A project listed but not
        readable, such as the DMW core for a member who is no administrator (F62), shows
        nothing to them, whatever it pins."""
        if await self.accounts.access.can(
            self.principal, Action.READ_PROJECT, ProjectResource(record.project_id)
        ):
            yield record.project_id
        libraries = self.content.project_libraries
        for project in await self.accounts.projects.list_readable(self.principal):
            if project.id != record.project_id and await libraries.may_reference(
                project.id, reference
            ):
                yield project.id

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

    async def result_model(self, project_id: ProjectId, model: str) -> ModelGraph:
        """The exact data-model version a result was read with, if the project admits it, as its
        whole closure (its pinned libraries' terms included); else `RESOURCE_NOT_FOUND`."""
        version = CollectionVersionRef.parse(model)
        if await self.model_version(project_id, str(version.commit)) != version:
            raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "No data model version matches.")
        return await self.content.ontology.model_graph(version, ClosureView.WHOLE)

    async def bound_view(
        self, project_id: ProjectId, version: CollectionVersionRef, assertion_class: str
    ) -> tuple[str | None, AboxView]:
        """The document view a result of this data-model version reads with, by its item
        version: the one the version binds; for a version that binds none, or whose binding
        cannot be read, the project's current one, as results read before views had releases
        (document-view.md, the recorded departure from DV-4, which the web view follows too);
        where neither reads, the neutral view (DV-5): the text and statements still show."""
        own = await self._view_at(version)
        if own is not None:
            return own
        latest = await self.content.project_content.latest_version(project_id)
        current = None if latest == version else await self._view_at(latest)
        if current is not None:
            return current
        return None, AboxView.model_validate({"evidence": {"classes": [assertion_class]}})

    async def _view_at(self, version: CollectionVersionRef) -> tuple[str, AboxView] | None:
        """The view a version binds to `abox_view`, by its item version; `None` where it binds
        none, or none the project's items hold or that can be read."""
        items = self.content.process_items
        try:
            reference = await items.item_reference(version, RoleItemSelector(role="abox_view"))
        except DmwError as error:
            if error.code is not ErrorCode.RESOURCE_NOT_FOUND:
                raise
            return None
        try:
            artifact = await items.open_artifact(reference)
            profile = artifact_content_as(artifact, ABOX_VIEW_SCHEMA, AboxView)
        except DmwError:
            return None
        return str(reference), profile
