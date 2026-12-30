"""References that arrive from outside module B, opened for the project they are used in: a
value a person gives, an answer in a Run's log, an imported Run. Each operation asks that
the reference is the project's own in the call that opens it; one that is another project's,
of another kind, or was never there gets one `RESOURCE_NOT_FOUND`, which names only what was
sent. `ContentModule.reads_for` makes the reader; the caller says for whom, module B never
guesses it. Pins inside reviewed definitions are opened by the services themselves."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.content.domain.collections import CollectionKind
from dmw.content.services.change_sets.collection_versions import (
    no_collection_version,
    no_version_reference,
)
from dmw.content.services.process.item_resolution import item_value_of
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping

    from dmw.content.domain.documents import DocumentVersion
    from dmw.content.domain.project_items import (
        ChangeSetView,
        CheckRun,
        ItemDiff,
        ProjectItemVersion,
    )
    from dmw.content.process.value_kinds import ItemValue
    from dmw.content.project.item_kinds import ItemLocation
    from dmw.content.services.change_sets.head_checks import CheckStart
    from dmw.content.services.content_module import ContentModule
    from dmw.content.services.corpus.corpus_change_sets import CorpusChangeSetView
    from dmw.kernel.ids import ChangeSetId, ProjectId
    from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef


@final
@dataclass(frozen=True, slots=True)
class ProjectReads:
    _content: ContentModule
    _project_id: ProjectId

    async def content_version(self, reference: CollectionVersionRef) -> CollectionVersionRef:
        """`reference`, if it is a version the project's own content has: not a corpus's, nor
        a library's the project pins."""
        own = await self._content.project_content.find_project_content(self._project_id)
        if own is None or own.collection_id != reference.collection_id:
            raise no_collection_version(reference)
        versions = self._content.collection_versions
        return (await versions.resolve_version(own.collection_id, reference.commit)).reference

    async def item(self, reference: VersionRef) -> ProjectItemVersion:
        """An exact item version, if the project's own content or a library version its `main`
        pins holds it (`require_in_project`)."""
        await self._content.collection_versions.require_in_project(self._project_id, reference)
        with _one_miss(reference):
            return await self._content.project_content.open_item(reference)

    async def item_or_document(self, reference: VersionRef) -> ProjectItemVersion | DocumentVersion:
        """An exact version of an item, as `item` opens it, or of a document of one of the
        project's corpora: for a value whose references may name either."""
        await self._content.collection_versions.require_in_project(self._project_id, reference)
        with _one_miss(reference):
            return await open_definition_reference(self._content, reference)

    async def picked_items(
        self, references: Iterable[VersionRef], at: CollectionVersionRef
    ) -> Mapping[VersionRef, ItemValue]:
        """The items picked for a Run bound to the content version `at`, each opened once, as
        `item` opens it, if `at` or a library it pins has an item with its ID."""
        version = await self.content_version(at)
        picked: dict[VersionRef, ItemValue] = {}
        for reference in dict.fromkeys(references):
            with _one_miss(reference):
                await self._content.process_items.find_item(version, reference.item_id)
            picked[reference] = item_value_of(await self.item(reference))
        return picked

    async def change_set(self, change_set_id: ChangeSetId) -> ChangeSetView:
        """A change set of the project's content as it stands."""
        change_sets = self._content.project_change_sets
        return await change_sets.change_set_view(change_set_id, asked_for=self._project_id)

    async def touched_items(self, change_set_id: ChangeSetId) -> tuple[ItemLocation, ...]:
        """The items a change set of the project's content changes."""
        change_sets = self._content.project_change_sets
        return await change_sets.touched_items(change_set_id, asked_for=self._project_id)

    async def run_checks(self, change_set_id: ChangeSetId, start: CheckStart) -> CheckRun | None:
        """The checks of a change set of the project's content, run at its head."""
        change_sets = self._content.project_change_sets
        return await change_sets.run_checks(change_set_id, start, asked_for=self._project_id)

    async def corpus_change_set(self, change_set_id: ChangeSetId) -> CorpusChangeSetView:
        """The first page of a change set of one of the project's corpora."""
        change_sets = self._content.corpus_change_sets
        return await change_sets.view(change_set_id, asked_for=self._project_id)

    async def change_set_head(
        self, change_set_id: ChangeSetId, kind: CollectionKind
    ) -> GitObjectId | None:
        """The head of a change set's branch, of the project's content or of one of its corpora
        as `kind` says; `None` once it is merged or scrapped."""
        content, project_id = self._content, self._project_id
        if kind is CollectionKind.CORPUS:
            await content.corpus_change_sets.corpus_change_set(change_set_id, asked_for=project_id)
        else:
            await content.project_change_sets.project_change_set(
                change_set_id, asked_for=project_id
            )
        return await content.change_sets.change_set_head(change_set_id)

    async def changes_between(
        self, change_set_id: ChangeSetId, *, since: GitObjectId, until: GitObjectId
    ) -> tuple[ItemDiff, ...]:
        """What a change set of the project's content changed from one of its heads to another."""
        change_sets = self._content.project_change_sets
        return await change_sets.changes_between(
            change_set_id, since=since, until=until, asked_for=self._project_id
        )


async def open_definition_reference(
    content: ContentModule, reference: VersionRef
) -> ProjectItemVersion | DocumentVersion:
    """What a reference inside a definition names, as a run resolves it: no project is asked, since
    the definition's write admitted it (`pin_admission`). What anyone else names goes through
    `ProjectReads.item_or_document`."""
    try:
        return await content.project_content.open_item(reference)
    except DmwError as error:
        if error.code is not ErrorCode.RESOURCE_NOT_FOUND:
            raise
    return await content.corpora.open_document(reference)


@contextmanager
def _one_miss(reference: VersionRef) -> Iterator[None]:
    """Whatever is not found while an item is looked for is the reference's one refusal; any
    other error, such as a library that can't be read, stays as it is."""
    try:
        yield
    except DmwError as error:
        if error.code is not ErrorCode.RESOURCE_NOT_FOUND:
            raise
        raise no_version_reference(reference) from error
