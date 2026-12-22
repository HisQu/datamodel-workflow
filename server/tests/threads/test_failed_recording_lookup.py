"""The failed recordings of a Run are found by their problem entries' own key, not by reading the
Run's log (knowledge-data.md K-2, PRV-181): in a Run of a thousand entries the lookup examines
only the entries it returns, as MongoDB's profiler counts the query itself, and another Run's
failure is never among them. A fleet job writes the reading into `$FLEET_OUT`."""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

import pytest
from pymongo import MongoClient

from dmw.kernel.ids import ProjectId
from dmw.kernel.json_forms import readable_json_bytes
from dmw.threads.knowledge_recording.service import PROBLEM_KEY_PREFIX
from dmw.threads.persistence.entries import (
    ENTRIES_COLLECTION_NAME,
    EntryRepository,
    stored_entry,
)
from tests.content.mongo_support import mongo_test_connection, mongo_test_settings
from tests.mongo_databases import disposable_mongo_url
from tests.threads.log_builder import LogBuilder
from tests.threads.test_agent_words import SCREENING

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.threads.domain.entries import ThreadEntry

ENTRIES: Final = 1000


@pytest.mark.asyncio
@pytest.mark.mongo_integration
async def test_a_runs_failed_recordings_are_found_without_reading_its_log(tmp_path: Path) -> None:
    project = ProjectId.generate()
    log, other = LogBuilder().started(workflow=False), LogBuilder().started(workflow=False)
    keyed: dict[int, str] = {}
    for count in range(ENTRIES):
        log.message(f"Fictional note {count} on the abbey's granges.")
        if count in {200, 700}:
            keyed[log.problem(f"knowledge_data:{count}")] = (
                f"{PROBLEM_KEY_PREFIX}{log.thread_id}#{count}"
            )
    log.problem("step:annotate")  # The runner's own problem, with no key of a recording.
    elsewhere = other.problem("knowledge_data:1")
    settings = mongo_test_settings(tmp_path)
    async with mongo_test_connection(settings) as connection:
        entries = EntryRepository(connection, SCREENING)
        await entries.ensure_indexes()
        stored: list[tuple[ThreadEntry, str | None]] = [
            (entry, keyed.get(entry.number)) for entry in log.entries
        ]
        stored.append((other.entries[elsewhere - 1], f"{PROBLEM_KEY_PREFIX}{other.thread_id}#1"))
        for entry, key in stored:
            await entries.insert(
                stored_entry(
                    entry, project_id=project, idempotency_key=key, search_text=None, turn_id=None
                )
            )
        with MongoClient[dict[str, Any]](disposable_mongo_url()) as client:
            database = client[settings.mongo.database_name]
            database.command({"profile": 2})
            started = time.perf_counter()
            found = await entries.with_key_prefix(
                log.thread_id, f"{PROBLEM_KEY_PREFIX}{log.thread_id}#"
            )
            seconds = time.perf_counter() - started
            database.command({"profile": 0})
            namespace = f"{settings.mongo.database_name}.{ENTRIES_COLLECTION_NAME}"
            (read,) = list(database["system.profile"].find({"ns": namespace, "op": "query"}))

    assert [entry.number for entry in found] == sorted(keyed), "only this Run's failed recordings"
    examined = {"documents": read["docsExamined"], "keys": read["keysExamined"]}
    if fleet_out := os.environ.get("FLEET_OUT"):
        reading: dict[str, JsonValue] = {
            "entries": len(log.entries),
            **examined,
            "seconds": seconds,
        }
        (Path(fleet_out) / "failed-recording-lookup.json").write_bytes(readable_json_bytes(reading))
    # Reading the log would examine its thousand entries; the index gives the two it returns.
    assert examined["documents"] <= len(keyed), examined
    assert examined["keys"] <= len(keyed) + 1, examined
