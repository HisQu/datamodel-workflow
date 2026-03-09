import pytest

from src.datamodel_workflow import progress_sessions


class _FakeUpdateResult:
    def __init__(self, matched_count: int):
        self.matched_count = matched_count


class _RecordingCollection:
    def __init__(self, results):
        self._results = list(results)
        self.calls = []

    async def update_one(self, filter_doc, update_doc):
        self.calls.append((filter_doc, update_doc))
        if not self._results:
            return _FakeUpdateResult(0)
        return self._results.pop(0)


@pytest.mark.asyncio
async def test_finalize_progress_writes_terminal_payload(monkeypatch):
    coll = _RecordingCollection([_FakeUpdateResult(1)])

    async def _fake_get_collection(_db, _collection):
        return coll

    monkeypatch.setattr(progress_sessions, "get_collection", _fake_get_collection)

    expected_payload = {"success": True, "message": "done", "data": {"x": 1}}
    await progress_sessions.finalize_progress(
        session_id="s1",
        owner_user_id="u1",
        step="Complete",
        percent=1.0,
        result=expected_payload,
    )

    assert len(coll.calls) == 1
    _, update_doc = coll.calls[0]
    assert update_doc["$set"]["result"] == expected_payload
    assert update_doc["$set"]["percent"] == 1.0


@pytest.mark.asyncio
async def test_finalize_progress_recovers_when_owner_filtered_update_does_not_match(
    monkeypatch,
):
    coll = _RecordingCollection([_FakeUpdateResult(0), _FakeUpdateResult(1)])

    async def _fake_get_collection(_db, _collection):
        return coll

    monkeypatch.setattr(progress_sessions, "get_collection", _fake_get_collection)

    expected_payload = {"success": False, "message": "error"}
    await progress_sessions.finalize_progress(
        session_id="s2",
        owner_user_id="u2",
        step="Error",
        percent=1.0,
        result=expected_payload,
    )

    assert len(coll.calls) == 2
    first_filter, first_update = coll.calls[0]
    second_filter, second_update = coll.calls[1]

    assert first_filter == {"_id": "s2", "owner_user_id": "u2"}
    assert second_filter == {"_id": "s2"}
    assert first_update["$set"]["result"] == expected_payload
    assert second_update["$set"]["result"] == expected_payload
