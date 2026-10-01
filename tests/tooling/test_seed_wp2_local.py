"""The corpus sampler reads its source and never replaces local work or accounts."""

from copy import deepcopy
from types import SimpleNamespace

from bson import ObjectId
import pytest

from scripts import seed_wp2_local as seed


def bundle(regest_id="10300001", *, related=True):
    raw = {
        "_id": ObjectId(),
        "id": regest_id,
        "header": "A historical record",
        "subentries": ["An entry"],
    }
    if not related:
        return {"raw": [raw], "annotations": [], "ontologies": []}
    annotation_id, ontology_id = ObjectId(), ObjectId()
    annotation = {
        "_id": annotation_id,
        "regest_id": regest_id,
        "version": "1.0.0",
        "header_entities": [{"type": "Person", "value": "historian"}],
        "subentry_entities": [],
        "ontology": {"ontology_collection_id": str(ontology_id)},
    }
    ontology = {
        "_id": ontology_id,
        "regest_id": regest_id,
        "version": "1.0.0",
        "ontology_name": "Example",
        "explanation": "Historical test data",
        "creator_id": str(ObjectId()),
        "tbox": "test tbox",
        "abox": "test abox",
        "annotations": [{"annotations_collection_id": str(annotation_id)}],
    }
    return {"raw": [raw], "annotations": [annotation], "ontologies": [ontology]}


def matches(document, query):
    if "$or" in query:
        return any(matches(document, part) for part in query["$or"])
    return all(
        document.get(key) not in value["$nin"]
        if isinstance(value, dict) and "$nin" in value
        else document.get(key) == value
        for key, value in query.items()
    )


class Cursor(list):
    def sort(self, key, direction):
        return Cursor(sorted(self, key=lambda doc: doc[key], reverse=direction < 0))


class ReadOnlyCollection:
    def __init__(self, documents):
        self.documents = deepcopy(documents)

    def find(self, query):
        return Cursor(deepcopy([doc for doc in self.documents if matches(doc, query)]))

    def find_one(self, query):
        return next(iter(self.find(query)), None)

    def distinct(self, key):
        return list({doc.get(key) for doc in self.documents})


class TargetCollection(ReadOnlyCollection):
    def __init__(self, documents):
        super().__init__(documents)
        self.indexes = {}
        self.created_indexes = 0

    def index_information(self):
        return self.indexes

    def create_index(self, key, **kwargs):
        self.created_indexes += 1
        self.indexes[kwargs["name"]] = {"key": [(key, 1)], "unique": kwargs["unique"]}

    def insert_many(self, documents, **_kwargs):
        self.documents.extend(deepcopy(documents))


class Database:
    def __init__(self, documents, *, writable=False, name=None, address=None):
        collection = TargetCollection if writable else ReadOnlyCollection
        self.collections = {key: collection(docs) for key, docs in documents.items()}
        self.name = name or seed.LOCAL_MONGO_DB
        self.client = SimpleNamespace(address=address or ("127.0.0.1", 27027))

    def __getitem__(self, key):
        return self.collections[key]


def source_database(bundles):
    documents = {
        name: [doc for item in bundles for doc in item[kind]]
        for kind, name in seed.TARGET_COLLECTIONS.items()
    }
    documents["ontology_branches"] = [
        {
            "branch_slug": "main",
            "status": "active",
            "annotation_collection": "annotations__main",
            "ontology_collection": "ontologies__main",
        }
    ]
    return Database(documents)


def target_database(bundles=()):
    documents = {
        name: [doc for item in bundles for doc in item[kind]]
        for kind, name in seed.TARGET_COLLECTIONS.items()
    }
    documents["users"] = [
        {"_id": ObjectId(), "username": "local-user", "password": "keep"}
    ]
    documents["ontology_branches"] = [
        {"branch_slug": "main", "latest_version": "local-version"}
    ]
    return Database(documents, writable=True)


def sample(bundles):
    return seed.Sample(
        bundles, dict(seed.TARGET_COLLECTIONS), 0, len(bundles), len(bundles)
    )


