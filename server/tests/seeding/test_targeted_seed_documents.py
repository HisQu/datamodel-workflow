"""A targeted seed's document records name the documents of the project's own corpus.

Spec: vector-search.md V-7: an example whose source document is not in the Run's corpus is
never chosen (`not_in_corpus`). A targeted seed imports no corpus, so its few-shot examples
must name the documents of the corpus the project already holds, matched by key and text
digest as a full seed's are (document_versions.py); a record that does not match fails the
load before it writes the example. Review round 4 of rg-daniel-import (R4-1), 9 Dec 2026.
Fictional seed and texts only.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.project import FewShotExampleContent, read_item_file
from dmw.kernel.digests import sha256_digest
from dmw.kernel.json_forms import compact_json_text
from dmw.seeding import (
    DmwApiClient,
    SeedingFailedError,
    read_process_seed,
    seed_processes,
)
from tests.seed.seed_files import SEED_DIRECTORY
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport

if TYPE_CHECKING:
    from pathlib import Path

    from fastapi.testclient import TestClient

PROJECT: Final = "Fictional targeted examples"
EXAMPLE: Final = "01a25c00-0000-7000-8000-000000000001"
RECORDED: Final = "01a25c00-0000-7000-8000-000000000002@" + "a" * 40
"""The example's document in the corpus the seed was made on: never this server's."""


def _targeted_seed(tmp_path: Path, key: str, text_sha256: str) -> Path:
    seed = tmp_path / "examples"
    (seed / "items" / "few-shot-examples").mkdir(parents=True)
    example = {
        "format": "dmw-few-shot-example/1",
        "item_id": EXAMPLE,
        "name": "A fictional worked entry",
        "input_text": "Ortwinus Fabelmann cler.",
        "source": RECORDED,
        "output_turtle": '<https://example.invalid/a> <https://example.invalid/b> "c" .\n',
        "notes": "",
        "tags": [],
    }
    records = {
        "format": "dmw-seed-document-records/1",
        "description": "Fictional.",
        "documents": [{"key": key, "version": RECORDED, "text_sha256": text_sha256}],
    }
    manifest = {
        "format": "dmw-seed/2",
        "items": ["items"],
        "replaces": {EXAMPLE: None},
        "document_records": "document-records.json",
    }
    (seed / "items" / "few-shot-examples" / "worked.json").write_text(
        compact_json_text(example), encoding="utf-8"
    )
    (seed / "document-records.json").write_text(compact_json_text(records), encoding="utf-8")
    (seed / "seed.json").write_text(compact_json_text(manifest), encoding="utf-8")
    return seed


@pytest.mark.mongo_integration
@pytest.mark.parametrize("same_text", [True, False])
def test_a_targeted_seeds_example_names_the_document_of_the_projects_corpus(
    client: TestClient, tmp_path: Path, *, same_text: bool
) -> None:
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    seeded = seed_processes(api, read_process_seed(SEED_DIRECTORY), project_name=PROJECT, user=user)
    assert seeded.corpus is not None
    corpus_id, commit = seeded.corpus.corpus_version.split("@")
    page = api.json("GET", f"/corpora/{corpus_id}/versions/{commit}/documents")
    assert isinstance(page, dict)
    assert isinstance(page["documents"], list)
    document = page["documents"][0]
    assert isinstance(document, dict)
    opened = api.json("GET", f"/content/documents/{document['reference']}")
    assert isinstance(opened, dict)
    text = str(opened["text"]) if same_text else "Another fictional text."
    targeted = _targeted_seed(tmp_path, str(document["key"]), sha256_digest(text.encode()))

    if not same_text:
        with pytest.raises(SeedingFailedError, match=str(document["key"])):
            seed_processes(api, read_process_seed(targeted), project_name=PROJECT, user=user)
        assert api.item_reference(seeded.project_id, EXAMPLE) is None
        return
    seed_processes(api, read_process_seed(targeted), project_name=PROJECT, user=user)

    reference = api.item_reference(seeded.project_id, EXAMPLE)
    assert reference is not None
    stored = read_item_file(api.item_file(reference)).content
    assert isinstance(stored, FewShotExampleContent)
    assert stored.source == document["reference"]
