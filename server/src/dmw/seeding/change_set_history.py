"""Recorded change sets without a Thread (`dmw-change-set-history/1`): the merged changes
that made earlier versions of a seed's items, replayed in order so that exact pins to
those versions resolve on a fresh server (process-governance.md PG-5).

A library seed keeps its items' history in a `history/` folder (`seed.json`, `history`),
replayed before its `items/` layer: a saved run of another project that ran on an earlier
library version finds that version. A project seed may also keep, among its saved runs,
history files of curator change sets made outside a Thread; they are replayed in file-name
order with the runs.

Export (`dmw-seed-export --with-history`) reads only through the HTTP API: for each
exported item, every merged change set that brought one of its versions, oldest merge
first, restricted to the exported items, so a library's history holds none of the
project data the same change sets touched.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, Literal

from pydantic import BaseModel, ConfigDict

from dmw.kernel.json_forms import readable_json_bytes
from dmw.kernel.refs import CollectionVersionRef
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.saved_runs import ReplayedChangeSet, recorded_change_set

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
    from pathlib import Path

    from dmw.seeding.api_client import DmwApiClient, ItemVersionOrigin

CHANGE_SET_HISTORY_FORMAT: Final = "dmw-change-set-history/1"
HISTORY_SUFFIX: Final = ".json"
_VERSIONS_PAGE: Final = 500


class _Model(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class HistorySource(_Model):
    project: str
    model_version: str


class ChangeSetHistory(_Model):
    format: Literal["dmw-change-set-history/1"]
    exported_from: HistorySource
    change_sets: tuple[ReplayedChangeSet, ...]


def is_change_set_history(content: bytes) -> bool:
    return f'"format":"{CHANGE_SET_HISTORY_FORMAT}"'.encode() in content.replace(b" ", b"")


def read_change_set_history(content: bytes, *, shown_as: str) -> ChangeSetHistory:
    try:
        return ChangeSetHistory.model_validate_json(content)
    except ValueError as error:  # a ValidationError is a ValueError
        message = f"{shown_as} is not a {CHANGE_SET_HISTORY_FORMAT} file: {error}"
        raise SeedingFailedError(message) from error


def read_history_folder(folder: Path) -> tuple[ChangeSetHistory, ...]:
    """Every history file of the folder, in file-name order."""
    return tuple(
        read_change_set_history(path.read_bytes(), shown_as=str(path))
        for path in sorted(folder.glob(f"*{HISTORY_SUFFIX}"))
    )


def export_history(  # noqa: PLR0913 - the source, then what to keep
    api: DmwApiClient,
    *,
    project_id: str,
    project_name: str,
    model_version: str,
    origins: Mapping[str, Sequence[ItemVersionOrigin]],
    keeps: Callable[[str, str], bool],
    recorded_before: Collection[str],
    recorded_titles: Collection[str] = (),
    loader_title_prefix: str | None = None,
    heads: Mapping[str, Sequence[str]] | None = None,
) -> ChangeSetHistory:
    """The merged change sets that brought a version of the items in `origins` (item ID
    → its versions' origins), oldest merge first, each restricted to the items `keeps`
    (kind, item ID) selects, removed ones too, leaving out change sets in `recorded_before`
    (an earlier export) and replays of them (`recorded_titles`, their replay titles: a
    server that loaded the seed replayed them under new IDs), and the loader's own change
    sets for the seed, whose titles start with `loader_title_prefix`. `heads` names, per
    change set, earlier heads the seed's saved runs read, which become its revisions."""
    merge_order = _merge_order(api, project_id, model_version)
    merged_in: dict[str, str] = {}
    for item_origins in origins.values():
        for origin in item_origins:
            if origin.made_by is not None:
                commit = str(CollectionVersionRef.parse(origin.introduced_in).commit)
                merged_in.setdefault(origin.made_by.change_set_id, commit)
    unknown = sorted(commit for commit in merged_in.values() if commit not in merge_order)
    if unknown:
        message = f"The model version's history lacks the merges {', '.join(unknown)}."
        raise SeedingFailedError(message)
    ordered = sorted(
        (change_set for change_set in merged_in if change_set not in recorded_before),
        key=lambda change_set: merge_order[merged_in[change_set]],
    )
    return ChangeSetHistory(
        format=CHANGE_SET_HISTORY_FORMAT,
        exported_from=HistorySource(project=project_name, model_version=model_version),
        change_sets=tuple(
            restricted
            for change_set_id in ordered
            if (
                restricted := _restricted(
                    recorded_change_set(api, change_set_id, (heads or {}).get(change_set_id, ())),
                    keeps,
                )
            )
            is not None
            and restricted.replay_title not in recorded_titles
            and not (loader_title_prefix and restricted.title.startswith(loader_title_prefix))
        ),
    )


def history_bytes(history: ChangeSetHistory) -> bytes:
    return readable_json_bytes(history.model_dump(mode="json"))


def recorded_titles(histories: Iterable[ChangeSetHistory]) -> frozenset[str]:
    """The replay titles of the change sets the histories hold."""
    return frozenset(
        change_set.replay_title for history in histories for change_set in history.change_sets
    )


def recorded_ids(histories: Iterable[ChangeSetHistory]) -> frozenset[str]:
    return frozenset(
        change_set.recorded_change_set_id
        for history in histories
        for change_set in history.change_sets
    )


def _restricted(
    change_set: ReplayedChangeSet, keeps: Callable[[str, str], bool]
) -> ReplayedChangeSet | None:
    """The change set with only the kept items, in its final head and in each revision."""
    items = tuple(item for item in change_set.items if keeps(item.kind, item.item_id))
    revisions = tuple(
        revision.model_copy(
            update={
                "items": tuple(item for item in revision.items if keeps(item.kind, item.item_id))
            }
        )
        for revision in change_set.revisions
    )
    if not any(revision.items for revision in revisions):
        revisions = ()
    if not items and not revisions:
        return None
    history = change_set.review_history
    if history is not None:
        history = history.model_copy(
            update={
                "decisions": tuple(
                    decision.model_copy(
                        update={
                            "covered_items": tuple(
                                item
                                for item in decision.covered_items
                                if keeps(item.kind, item.item_id)
                            )
                        }
                    )
                    for decision in history.decisions
                )
            }
        )
    return change_set.model_copy(
        update={"items": items, "revisions": revisions, "review_history": history}
    )


def _merge_order(api: DmwApiClient, project_id: str, model_version: str) -> dict[str, int]:
    """Commit → its position in the model version's first-parent history, oldest first."""
    versions = api.json(
        "GET", f"/projects/{project_id}/content/versions", query={"limit": str(_VERSIONS_PAGE)}
    )
    commits = [
        str(CollectionVersionRef.parse(str(version["reference"])).commit)
        for version in (versions if isinstance(versions, list) else [])
        if isinstance(version, dict)
    ]
    if model_version in commits:
        commits = commits[commits.index(model_version) :]
    if len(commits) >= _VERSIONS_PAGE:
        message = f"The project has more than {_VERSIONS_PAGE} content versions to order."
        raise SeedingFailedError(message)
    return {commit: position for position, commit in enumerate(reversed(commits))}
