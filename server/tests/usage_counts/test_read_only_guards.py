"""Spec: the usage counts cannot write. The read-only database view refuses every write and
index creation before the wrapped collection sees it, and the command refuses to start while
the content repositories are writable, printing only that category. In process, no database."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Protocol

import pytest

from dmw.kernel.config import LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.persistence.documents import IndexDefinition, SortDirection
from dmw.kernel.persistence.read_only import ReadOnlyDocumentCollection
from dmw.usage_counts.command import main

if TYPE_CHECKING:
    from collections.abc import Awaitable
    from pathlib import Path

    from dmw.kernel.persistence.documents import Document


class _Call(Protocol):
    def __call__(self, *_arguments: object, **_keywords: object) -> Awaitable[object]: ...


class _Recording:
    """A collection that records every call that reaches it."""

    name = "fictional_records"

    def __init__(self) -> None:
        self.calls: list[str] = []

    def __getattr__(self, operation: str) -> _Call:
        async def record(*_arguments: object, **_keywords: object) -> object:
            self.calls.append(operation)
            return 0

        return record


DOCUMENT: Document = {"_id": "fictional"}
WRITES: list[tuple[str, tuple[object, ...]]] = [
    ("insert_one", (DOCUMENT,)),
    ("insert_many", ([DOCUMENT],)),
    ("update_one", (DOCUMENT, {"$set": {"a": 1}})),
    ("update_many", (DOCUMENT, {"$set": {"a": 1}})),
    ("find_one_and_update", (DOCUMENT, {"$set": {"a": 1}})),
    ("delete_one", (DOCUMENT,)),
    ("delete_many", (DOCUMENT,)),
    (
        "ensure_indexes",
        ([IndexDefinition(name="fictional", keys=(("a", SortDirection.ASCENDING),))],),
    ),
]


@pytest.mark.asyncio
@pytest.mark.parametrize(("operation", "arguments"), WRITES)
async def test_a_write_through_the_read_only_view_never_reaches_the_collection(
    operation: str, arguments: tuple[object, ...]
) -> None:
    wrapped = _Recording()
    view = ReadOnlyDocumentCollection(wrapped)  # type: ignore[arg-type]

    with pytest.raises(DmwError) as refused:
        await getattr(view, operation)(*arguments)

    assert refused.value.code is ErrorCode.PERMISSION_DENIED
    assert wrapped.calls == []


@pytest.mark.asyncio
async def test_a_read_passes_through() -> None:
    wrapped = _Recording()

    await ReadOnlyDocumentCollection(wrapped).count(DOCUMENT)  # type: ignore[arg-type]

    assert wrapped.calls == ["count"]


def test_the_command_refuses_writable_repositories_and_prints_only_the_category(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repositories = tmp_path / "repositories"
    repositories.mkdir()
    configuration = tmp_path / "local.toml"
    configuration.write_text(
        f'[content]\nrepositories_root_directory = "{repositories.as_posix()}"\n',
        encoding="utf-8",
    )
    monkeypatch.setenv(LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE, str(configuration))

    exit_code = main(["--project", "alpha=01a19ba8-1586-73b0-b82f-5c64b5a84cc0"])

    assert exit_code != 0
    assert json.loads(capsys.readouterr().out) == {
        "format": "dmw-usage-counts/1",
        "error": {"category": "write_path_reachable"},
    }