def test_source_configuration_reads_explicit_files_without_inheriting_or_mutating_env(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("MONGO_URI", "mongodb://inherited-secret@example.invalid")
    (tmp_path / "env.shared").write_text(
        'MONGO_DB="Corpus"\nMONGO_URI="mongodb://shared"\n'
    )
    (tmp_path / ".env").write_text('MONGO_URI="mongodb://user:private@source"\n')
    config = seed.source_configuration(tmp_path)
    assert config.uri == "mongodb://user:private@source"
    assert config.database == "Corpus"
    assert "private" not in repr(config)
    import os

    assert os.environ["MONGO_URI"] == "mongodb://inherited-secret@example.invalid"


@pytest.mark.parametrize(
    "uri,database",
    [
        ("mongodb://example.invalid:27027", "dmw_refactor_wp2"),
        ("mongodb://127.0.0.1:27017", "dmw_refactor_wp2"),
        ("mongodb://127.0.0.1:27027", "UserData"),
        ("mongodb://127.0.0.1:27027/?replicaSet=another", "dmw_refactor_wp2"),
    ],
)
def test_destination_rejects_any_other_server_or_database(uri, database):
    with pytest.raises(ValueError):
        seed.validate_destination(uri, database)


def test_destination_accepts_only_isolated_profile():
    seed.validate_destination(seed.LOCAL_MONGO_URI, seed.LOCAL_MONGO_DB)


def test_read_only_source_selects_coherent_related_versions_and_genuinely_raw_only_examples():
    complete = bundle()
    second_annotation = deepcopy(complete["annotations"][0])
    second_annotation.update({"_id": ObjectId(), "version": "2.0.0"})
    complete["annotations"].append(second_annotation)
    orphan = bundle("10300002")
    orphan["annotations"][0]["ontology"]["ontology_collection_id"] = str(ObjectId())
    raw = bundle("10300003", related=False)
    database = source_database([complete, orphan, raw])
    before = deepcopy(
        {key: coll.documents for key, coll in database.collections.items()}
    )
    result = seed.select_sample(
        database, seed.SourceConfiguration("unused", "Corpus"), 3, 2
    )
    assert [part["raw"][0]["id"] for part in result.bundles] == ["10300001", "10300003"]
    assert len(result.bundles[0]["annotations"]) == 2
    assert result.skipped_invalid == 1
    assert {key: coll.documents for key, coll in database.collections.items()} == before
    # ReadOnlyCollection deliberately exposes no insert/update/delete/index method.


def test_registry_cannot_redirect_source_reads_to_accounts():
    database = source_database([bundle()])
    database["ontology_branches"].documents[0]["annotation_collection"] = "users"
    before = deepcopy(
        {
            name: collection.documents
            for name, collection in database.collections.items()
        }
    )
    with pytest.raises(ValueError):
        seed.select_sample(database, seed.SourceConfiguration("unused", "Corpus"), 1, 1)
    assert {
        name: collection.documents for name, collection in database.collections.items()
    } == before


@pytest.mark.parametrize(
    "break_kind",
    [
        "annotation_link",
        "ontology_link",
        "different_regest",
        "duplicate_version",
        "placeholder",
    ],
)
def test_relationship_or_version_failures_reject_complete_bundle(break_kind):
    item = bundle()
    if break_kind == "annotation_link":
        item["annotations"][0]["ontology"]["ontology_collection_id"] = str(ObjectId())
    elif break_kind == "ontology_link":
        item["ontologies"][0]["annotations"][0]["annotations_collection_id"] = str(
            ObjectId()
        )
    elif break_kind == "different_regest":
        item["ontologies"][0]["regest_id"] = "another"
    elif break_kind == "duplicate_version":
        duplicate = deepcopy(item["annotations"][0])
        duplicate["_id"] = ObjectId()
        item["annotations"].append(duplicate)
    else:
        item["annotations"][0].update(
            {"type": "__GENERATION_PLACEHOLDER__", "value": "pending_or_stale"}
        )
    assert not seed.valid_bundle(item)


def test_insert_preserves_bson_links_accounts_registry_and_existing_edits():
    imported, edited = bundle(), bundle("10300002")
    database = target_database([edited])
    database["RG_raw"].documents[0]["header"] = "A local edit"
    accounts = deepcopy(database["users"].documents)
    registry = deepcopy(database["ontology_branches"].documents)
    result = seed.insert_sample(database, sample([imported, edited]))
    assert result["imported_regest_ids"] == ["10300001"]
    assert result["skipped_local_conflict_ids"] == ["10300002"]
    assert database["RG_raw"].documents[0]["header"] == "A local edit"
    for kind, name in seed.TARGET_COLLECTIONS.items():
        assert imported[kind][0] in database[name].documents
        assert result["collections"][kind]["inserted"] == 1
    assert database["users"].documents == accounts
    assert database["ontology_branches"].documents == registry
    repeated = seed.insert_sample(database, sample([imported, edited]))
    assert all(
        counts == {"inserted": 0, "unchanged": 1}
        for counts in repeated["collections"].values()
    )
    assert database["RG_raw"].created_indexes == 1


def test_partial_import_resumes_without_new_ids():
    item = bundle()
    partial = deepcopy(item)
    partial["annotations"] = []
    database = target_database([partial])
    result = seed.insert_sample(database, sample([item]))
    assert result["collections"]["raw"] == {"inserted": 0, "unchanged": 1}
    assert result["collections"]["annotations"] == {"inserted": 1, "unchanged": 0}
    assert database["annotations__main"].documents == item["annotations"]


def test_conflicting_natural_key_skips_entire_bundle():
    original = bundle()
    database = target_database([original])
    incoming = bundle()  # Same regest/version, different Mongo IDs.
    result = seed.insert_sample(database, sample([incoming]))
    assert result["skipped_local_conflict_ids"] == ["10300001"]
    assert all(counts["inserted"] == 0 for counts in result["collections"].values())


def test_insert_checks_database_and_live_server_before_any_write():
    database = target_database()
    before = deepcopy(
        {name: vars(collection) for name, collection in database.collections.items()}
    )
    database.client.address = ("remote.example", 27027)
    with pytest.raises(ValueError):
        seed.insert_sample(database, sample([bundle()]))
    assert {
        name: vars(collection) for name, collection in database.collections.items()
    } == before
    database.client.address = ("127.0.0.1", 27027)
    database.name = "UserData"
    with pytest.raises(ValueError):
        seed.insert_sample(database, sample([bundle()]))
    assert {
        name: vars(collection) for name, collection in database.collections.items()
    } == before


def test_cli_suppresses_credentials_in_driver_errors(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["seed_wp2_local.py"])

    def fail(*args):
        raise RuntimeError("mongodb://private:password@remote")

    monkeypatch.setattr(seed, "seed", fail)
    assert seed.main() == 1
    output = capsys.readouterr()
    assert "RuntimeError" in output.err
    assert "password" not in output.err
    assert "mongodb://" not in output.err


def test_content_hash_is_stable_for_key_order_and_sensitive_to_bson_identity():
    identity = ObjectId()
    assert seed.content_hash({"_id": identity, "id": "1"}) == seed.content_hash(
        {"id": "1", "_id": identity}
    )
    assert seed.content_hash({"_id": identity}) != seed.content_hash(
        {"_id": ObjectId()}
    )
