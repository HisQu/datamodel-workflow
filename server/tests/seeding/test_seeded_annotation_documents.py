"""Spec (TR-B4-04): a seeded annotation set names the loaded corpus's document, found by key.

A seed's annotation sets were made on the corpus its recordings name; a load imports the corpus
anew. After the load, the document lists the set, and a document whose loaded text differs
keeps the set on its recorded version (its offsets would point into other text).
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from dmw.content.public.project import read_item_file
from dmw.kernel.digests import sha256_digest
from dmw.kernel.ids import ItemId
from dmw.kernel.json_forms import compact_json_text, readable_json_bytes
from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from dmw.seeding.document_versions import RecordedDocument, with_loaded_documents
from dmw.seeding.process_seed import SeedItem, SeedLayer
from tests.seed.seed_files import SEED_DIRECTORY
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

RG_SEED = SEED_DIRECTORY.parent / "rg"
RECORDED = f"{ItemId.generate()}@{'a' * 40}"
"""The document's version in the corpus the seed was made on."""


def _annotation_set(item_id: str) -> SeedItem:
    content = readable_json_bytes(
        {
            "content": {
                "annotations": [
                    {
                        "end": 3,
                        "label": "person",
                        "note": "",
                        "quote": "Ada",
                        "segment": f"{RECORDED}#body",
                        "start": 0,
                    }
                ],
                "document": RECORDED,
                "label_list": f"{ItemId.generate()}@{'2' * 40}",
            },
            "derived_from": [RECORDED],
            "description": "Fictional reviewed annotations.",
            "format": "dmw-artifact/1",
            "item_id": item_id,
            "media_type": "application/json",
            "name": "Annotations of a fictional entry",
            "schema": "dmw-annotation-set/1",
        }
    )
    return SeedItem(
        path=Path("annotations.json"),
        file=read_item_file(content),
        stored_as_written=True,
        content=content,
    )


@pytest.mark.mongo_integration
@pytest.mark.parametrize("text", ["as recorded", "changed since"])
def test_a_seeded_annotation_set_names_the_loaded_document_of_its_key(
    client: TestClient, text: str
) -> None:
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    seed = read_process_seed(SEED_DIRECTORY)
    assert seed.corpus is not None
    assert seed.corpus.documents_json_lines is not None
    first = json.loads(seed.corpus.documents_json_lines.splitlines()[0])
    recorded_text = first["text"] if text == "as recorded" else first["text"] + " (since edited)"
    item_id = str(ItemId.generate())
    annotations = SeedLayer(
        "annotations", (_annotation_set(item_id),), seed.layers[0].existing_items
    )
    seed = replace(
        seed,
        layers=(*seed.layers, annotations),
        recorded_documents=(
            RecordedDocument(str(first["key"]), RECORDED, sha256_digest(recorded_text.encode())),
        ),
    )

    report = seed_processes(api, seed, project_name=f"Fictional annotations, {text}", user=user)

    assert report.corpus is not None
    corpus_id, commit = report.corpus.corpus_version.split("@")
    page = api.json(
        "GET", f"/corpora/{corpus_id}/versions/{commit}/documents", query={"query": first["key"]}
    )
    assert isinstance(page, dict)
    assert isinstance(page["documents"], list)
    [loaded] = [d for d in page["documents"] if isinstance(d, dict) and d["key"] == first["key"]]
    reference = str(loaded["reference"])
    document_id = reference.split("@", 1)[0]
    listed = api.json(
        "GET", f"/projects/{report.project_id}/content/documents/{document_id}/annotation-sets"
    )
    assert isinstance(listed, dict)
    assert isinstance(listed["items"], list)
    stored = read_item_file(api.item_file(str(api.item_reference(report.project_id, item_id))))
    named = compact_json_text(stored.content.model_dump(mode="json"))
    if text == "as recorded":
        assert len(listed["items"]) == 1
        assert RECORDED not in named
        assert f"{reference}#body" in named
    else:
        assert listed["items"] == []
        assert RECORDED in named


def test_every_annotation_set_the_rg_seed_ships_has_a_recorded_document() -> None:
    """Each shipped set names a document the seed records by key: in its saved runs, or in its
    document records when no run records that version."""
    seed = read_process_seed(RG_SEED, without_saved_runs=True)
    loaded = {d.version: f"{d.version.split('@')[0]}@{'f' * 40}" for d in seed.recorded_documents}

    mapped = with_loaded_documents(seed, loaded)

    sets = [
        (item, after)
        for layer, mapped_layer in zip(seed.layers, mapped.layers, strict=True)
        for item, after in zip(layer.items, mapped_layer.items, strict=True)
        if b"dmw-annotation-set/1" in item.content
    ]
    assert len(sets) == 4
    assert all(item.content != after.content for item, after in sets)
