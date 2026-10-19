"""The upload's requests, against a fake API that answers like the server's routes."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import pytest

from dmw_rg.conversion_output import ChunkLimits, open_conversion
from dmw_rg.upload import UploadError, UploadTarget, upload

if TYPE_CHECKING:
    from pathlib import Path

CORPUS = "corpus-1"


@dataclass
class FakeApi:
    """Records each request; every import makes a new commit `c<n>`."""

    corpus_segmentation: object = None
    requests: list[tuple[str, str, dict[str, str]]] = field(default_factory=list)
    imported_keys: list[list[str]] = field(default_factory=list)

    def request_json(
        self,
        method: str,
        route: str,
        *,
        body: bytes | None = None,
        media_type: str = "application/json",
        query: dict[str, str] | None = None,
    ) -> object:
        self.requests.append((method, route, dict(query or {})))
        if route == "/projects":
            return {"id": "project-1"}
        if route == "/projects/project-1/corpora":
            assert body is not None
            self.corpus_segmentation = json.loads(body)["segmentation"]
            return {"corpus_id": CORPUS, "latest_version": f"{CORPUS}@c0"}
        if route == f"/corpora/{CORPUS}":
            return {"latest_version": f"{CORPUS}@c0", "segmentation": self.corpus_segmentation}
        if route == f"/corpora/{CORPUS}/imports/json-lines":
            assert body is not None
            assert media_type == "application/x-ndjson"
            keys = [json.loads(line)["key"] for line in body.splitlines()]
            self.imported_keys.append(keys)
            return {
                "version": f"{CORPUS}@c{len(self.imported_keys)}",
                "added_item_ids": keys,
                "modified_item_ids": [],
                "unchanged_item_ids": [],
                "removed_item_ids": [],
            }
        message = f"unexpected request {method} {route}"
        raise AssertionError(message)


NEW_TARGET = UploadTarget(
    project_id=None, project_name="RG", corpus_id=None, corpus_name="Repertorium Germanicum"
)


def test_each_volume_is_imported_in_chunks_on_the_previous_version(
    converted_directory: Path,
) -> None:
    api = FakeApi()
    conversion = open_conversion(converted_directory)
    version = upload(api, conversion, NEW_TARGET, ChunkLimits(1_000_000, 3), single_version=False)
    assert version == f"{CORPUS}@c4"
    assert api.corpus_segmentation == json.loads(conversion.segmentation_text)
    # RG 1 has four entries, so it takes two chunks; chunks never mix volumes.
    assert [len(keys) for keys in api.imported_keys] == [3, 1, 2, 2]
    imports = [query for _, route, query in api.requests if route.endswith("/json-lines")]
    assert [query["expected_version"] for query in imports] == ["c0", "c1", "c2", "c3"]
    assert {query["mode"] for query in imports} == {"upsert"}
    assert all("segmentation" not in query for query in imports)


def test_a_corpus_with_another_segmentation_gets_it_with_the_first_chunk(
    converted_directory: Path,
) -> None:
    api = FakeApi(corpus_segmentation={"format": "dmw-segmentation/1", "rules": {}})
    target = UploadTarget(project_id="project-1", project_name="", corpus_id=CORPUS, corpus_name="")
    upload(
        api,
        open_conversion(converted_directory),
        target,
        ChunkLimits(1_000_000, 100),
        single_version=False,
    )
    imports = [query for _, route, query in api.requests if route.endswith("/json-lines")]
    assert "segmentation" in imports[0]
    assert all("segmentation" not in query for query in imports[1:])
    assert ("POST", "/projects", {}) not in api.requests


def test_a_single_version_is_one_replace_all_import_or_refused(
    converted_directory: Path,
) -> None:
    api = FakeApi()
    conversion = open_conversion(converted_directory)
    upload(api, conversion, NEW_TARGET, ChunkLimits(1_000_000, 100), single_version=True)
    assert [len(keys) for keys in api.imported_keys] == [8]
    assert api.requests[-1][2]["mode"] == "replace_all"
    with pytest.raises(UploadError, match="does not fit one import"):
        upload(FakeApi(), conversion, NEW_TARGET, ChunkLimits(1_000_000, 5), single_version=True)
