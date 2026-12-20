"""The key an upstream import proposes its change set under (`follow_key`), so one commit of
one repository opens one change set, resumed only for the import it stands for."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING

from pydantic import ValidationError

from dmw.content.process.artifacts import ArtifactContent
from dmw.content.project.item_files import read_item_file
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.version_catalog import searched_modules
from dmw.content.term_alignment.upstream_changes import NO_PIN_CHANGES
from dmw.content.term_alignment.upstream_imports import binding_of, follow_key, legacy_follow_key
from dmw.content.term_alignment.upstream_modules import UpstreamModules
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef

if TYPE_CHECKING:
    from dmw.content.domain.change_sets import ChangeSetRecord
    from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
    from dmw.content.services.context import ContentContext
    from dmw.content.term_alignment.upstream_changes import PinChanges
    from dmw.content.term_alignment.upstream_imports import RequestedVersion
    from dmw.kernel.ids import ItemId, ProjectId


async def import_key(  # noqa: PLR0913 - one import's facts
    context: ContentContext,
    change_sets: ProjectChangeSetService,
    project_id: ProjectId,
    *,
    pins_item: ItemId,
    pins: UpstreamModules,
    wanted: RequestedVersion,
    commit: str,
    changes: PinChanges = NO_PIN_CHANGES,
) -> str:
    """The key to propose `commit` under: the one whose change set binds what the `pins` (the
    artifact `pins_item`) bind now, so a change set is resumed only for the import it stands
    for. A change set stored under the key used before keys named the binding
    (`legacy_follow_key`) is resumed while its base binds the same, unless the import adds or
    retires items, which that change set never did; else the import gets its own
    (`follow_key`)."""
    binding = binding_of(pins, wanted.repository)
    key = follow_key(pins, wanted, commit, changes)
    legacy: tuple[str, ...] = () if changes else (legacy_follow_key(pins, wanted, commit),)
    for candidate in (key, *legacy):
        record = await change_sets.keyed_change_set(project_id, candidate)
        if record is None:
            continue
        held = await in_worker_thread(partial(_binding_at, context, record, pins_item, wanted))
        if held == binding:
            return candidate
        if candidate == key:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "The change set this import is keyed under binds other upstream files.",
                details={"rule": "import_key", "change_set": str(record.change_set_id)},
            )
    return key


def _binding_at(
    context: ContentContext, record: ChangeSetRecord, pins_item: ItemId, wanted: RequestedVersion
) -> tuple[tuple[str, str], ...] | None:
    """What the pins bound where `record` was proposed from; `None` if they can't be read
    there. Synchronous."""
    base = searched_modules(context, CollectionVersionRef(record.collection_id, record.base_commit))
    reference = base.own_item((ProjectItemKind.ARTIFACT,), pins_item)
    stored = None if reference is None else base.read_blob(reference.version)
    artifact = None if stored is None else read_item_file(stored).content
    if not isinstance(artifact, ArtifactContent):
        return None
    try:
        pins = UpstreamModules.model_validate(artifact.content)
    except ValidationError:
        return None
    return binding_of(pins, wanted.repository)
