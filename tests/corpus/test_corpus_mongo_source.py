"""Read-only Mongo page contract with fake async cursor boundaries."""

import pytest
from pydantic import ValidationError

from datamodel_workflow.corpus.imports.config import MongoSourceConfig
from datamodel_workflow.corpus.imports.inputs import ImportLimits, ImportRecipe
from datamodel_workflow.corpus.imports.readers import MongoReadError
from datamodel_workflow.runtime.corpus.mongo_source import read_mongo_page


class Cursor:
    def __init__(self, rows):
        self.rows = rows
        self.calls = []

    def sort(self, field, direction):
        self.calls.append(("sort", field, direction))
        self.rows.sort(key=lambda row: row[field])
        return self

    def collation(self, value):
        self.calls.append(("collation", value.document["locale"]))
        return self

    def limit(self, amount):
        self.calls.append(("limit", amount))
        self.rows = self.rows[:amount]
        return self

    def max_time_ms(self, amount):
        self.calls.append(("time", amount))
        return self

    def __aiter__(self):
        self.calls.append(("iterate",))
        self._iterator = iter(self.rows)
        return self

    async def __anext__(self):
        try:
            return next(self._iterator)
        except StopIteration as error:
            raise StopAsyncIteration from error

    async def close(self):
        self.calls.append(("close",))


class Collection:
    def __init__(self, rows):
        self.rows = rows
        self.find_calls = []
        self.cursor = None

    def find(self, query, projection):
        self.find_calls.append((query, projection))
        field = next(iter(query)) if query else "id"
        after = query.get(field, {}).get("$gt") if query else None
        rows = [dict(row) for row in self.rows if after is None or row[field] > after]
        self.cursor = Cursor(rows)
        return self.cursor


class Client:
    def __init__(self, collection):
        self.collection = collection
        self.accessed = []

    def __getitem__(self, name):
        self.accessed.append(name)
        return self if len(self.accessed) % 2 else self.collection


def config(**changes):
    values = {
        "source_id": "original_rg",
        "database": "UserData",
        "collection": "RG_raw71503",
        "recipe": ImportRecipe(
            version=1,
            format="json",
            id_field="id",
            text_fields=("header", "subentries"),
            metadata_fields=("date",),
        ),
        "limits": ImportLimits(max_records=2),
        "max_time_ms": 500,
    }
    values.update(changes)
    return MongoSourceConfig(**values)


@pytest.mark.asyncio
async def test_fixed_read_projection_order_cursor_and_exact_sections():
    source = Collection(
        [
            {"id": "c", "header": "C", "subentries": [], "date": 3, "secret": "no"},
            {
                "id": "a",
                "header": "Ä\r\n",
                "subentries": ["one", "two"],
                "date": 1,
                "secret": "no",
            },
            {
                "id": "b",
                "header": "B",
                "subentries": ["three"],
                "date": 2,
                "secret": "no",
            },
        ]
    )
    client = Client(source)
    result = await read_mongo_page(client, config())
    assert client.accessed == ["UserData", "RG_raw71503"]
    assert source.find_calls == [
        ({}, {"id": 1, "header": 1, "subentries": 1, "date": 1, "_id": 0})
    ]
    assert source.cursor.calls == [
        ("collation", "simple"),
        ("sort", "id", 1),
        ("limit", 3),
        ("time", 500),
        ("iterate",),
        ("close",),
    ]
    assert [record.document_id for record in result.parsed] == ["a", "b"]
    assert result.parsed[0].sections == ("Ä\r\n", "one", "two")
    assert result.next_after == "b"
    assert result.source.database == "UserData"
    assert b'"$numberInt"' in result.raw
    assert b'"secret"' not in result.raw
    second = await read_mongo_page(client, config(), after_id=result.next_after)
    assert [record.document_id for record in second.parsed] == ["c"]
    assert second.next_after is None
    assert source.find_calls[-1][0] == {"id": {"$gt": "b"}}


@pytest.mark.asyncio
async def test_limits_duplicates_and_malformed_source_fail_closed():
    rows = [
        {"id": "a", "header": "A", "subentries": [], "date": 1},
        {"id": "a", "header": "A", "subentries": [], "date": 1},
        {"id": "b", "header": "B", "subentries": [], "date": 2},
    ]
    duplicate_source = Collection(rows)
    with pytest.raises(MongoReadError) as duplicate:
        await read_mongo_page(
            Client(duplicate_source), config(limits=ImportLimits(max_records=1))
        )
    assert duplicate.value.kind == "invalid_source"
    assert duplicate_source.rows == rows and duplicate_source.cursor.calls[-1] == (
        "close",
    )
    oversized_source = Collection(rows[:1])
    with pytest.raises(MongoReadError) as oversized:
        await read_mongo_page(
            Client(oversized_source), config(limits=ImportLimits(max_bytes=10))
        )
    assert oversized.value.kind == "limit"
    assert oversized_source.rows == rows[:1] and oversized_source.cursor.calls[-1] == (
        "close",
    )
    malformed_source = Collection(
        [{"id": "a", "header": "A", "subentries": [3], "date": 1}]
    )
    with pytest.raises(MongoReadError) as malformed:
        await read_mongo_page(Client(malformed_source), config())
    assert malformed.value.kind == "invalid_source"
    assert malformed_source.rows[0]["subentries"] == [3]
    assert malformed_source.cursor.calls[-1] == ("close",)


def test_config_cannot_carry_secret_or_query_and_rejects_field_paths():
    with pytest.raises(ValidationError) as extra:
        config(uri="mongodb://secret", query={"$where": "..."})
    assert {(error["type"], error["loc"]) for error in extra.value.errors()} == {
        ("extra_forbidden", ("uri",)),
        ("extra_forbidden", ("query",)),
    }
    with pytest.raises(ValidationError) as nested:
        config(
            recipe=ImportRecipe(
                version=1, format="json", id_field="nested.id", text_fields=("header",)
            )
        )
    assert [(error["type"], error["loc"]) for error in nested.value.errors()] == [
        ("value_error", ())
    ]
    with pytest.raises(ValidationError) as collection:
        config(collection="system.users")
    assert [(error["type"], error["loc"]) for error in collection.value.errors()] == [
        ("value_error", ()),
    ]
