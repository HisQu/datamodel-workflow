"""A fake connector staging a tool run's file sets as the connector does (`tool_runs/2`, the
tool-agnostic connector's design §3.2), for tests that run a shipped tool for real: each set's
listing read in pages through the turn's `file_read` access and checked against the digest in
the run, each file's bytes fetched and checked against its entry's digest, then written under
`inputs/<input>/` with a checked listing under `listings/`, as `run.json` names them. What the
server lists and what it serves must agree, or the test fails. Fictional data only."""

from __future__ import annotations

import base64
import hashlib
from typing import TYPE_CHECKING

from dmw.kernel.json_forms import compact_json_text
from dmw.threads.protocol.run_files import StagedFile, StagedFileSet
from dmw.threads.protocol.tool_runs import (
    FILE_CONTENTS_PAGE_FILES,
    FileContentsPage,
    FileSetEntry,
    FileSetPage,
    file_set_line,
)
from tests.support import at
from tests.threads.tool_run_support import run_of

if TYPE_CHECKING:
    from pathlib import Path

    from starlette.testclient import TestClient


def stage_file_sets(client: TestClient, start: object, folder: Path) -> dict[str, StagedFileSet]:
    """The run's file sets staged in the run folder `folder`, by input name."""
    sets = run_of(start).file_sets
    if not sets:
        return {}
    url, token = str(at(start, "file_read", "url")), str(at(start, "file_read", "token"))
    headers = {"Authorization": f"Bearer {token}"}
    staged: dict[str, StagedFileSet] = {}
    for name, reference in sets.items():
        entries = _listing(client, f"{url}/{name}", headers)
        digest = hashlib.sha256("".join(file_set_line(entry) for entry in entries).encode())
        assert f"sha256:{digest.hexdigest()}" == reference.digest, f"{name}: listing digest"
        assert len(entries) == reference.file_count, f"{name}: file count"
        files = folder / "inputs" / name
        lines: list[str] = []
        for first in range(0, len(entries), FILE_CONTENTS_PAGE_FILES):
            batch = entries[first : first + FILE_CONTENTS_PAGE_FILES]
            for entry, data in zip(
                batch, _contents(client, f"{url}/{name}", headers, batch), strict=True
            ):
                assert _matches(entry.digest, data), f"{name}/{entry.path}: file digest"
                target = files / entry.path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                line = StagedFile(**entry.model_dump(), file=str(target))
                lines.append(compact_json_text(line.model_dump(mode="json")) + "\n")
        listing = folder / "listings" / f"{name}.jsonl"
        listing.parent.mkdir(parents=True, exist_ok=True)
        listing.write_text("".join(lines), encoding="utf-8")
        files.mkdir(parents=True, exist_ok=True)
        staged[name] = StagedFileSet(
            folder=str(files), listing=str(listing), file_count=len(entries)
        )
    return staged


def _listing(client: TestClient, url: str, headers: dict[str, str]) -> list[FileSetEntry]:
    entries: list[FileSetEntry] = []
    offset: int | None = 0
    while offset is not None:
        response = client.get(url, params={"offset": offset}, headers=headers)
        assert response.status_code == 200, response.text
        page = FileSetPage.model_validate_json(response.content)
        entries.extend(page.entries)
        offset = page.next_offset
    return entries


def _contents(
    client: TestClient, url: str, headers: dict[str, str], entries: list[FileSetEntry]
) -> list[bytes]:
    """The entries' bytes in order; the server may answer a few per page."""
    found: list[bytes] = []
    while len(found) < len(entries):
        paths = [entry.path for entry in entries[len(found) :]]
        response = client.post(f"{url}/contents", json={"paths": paths}, headers=headers)
        assert response.status_code == 200, response.text
        page = FileContentsPage.model_validate_json(response.content)
        assert page.files, "a contents page holds at least one file"
        for file, path in zip(page.files, paths, strict=False):
            assert file.path == path, "files come in the order asked"
            found.append(base64.b64decode(file.base64))
    return found


def _matches(digest: str, data: bytes) -> bool:
    kind, _, expected = digest.partition(":")
    if kind == "sha256":
        return hashlib.sha256(data).hexdigest() == expected
    header = f"blob {len(data)}\0".encode()
    if kind == "git-blob-sha1":
        return hashlib.sha1(header + data, usedforsecurity=False).hexdigest() == expected
    return kind == "git-blob-sha256" and hashlib.sha256(header + data).hexdigest() == expected
