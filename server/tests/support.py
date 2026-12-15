"""Helpers shared by tests. Fixtures live in conftest.py."""

from __future__ import annotations

import json
import os
import socket
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.kernel.config import (
    ENVIRONMENT_VARIABLE_PREFIX,
    ROUTINE_CHANGE_KINDS,
    TEST_ENVIRONMENT_VARIABLE_PREFIX,
    DmwSettings,
    load_settings,
)
from dmw.kernel.data_volume import DataVolume
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    import io
    from collections.abc import Callable, Collection, Iterable

    import pytest
    from pydantic import JsonValue

    from dmw.accounts import ItemKindName, Principal
    from dmw.content import ContentModule
    from dmw.content.public.project import ItemLocation
    from dmw.content.public.reviews import ReviewDecision
    from dmw.kernel.config import ChangeKind
    from dmw.kernel.ids import ChangeSetId, ItemId, ProjectId, UserId

MONGO_INTEGRATION_MARKER: Final = "mongo_integration"
LIBRARY_INSTALL_MARKER: Final = "library_install"
"""A test that installs the shipped library (`server/seed/library`) in a database of its own,
which takes minutes: these tests run first, side by side on separate xdist workers."""

ROOMY_DATA_VOLUME: Final = DataVolume(Path(), 0)
"""A data volume whose floor is nothing: the free-space guard never refuses."""
FREE_DISK_FLOOR_VARIABLE: Final = "DMW_CONTENT__HOSTING__MINIMUM_FREE_DISK_BYTES"
"""`content.hosting.minimum_free_disk_bytes` from the environment, which every test's
settings read first (`isolated_environment` sets it to 0; a guard's own test raises it)."""


def settings_with_local_configuration(tmp_path: Path, local_configuration: str) -> DmwSettings:
    """Settings from the real defaults file, overridden by `local_configuration` (TOML).
    The knowledge store goes into `tmp_path` unless the configuration places it."""
    if "[data.knowledge]" not in local_configuration:
        store = (tmp_path / "knowledge-store").as_posix()
        local_configuration += f'\n[data.knowledge]\nstore_directory = "{store}"\n'
    local_configuration_file = tmp_path / "local.toml"
    local_configuration_file.write_text(local_configuration, encoding="utf-8")
    return load_settings(local_configuration_file=local_configuration_file)


def clear_dmw_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the developer's DMW_ environment variables out of a test's settings. DMW_TEST_
    variables name no setting (the loader skips them) and stay: the gate's Docker labels
    (DMW_TEST_DOCKER_LABELS) must reach what a test creates, or the fleet stops a declared
    neighbour for an unlabelled container (batch 19's gate, 1 Nov)."""
    for name in list(os.environ):
        upper = name.upper()
        if upper.startswith(ENVIRONMENT_VARIABLE_PREFIX) and not upper.startswith(
            TEST_ENVIRONMENT_VARIABLE_PREFIX
        ):
            monkeypatch.delenv(name)


def unused_local_port() -> int:
    """A TCP port on 127.0.0.1 that nothing listens on right now."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        port: int = probe.getsockname()[1]
    return port


@dataclass(frozen=True, slots=True)
class FakePins:
    """Module A's admission of library pins for tool tests: every pin is admitted except
    of the libraries in `refused`; `asked` keeps what each admission named."""

    refused: frozenset[ProjectId] = frozenset()
    asked: list[tuple[ProjectId, frozenset[ProjectId]]] = field(default_factory=list)

    async def require_pinnable(
        self, principal: Principal, project_id: ProjectId, libraries: Iterable[ProjectId]
    ) -> None:
        del principal
        named = frozenset(libraries)
        self.asked.append((project_id, named))
        if named & self.refused:
            raise DmwError(ErrorCode.PERMISSION_DENIED, "You may not pin this library here.")


def sole_curator(_author: UserId, _kind: ChangeKind, _item: ItemLocation) -> bool:
    """Module A's self-merge answer (ADR-0028-D3) where the author is the project's only
    member: under the shipped rows their own coverage of every class counts."""
    return False


def in_a_strict_team(_author: UserId, kind: ChangeKind, _item: ItemLocation) -> bool:
    """Module A's self-merge answer in a team project whose rows ask for review (`only_when_alone`,
    the shipped rows before 14 Dec): an author's own coverage of a data model, executable or
    governance change needs another curator; of a routine one it counts."""
    return kind not in ROUTINE_CHANGE_KINDS


async def decisions_of(
    content: ContentModule, change_set_id: ChangeSetId
) -> tuple[ReviewDecision, ...]:
    """A change set's recorded review decisions, as its review page lists them."""
    page = await content.reviews.review_view(
        change_set_id, caller_covered=frozenset(), second_reviewer_required=sole_curator
    )
    return page.decisions


