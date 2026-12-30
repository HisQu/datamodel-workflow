"""References that arrive from outside module B, opened for the project they are used in: a
value a person gives, an answer in a Run's log, an imported Run. Each operation asks that
the reference is the project's own in the call that opens it; one that is another project's,
of another kind, or was never there gets one `RESOURCE_NOT_FOUND`, which names only what was
sent. `ContentModule.reads_for` makes the reader; the caller says for whom, module B never
guesses it. Pins inside reviewed definitions are opened by the services themselves."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.content.services.change_sets.collection_versions import no_collection_version

if TYPE_CHECKING:
    from dmw.content.domain.project_items import ChangeSetView, CheckRun
    from dmw.content.project.item_kinds import ItemLocation
    from dmw.content.services.change_sets.head_checks import CheckStart
    from dmw.content.services.content_module import ContentModule
    from dmw.content.services.corpus.corpus_change_sets import CorpusChangeSetView
    from dmw.kernel.ids import ChangeSetId, ProjectId
    from dmw.kernel.refs import CollectionVersionRef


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
