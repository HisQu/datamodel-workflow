from types import SimpleNamespace

import pytest

from scripts import backfill_annotation_spans as backfill_script


def test_apply_annotation_spans_preserves_unresolved_entities():
    result = backfill_script.apply_annotation_spans(
        "Abardus Alamannus",
        [
            {"type": "Person", "value": "Abardus"},
            {"type": "Ort", "value": "Roma"},
        ],
    )

    assert result.entities == [
        {"type": "Person", "value": "Abardus", "start": 0, "end": 7},
        {"type": "Ort", "value": "Roma"},
    ]
    assert result.omitted == [{"type": "Ort", "value": "Roma"}]
    assert result.inferred_count == 1


def test_apply_regest_annotation_spans_preserves_original_subentry_order():
    result = backfill_script.apply_regest_annotation_spans(
        header_text="Header text",
        subentry_texts=["Roma Roma", "presb. presb."],
        header_entities=[],
        subentry_entities=[
            {"type": "Bischof", "value": "presb.", "subentry_index": 1},
            {"type": "Ort", "value": "Roma", "subentry_index": 0},
            {"type": "Bischof", "value": "presb.", "subentry_index": 1},
        ],
    )

    assert result.omitted == []
    assert result.subentry_entities == [
        {
            "type": "Bischof",
            "value": "presb.",
            "subentry_index": 1,
            "start": 0,
            "end": 6,
        },
        {"type": "Ort", "value": "Roma", "subentry_index": 0, "start": 0, "end": 4},
        {
            "type": "Bischof",
            "value": "presb.",
            "subentry_index": 1,
            "start": 7,
            "end": 13,
        },
    ]


class _FakeUpdateResult:
    modified_count = 1


class _FakeCursor:
    def __init__(self, docs):
        self.docs = list(docs)
        self._index = 0

    def limit(self, limit):
        self.docs = self.docs[:limit]
        return self

    def __aiter__(self):
        return self

    async def __anext__(self):
        if self._index >= len(self.docs):
            raise StopAsyncIteration
        doc = self.docs[self._index]
        self._index += 1
        return doc


class _FakeCollection:
    def __init__(self, docs):
        self.docs = docs
        self.query = None
        self.updates = []

    def find(self, query):
        self.query = query
        return _FakeCursor(self.docs)

    async def update_one(self, filter_doc, update_doc):
        self.updates.append((filter_doc, update_doc))
        return _FakeUpdateResult()


@pytest.mark.asyncio
async def test_backfill_collection_dry_run_preserves_docs_without_writing(monkeypatch):
    collection = _FakeCollection(
        [
            {
                "_id": "doc-1",
                "regest_id": "10100006",
                "version": "1.3.2",
                "header_entities": [{"type": "Person", "value": "Abardus"}],
                "subentry_entities": [
                    {"type": "Bischof", "value": "presb.", "subentry_index": 1}
                ],
            }
        ]
    )

    async def _fake_get_collection(_db_name, _collection_name):
        return collection

    async def _fake_get_raw(_regest_id):
        return SimpleNamespace(
            header="Abardus Alamannus",
            subentries=["presb. in Maguntia"],
        )

    monkeypatch.setattr(
        backfill_script,
        "_get_annotation_collection",
        _fake_get_collection,
    )
    monkeypatch.setattr(backfill_script, "_get_raw_regest", _fake_get_raw)

    stats = await backfill_script._backfill_collection(
        db_name="UserData",
        collection_name="annotations",
        query={"version": {"$in": ["1.3.2"]}},
        limit=None,
        write=False,
        subentry_index_base="one",
    )

    assert collection.updates == []
    assert stats.scanned == 1
    assert stats.would_update == 1
    assert stats.inferred_entities == 2
    assert stats.omitted_entities == 0


@pytest.mark.asyncio
async def test_backfill_collection_writes_spans_and_zero_based_indices(monkeypatch):
    collection = _FakeCollection(
        [
            {
                "_id": "doc-1",
                "regest_id": "10100006",
                "version": "1.3.2",
                "header_entities": [{"type": "Person", "value": "Abardus"}],
                "subentry_entities": [
                    {"type": "Bischof", "value": "presb.", "subentry_index": 1}
                ],
            }
        ]
    )

    async def _fake_get_collection(_db_name, _collection_name):
        return collection

    async def _fake_get_raw(_regest_id):
        return SimpleNamespace(
            header="Abardus Alamannus",
            subentries=["presb. in Maguntia"],
        )

    monkeypatch.setattr(
        backfill_script,
        "_get_annotation_collection",
        _fake_get_collection,
    )
    monkeypatch.setattr(backfill_script, "_get_raw_regest", _fake_get_raw)

    stats = await backfill_script._backfill_collection(
        db_name="UserData",
        collection_name="annotations",
        query={},
        limit=None,
        write=True,
        subentry_index_base="one",
    )

    assert stats.updated == 1
    assert collection.updates == [
        (
            {"_id": "doc-1"},
            {
                "$set": {
                    "header_entities": [
                        {
                            "type": "Person",
                            "value": "Abardus",
                            "start": 0,
                            "end": 7,
                        }
                    ],
                    "subentry_entities": [
                        {
                            "type": "Bischof",
                            "value": "presb.",
                            "subentry_index": 0,
                            "start": 0,
                            "end": 6,
                        }
                    ],
                }
            },
        )
    ]
