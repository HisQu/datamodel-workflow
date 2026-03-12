from bson import ObjectId
import pytest

from src.datamodel_workflow import workflow_events
from src.datamodel_workflow.workflow_events import AckResult


class _FakeInsertResult:
    def __init__(self, inserted_id):
        self.inserted_id = inserted_id


class _FakeUpdateResult:
    def __init__(self, matched_count: int):
        self.matched_count = matched_count


class _FakeCursor:
    def __init__(self, docs):
        self._docs = list(docs)
        self._limit = None

    def sort(self, key, direction):
        reverse = direction < 0
        self._docs.sort(key=lambda doc: doc.get(key), reverse=reverse)
        return self

    def limit(self, n: int):
        self._limit = n
        return self

    async def to_list(self, length: int):
        if self._limit is None:
            return self._docs[:length]
        return self._docs[: min(length, self._limit)]


class _RecordingCollection:
    def __init__(self):
        self.docs = []

    async def insert_one(self, document):
        doc = dict(document)
        doc["_id"] = ObjectId()
        self.docs.append(doc)
        return _FakeInsertResult(doc["_id"])

    def find(self, query):
        def _matches(doc):
            if doc.get("owner_user_id") != query.get("owner_user_id"):
                return False
            if "session_id" in query and doc.get("session_id") != query.get("session_id"):
                return False
            if "kind" in query and doc.get("kind") != query.get("kind"):
                return False
            if "_id" in query and "$gt" in query["_id"]:
                if not (doc["_id"] > query["_id"]["$gt"]):
                    return False
            return True

        matched = [doc for doc in self.docs if _matches(doc)]
        return _FakeCursor(matched)

    async def update_one(self, filter_doc, update_doc):
        for doc in self.docs:
            if doc["_id"] == filter_doc.get("_id") and doc.get("owner_user_id") == filter_doc.get("owner_user_id"):
                for key, value in update_doc.get("$set", {}).items():
                    doc[key] = value
                return _FakeUpdateResult(1)
        return _FakeUpdateResult(0)


@pytest.mark.asyncio
async def test_append_workflow_event_persists_payload_and_returns_event_id(monkeypatch):
    coll = _RecordingCollection()

    async def _fake_get_collection(_db_name, _collection_name):
        return coll

    monkeypatch.setattr(workflow_events, "get_collection", _fake_get_collection)

    event_id = await workflow_events.append_workflow_event(
        session_id="session-1",
        owner_user_id="user-1",
        kind="ner",
        status="complete",
        payload={"success": True, "message": "done"},
    )

    assert isinstance(event_id, str)
    assert len(coll.docs) == 1
    assert coll.docs[0]["session_id"] == "session-1"
    assert coll.docs[0]["owner_user_id"] == "user-1"
    assert coll.docs[0]["kind"] == "ner"
    assert coll.docs[0]["status"] == "complete"
    assert coll.docs[0]["payload"]["success"] is True


@pytest.mark.asyncio
async def test_list_workflow_events_replays_only_events_after_last_event_id(monkeypatch):
    coll = _RecordingCollection()

    async def _fake_get_collection(_db_name, _collection_name):
        return coll

    monkeypatch.setattr(workflow_events, "get_collection", _fake_get_collection)

    first_id = await workflow_events.append_workflow_event(
        session_id="session-2",
        owner_user_id="user-2",
        kind="ontology",
        status="started",
        payload={"success": True},
    )
    await workflow_events.append_workflow_event(
        session_id="session-2",
        owner_user_id="user-2",
        kind="ontology",
        status="complete",
        payload={"success": True},
    )

    replay = await workflow_events.list_workflow_events(
        owner_user_id="user-2",
        session_id="session-2",
        kind="ontology",
        after_event_id=first_id,
    )

    assert len(replay) == 1
    assert replay[0]["status"] == "complete"
    assert replay[0]["session_id"] == "session-2"
    assert replay[0]["kind"] == "ontology"


@pytest.mark.asyncio
async def test_acknowledge_workflow_event_marks_event_as_acked(monkeypatch):
    coll = _RecordingCollection()

    async def _fake_get_collection(_db_name, _collection_name):
        return coll

    monkeypatch.setattr(workflow_events, "get_collection", _fake_get_collection)

    event_id = await workflow_events.append_workflow_event(
        session_id="session-3",
        owner_user_id="user-3",
        kind="ner",
        status="error",
        payload={"success": False},
    )

    acked = await workflow_events.acknowledge_workflow_event(
        owner_user_id="user-3",
        event_id=event_id,
    )

    assert acked == AckResult.SUCCESS
    assert coll.docs[0]["acked_at"] is not None


@pytest.mark.asyncio
async def test_acknowledge_workflow_event_returns_invalid_id_for_malformed_id(monkeypatch):
    coll = _RecordingCollection()

    async def _fake_get_collection(_db_name, _collection_name):
        return coll

    monkeypatch.setattr(workflow_events, "get_collection", _fake_get_collection)

    acked = await workflow_events.acknowledge_workflow_event(
        owner_user_id="user-4",
        event_id="not-an-object-id",
    )

    assert acked == AckResult.INVALID_ID


@pytest.mark.asyncio
async def test_acknowledge_workflow_event_returns_not_found_for_missing_event(monkeypatch):
    coll = _RecordingCollection()

    async def _fake_get_collection(_db_name, _collection_name):
        return coll

    monkeypatch.setattr(workflow_events, "get_collection", _fake_get_collection)

    # Use a valid ObjectId format that doesn't exist in the collection
    valid_but_absent_id = str(ObjectId())
    result = await workflow_events.acknowledge_workflow_event(
        owner_user_id="user-5",
        event_id=valid_but_absent_id,
    )

    assert result == AckResult.NOT_FOUND
