"""Load the example processes into a project, as a curator would (processes-build-plan.md
WP8b): the corpus first, then the items as one change set, merged after its checks.

Every step looks before it writes, so running it again only adds what is missing: an
existing project, curator assignment, corpus document or item is left as it is, even if
the team has changed it since (the guideline, for example, is rebuilt by a Workflow).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.seeding.failures import SeedingFailedError

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.seeding.api_client import ChangeSetHead, DmwApiClient, SignedInUser
    from dmw.seeding.process_seed import ProcessSeed, SeedItem

SEED_CHANGE_SET_TITLE: Final = "Seed: the v1 workflow as processes"
SEED_MERGE_REASON: Final = (
    "The fictional example processes (server/seed/processes), loaded by dmw-seed-processes."
)
_OPEN_STATE: Final = "open"


@dataclass(frozen=True, slots=True)
class SeedReport:
    project_id: str
    project_created: bool
    curated_kinds_added: tuple[str, ...]
    """Item kinds the user was made curator of, so they could merge the seed."""
    corpus_id: str
    corpus_version: str
    corpus_changed: bool
    items_added: int
    items_present: int
    """Items the project already had, at whatever version; left as they are."""
    merged_change_set_ids: tuple[str, ...]


def seed_processes(
    api: DmwApiClient, seed: ProcessSeed, *, project_name: str, user: SignedInUser
) -> SeedReport:
    """Seed the project named `project_name`, creating it if `user` sees none by that name.
    `SeedingFailedError` if a step fails; what was done before stays (and is skipped on
    the next run)."""
    project_id, project_created = _project(api, project_name)
    curated_kinds_added = _make_curator(api, project_id, user, seed)
    corpus_id, corpus_version, corpus_changed = _import_corpus(api, project_id, seed)
    merged = [
        _merge(api, change_set.change_set_id)
        for change_set in api.change_sets(project_id, state=_OPEN_STATE)
        if change_set.title == SEED_CHANGE_SET_TITLE
    ]
    missing = [item for item in seed.items if not _is_present(api, project_id, item)]
    if missing:
        proposed = api.propose_change_set(
            project_id, SEED_CHANGE_SET_TITLE, [_create_edit(item) for item in missing]
        )
        _require_stored_as_written(proposed, missing)
        merged.append(_merge(api, proposed.change_set.change_set_id))
    return SeedReport(
        project_id=project_id,
        project_created=project_created,
        curated_kinds_added=curated_kinds_added,
        corpus_id=corpus_id,
        corpus_version=corpus_version,
        corpus_changed=corpus_changed,
        items_added=len(missing),
        items_present=len(seed.items) - len(missing),
        merged_change_set_ids=tuple(merged),
    )


def _project(api: DmwApiClient, name: str) -> tuple[str, bool]:
    matching = [project for project in api.projects() if project.name == name]
    if len(matching) > 1:
        message = f"You see {len(matching)} projects named {name!r}; rename all but one."
        raise SeedingFailedError(message)
    if matching:
        return matching[0].id, False
    return api.create_project(name).id, True


def _make_curator(
    api: DmwApiClient, project_id: str, user: SignedInUser, seed: ProcessSeed
) -> tuple[str, ...]:
    """Make `user` curator of every item kind the seed has, where they are not yet: the
    merge needs an approval of every item (reviews.md R-2)."""
    curated = {
        assignment.item_kind
        for assignment in api.curator_assignments(project_id)
        if assignment.user_id == user.id and assignment.item_id is None
    }
    kinds = sorted({item.kind.value for item in seed.items} - curated)
    for kind in kinds:
        api.assign_curator(project_id, user.id, kind)
    return tuple(kinds)


def _import_corpus(api: DmwApiClient, project_id: str, seed: ProcessSeed) -> tuple[str, str, bool]:
    corpus = seed.corpus
    existing = [entry for entry in api.corpora(project_id) if entry.name == corpus.name]
    summary = (
        existing[0] if existing else api.create_corpus(project_id, corpus.name, corpus.segmentation)
    )
    imported = api.import_json_lines(summary.corpus_id, corpus.documents_json_lines)
    return summary.corpus_id, imported.version, imported.created_version


def _is_present(api: DmwApiClient, project_id: str, item: SeedItem) -> bool:
    return api.item_reference(project_id, str(item.file.item_id)) is not None


def _create_edit(item: SeedItem) -> JsonValue:
    content: JsonValue = item.file.content.model_dump(mode="json")
    return {"operation": "create", "item_id": str(item.file.item_id), "content": content}


def _require_stored_as_written(proposed: ChangeSetHead, items: list[SeedItem]) -> None:
    """Definitions must land byte for byte, or the versions other definitions pin would not
    resolve. The change set stays open for a curator to scrap."""
    stored = {change.item_id: change.new for change in proposed.items}
    changed = [
        item.path.name
        for item in items
        if item.stored_as_written
        and stored.get(str(item.file.item_id)) != f"{item.file.item_id}@{item.blob}"
    ]
    if changed:
        message = (
            f"These seed files are not in their canonical form: {', '.join(changed)}. "
            "Run `uv run python seed/processes/repin.py` and seed again; scrap change set "
            f"{proposed.change_set.change_set_id} in Reviews."
        )
        raise SeedingFailedError(message)


def _merge(api: DmwApiClient, change_set_id: str) -> str:
    """Merge the change set if its checks pass; a failing check is for a curator to look
    at, so it stops seeding and the change set stays open."""
    review = api.review(change_set_id)
    findings = review.open_findings
    if findings.needs_acknowledgement:
        message = (
            f"The seed's change set {change_set_id} needs a curator's look before merging: "
            f"failing checks {findings.failing_check_ids or 'none'}, not runnable "
            f"{findings.not_runnable_check_ids or 'none'}, "
            f"{findings.conflict_finding_count} conflicts. Open it in Reviews."
        )
        raise SeedingFailedError(message)
    if not review.summary.caller_can_merge:
        message = f"You may not merge change set {change_set_id}: some items lack a curator."
        raise SeedingFailedError(message)
    api.merge(change_set_id, review.review.head, SEED_MERGE_REASON)
    return change_set_id
