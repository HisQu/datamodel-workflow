"""Read-only Mongo page contract with fake async cursor boundaries."""

import pytest
from pydantic import ValidationError

from src.datamodel_workflow.corpus.imports.config import MongoSourceConfig
from src.datamodel_workflow.corpus.imports.inputs import ImportLimits, ImportRecipe
from src.datamodel_workflow.corpus.imports.mongo_source import (
    MongoReadError,
    read_mongo_page,
)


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
    values = {"source_id": "original_rg", "database": "UserData",
              "collection": "RG_raw71503",
              "recipe": ImportRecipe(version=1, format="json", id_field="id",
                                     text_fields=("header", "subentries"),
                                     metadata_fields=("date",)),
              "limits": ImportLimits(max_records=2), "max_time_ms": 500}
    values.update(changes)
    return MongoSourceConfig(**values)


@pytest.mark.asyncio
async def test_fixed_read_projection_order_cursor_and_exact_sections():
    source = Collection([
        {"id": "c", "header": "C", "subentries": [], "date": 3, "secret": "no"},
        {"id": "a", "header": "Ä\r\n", "subentries": ["one", "two"], "date": 1,
         "secret": "no"},
        {"id": "b", "header": "B", "subentries": ["three"], "date": 2,
         "secret": "no"},
    ])
    client = Client(source)
    result = await read_mongo_page(client, config())
    assert client.accessed == ["UserData", "RG_raw71503"]
    assert source.find_calls == [({}, {"id": 1, "header": 1, "subentries": 1,
                                      "date": 1, "_id": 0})]
    assert source.cursor.calls == [("collation", "simple"), ("sort", "id", 1),
                                   ("limit", 3), ("time", 500), ("iterate",),
                                   ("close",)]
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
    rows = [{"id": "a", "header": "A", "subentries": [], "date": 1},
            {"id": "a", "header": "A", "subentries": [], "date": 1},
            {"id": "b", "header": "B", "subentries": [], "date": 2}]
    with pytest.raises(MongoReadError, match="duplicate ID"):
        await read_mongo_page(Client(Collection(rows)), config(limits=ImportLimits(max_records=1)))
    with pytest.raises(MongoReadError, match="exceeds byte limit"):
        await read_mongo_page(Client(Collection(rows[:1])),
                              config(limits=ImportLimits(max_bytes=10)))
    with pytest.raises(MongoReadError, match="list of strings"):
        await read_mongo_page(Client(Collection([{"id": "a", "header": "A",
                                                "subentries": [3], "date": 1}])), config())


def test_config_cannot_carry_secret_or_query_and_rejects_field_paths():
    with pytest.raises(ValidationError, match="Extra inputs"):
        config(uri="mongodb://secret", query={"$where": "..."})
    with pytest.raises(ValidationError, match="literal top-level"):
        config(recipe=ImportRecipe(version=1, format="json", id_field="nested.id",
                                   text_fields=("header",)))
    with pytest.raises(ValidationError, match="unsupported character"):
        config(collection="system.users")
