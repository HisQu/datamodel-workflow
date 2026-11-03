"""Spec (TR-B4-04): a seeded annotation set names the loaded corpus's document, found by key.

A seed's annotation sets were made on the corpus its recordings name; a load imports the corpus
anew. After the load, the document lists the set, and a document whose loaded text differs
keeps the set on its recorded version (its offsets would point into other text).

The same holds for a seeded few-shot example's `source` (F158): example ranking reads the
source document's corpus vectors and leaves out the subject's own examples by it
(vector-search.md V-7), so a source on a recorded version would never rank.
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
from dmw.seeding.document_versions import RecordedDocument
from dmw.seeding.process_seed import SeedItem, SeedLayer
from tests.seed.seed_files import SEED_DIRECTORY
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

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


def _few_shot_example(item_id: str) -> SeedItem:
    content = readable_json_bytes(
        {
            "format": "dmw-few-shot-example/1",
            "input_text": "Ada of Nowhere",
            "item_id": item_id,
            "name": "A fictional entry's instance data",
            "notes": "",
            "output_turtle": "<https://example.org/ada> a <https://example.org/Person> .\n",
            "source": RECORDED,
            "tags": ["abox"],
        }
    )
    return SeedItem(
        path=Path("example.json"),
        file=read_item_file(content),
        stored_as_written=False,
        content=content,
    )


@pytest.mark.mongo_integration
@pytest.mark.parametrize("text", ["as recorded", "changed since"])
def test_a_seeded_few_shot_example_names_the_loaded_document_of_its_key_as_its_source(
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
    examples = SeedLayer("examples", (_few_shot_example(item_id),), seed.layers[0].existing_items)
    seed = replace(
        seed,
        layers=(*seed.layers, examples),
        recorded_documents=(
            RecordedDocument(str(first["key"]), RECORDED, sha256_digest(recorded_text.encode())),
        ),
    )

    report = seed_processes(api, seed, project_name=f"Fictional example, {text}", user=user)

    assert report.corpus is not None
    corpus_id, commit = report.corpus.corpus_version.split("@")
    page = api.json(
        "GET", f"/corpora/{corpus_id}/versions/{commit}/documents", query={"query": first["key"]}
    )
    assert isinstance(page, dict)
    assert isinstance(page["documents"], list)
    [loaded] = [d for d in page["documents"] if isinstance(d, dict) and d["key"] == first["key"]]
    stored = read_item_file(api.item_file(str(api.item_reference(report.project_id, item_id))))
    source = stored.content.model_dump(mode="json")["source"]
    assert source == (str(loaded["reference"]) if text == "as recorded" else RECORDED)