@dataclass(frozen=True, slots=True)
class FakeMergeRules:
    """Module A's merge rules for tool tests: the project's only member, whose own coverage of
    every class counts."""

    async def second_reviewer_rule(
        self, project_id: ProjectId
    ) -> Callable[[UserId, ChangeKind, ItemKindName, ItemId], bool]:
        del project_id
        return lambda _author, _kind, _item_kind, _item: False


@dataclass(frozen=True, slots=True)
class FakeLibraryPins:
    """`FakePins` for module C's port, which names the acting user: every pin is admitted
    except of the libraries in `refused`; `asked` keeps project, actor and libraries."""

    refused: set[ProjectId] = field(default_factory=set)
    asked: list[tuple[ProjectId, UserId, frozenset[ProjectId]]] = field(default_factory=list)

    async def require_pinnable(
        self, project_id: ProjectId, actor: UserId, libraries: Collection[ProjectId]
    ) -> None:
        named = frozenset(libraries)
        self.asked.append((project_id, actor, named))
        if named & self.refused:
            raise DmwError(ErrorCode.PERMISSION_DENIED, "You may not pin this library here.")


async def admit_any_pins(libraries: frozenset[ProjectId]) -> None:
    """The pin admission of test setup, which writes fictional content as a trusted seed
    does: every pin is admitted. Tests of the rule itself use module A's or `FakePins`."""
    del libraries


class JsonLogCapture:
    """The JSON lines DMW would write, formatted when emitted (as in production)."""

    def __init__(self, stream: io.StringIO) -> None:
        self._stream = stream

    def entries(self) -> list[dict[str, JsonValue]]:
        return [json.loads(line) for line in self._stream.getvalue().splitlines() if line]

    def entries_at_level(self, level: str) -> list[dict[str, JsonValue]]:
        return [entry for entry in self.entries() if entry["level"] == level]


def at(value: object, *path: str | int) -> object:
    """The part of decoded JSON at `path`, checking each step's type on the way."""
    for key in path:
        if isinstance(key, int):
            assert isinstance(value, list), f"expected a list at {key}"
            value = value[key]
        else:
            assert isinstance(value, dict), f"expected an object at {key}"
            value = value[key]
    return value


def each(value: object, *path: str | int) -> list[object]:
    """Every element of the list at `path`."""
    found = at(value, *path)
    assert isinstance(found, list)
    return list(found)


def facts_of(thread: object) -> dict[str, JsonValue]:
    """What a Thread body says of it now (`facts`, W-22)."""
    facts = at(thread, "facts")
    assert isinstance(facts, dict)
    return facts


def through_entry(thread: object) -> int:
    """The entry a Thread body's facts reflect: the last one it saw."""
    entry = at(thread, "facts", "projection", "through_entry")
    assert isinstance(entry, int)
    return entry


def step_progress(thread: object) -> dict[str, object]:
    """A Thread body's progress by step key (`facts.detail.steps`, W-22)."""
    return {
        str(at(step, "step_key")): at(step, "progress")
        for step in each(thread, "facts", "detail", "steps")
    }


def workflow_of(thread: object) -> str | None:
    """The Workflow version a Thread body follows, or `None` for a free Thread."""
    workflow = at(thread, "facts", "projection", "workflow")
    if workflow is None:
        return None
    reference = at(workflow, "reference")
    assert isinstance(reference, str)
    return reference


def waiting_request(thread: object) -> int | None:
    """The entry of a Thread body's person step waiting for its answer, or `None`."""
    waiting = at(thread, "facts", "projection", "open_human_step")
    if waiting is None:
        return None
    entry = at(waiting, "request_entry")
    assert isinstance(entry, int)
    return entry
