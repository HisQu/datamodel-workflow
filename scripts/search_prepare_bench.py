"""Time how long MongoDB Search takes to make RG's corpus searchable, and mongot's peak memory
(the search guide, `docs/components/content-search.md`, "Measure").

It writes RG's documents as the search projection holds them (`mongo_corpus_search.py`: one
record per document, its segments' own texts and the same texts by segment type), into a
disposable MongoDB with MongoDB Search, and times four things, each until mongot says the
index serves (or, for a version, until it counts every document of it):

1. the previous index definition (one analyzer, no word starts: `f58d9ba89`), fresh;
2. the upgrade from it to today's definition, over the same records: the server's first start
   after the 15 Nov deploy;
3. today's definition, fresh;
4. one more corpus version over the prepared index: every record marked with a new version;
5. then, in `search_prepare_bench_git.py`, the engine's own `prepare` on RG imported into a
   corpus repository: the first time, a new version, and a second corpus of RG's size.

mongot's memory is sampled throughout: its own (the JVM) apart from the page cache.

RG's records come from RG_data through the RG tool's own reading and composition
(`tools/rg/dmw_rg`), not through a DMW import: the texts are the same, the segment types
`head` and `subentry` as RG's segmentation gives them. Run it inside a disposable stack sized
like production's mongot (`scripts/mongo_search.py run --profile production ...`), from
`server/` with the RG tool on the path:

    PYTHONPATH=.:../tools/rg uv run python ../scripts/search_prepare_bench.py \
        --rg-data <RG_data> --mongot-container <stack>-mongot --output <file.json>

It reads DMW_TEST_MONGO_URL and prints and writes one JSON report.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Final

from dmw.content.search.mongo_query import SEARCH_INDEX_DEFINITION, SEARCH_INDEX_NAME
from dmw.kernel.json_forms.readable import readable_json_text
from dmw_rg.documents import compose_document
from dmw_rg.source import VolumeReader, find_volumes
from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.operations import SearchIndexModel
from search_prepare_bench_git import measure_from_git

type Records = Collection[dict[str, object]]
_FOLDED: Final = "dmw_folded"
PREVIOUS_DEFINITION: Final[dict[str, object]] = {
    "analyzer": _FOLDED,
    "searchAnalyzer": _FOLDED,
    "analyzers": [
        {
            "name": _FOLDED,
            "charFilters": [],
            "tokenizer": {"type": "standard"},
            "tokenFilters": [{"type": "lowercase"}, {"type": "asciiFolding"}],
        }
    ],
    "mappings": {
        "dynamic": False,
        "fields": {
            "segments": {"type": "string", "analyzer": _FOLDED},
            "segments_by_type": {"type": "document", "dynamic": True},
            "version_keys": {"type": "token"},
            "item_id": {"type": "token"},
        },
    },
}
"""The definition the server ran before the 15 Nov deploy (`f58d9ba89`)."""
_COLLECTION: Final = "content_search_documents"
_BATCH: Final = 500
_POLL_SECONDS: Final = 0.5
_SAMPLE_SECONDS: Final = 1.0
_DEADLINE_SECONDS: Final = 1800
_FIRST_VERSION: Final = "rg-corpus@first"
_NEXT_VERSION: Final = "rg-corpus@next"
_MEMORY_STAT: Final = "/sys/fs/cgroup/memory.stat"
_UNITS: Final = {
    "b": 1,
    "kib": 2**10,
    "mib": 2**20,
    "gib": 2**30,
    "kb": 10**3,
    "mb": 10**6,
    "gb": 10**9,
}


def rg_records(rg_data: Path) -> list[dict[str, object]]:
    """Each RG entry as the projection holds it, marked with the first version."""
    records: list[dict[str, object]] = []
    for volume in find_volumes(rg_data):
        for read in VolumeReader(volume).entries():
            if (
                read.entry is None
                or (document := compose_document(read.entry, volume).document) is None
            ):
                continue
            texts = [document.text[segment.start : segment.end] for segment in document.segments]
            by_type: dict[str, list[str]] = {}
            for segment, text in zip(document.segments, texts, strict=True):
                by_type.setdefault(segment.segment_type, []).append(text)
            records.append(
                {
                    "_id": f"rg/{document.key}",
                    "collection_id": "rg",
                    "blob": document.key,
                    "item_id": document.key,
                    "document_key": document.key,
                    "segments": texts,
                    "segments_by_type": by_type,
                    "version_keys": [_FIRST_VERSION],
                }
            )
    return records


class MemorySampler:
    """mongot's memory each second, per phase at its peak: what Docker reports (`usage`, page
    cache included) and, from its cgroup's memory.stat, its own memory (`anon`: the JVM's heap
    and native memory) apart from the page cache (`file`), which the kernel reclaims."""

    def __init__(self, container: str) -> None:
        self._container = container
        self._stop = threading.Event()
        self.peaks: dict[str, dict[str, int]] = {}
        self.phase = "start"
        self.failures = 0
        self._thread = threading.Thread(target=self._run, daemon=True)

    def __enter__(self) -> MemorySampler:
        self._thread.start()
        return self

    def __exit__(self, *_: object) -> None:
        self._stop.set()
        self._thread.join()

    def report(self) -> dict[str, dict[str, int]]:
        """Each phase's peaks in MiB, and `all` across the phases."""
        overall: dict[str, int] = {}
        for peaks in self.peaks.values():
            for name, value in peaks.items():
                overall[name] = max(overall.get(name, 0), value)
        by_phase = {"all": overall, **self.peaks}
        return {
            phase: {name: round(value / 2**20) for name, value in peaks.items()}
            for phase, peaks in by_phase.items()
        }

    def _run(self) -> None:
        while not self._stop.wait(_SAMPLE_SECONDS):
            sample = self._sample()
            if not sample:
                self.failures += 1
                continue
            peaks = self.peaks.setdefault(self.phase, {})
            for name, value in sample.items():
                peaks[name] = max(peaks.get(name, 0), value)

    def _sample(self) -> dict[str, int]:
        sample: dict[str, int] = {}
        stats = _docker("stats", "--no-stream", "--format", "{{.MemUsage}}", self._container)
        if match := re.match(r"\s*([\d.]+)\s*([A-Za-z]+)", stats):
            sample["usage"] = int(float(match[1]) * _UNITS.get(match[2].lower(), 1))
        # cgroup v2 names them anon and file; v1 rss and cache.
        for line in _docker("exec", self._container, "cat", _MEMORY_STAT).splitlines():
            name, _, value = line.partition(" ")
            if name in {"anon", "rss"}:
                sample["anon"] = int(value)
            elif name in {"file", "cache"}:
                sample["file"] = int(value)
        return sample


def _docker(*arguments: str, both_streams: bool = False) -> str:
    """A Docker command's output (with `both_streams`, its errors too); empty if it failed."""
    answer = subprocess.run(  # noqa: S603 - Docker with fixed arguments
        ["docker", *arguments],  # noqa: S607
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if answer.returncode:
        return ""
    return answer.stdout + answer.stderr if both_streams else answer.stdout


def mongot_facts(container: str) -> dict[str, object]:
    """The JVM's heap limit as mongot's command line sets it, its data folder's size and
    whether its log names an OutOfMemoryError."""
    command_lines = _docker(
        "exec", container, "sh", "-c", r"cat /proc/[0-9]*/cmdline | tr '\0' ' '"
    )
    logged = _docker("logs", container, both_streams=True)
    return {
        "jvm_heap_flags": sorted(
            set(re.findall(r"-X(?:mx|ms)\S+|MaxRAMPercentage=\S+", command_lines))
        ),
        "data_size": _docker("exec", container, "du", "-sh", "/data/mongot").strip(),
        "out_of_memory_logged": "OutOfMemoryError" in logged,
    }


def wait_serving(
    collection: Records, definition: dict[str, object]
) -> tuple[float, list[dict[str, object]]]:
    """Seconds until mongot serves `definition`, and each state it reported on the way."""
    started = time.monotonic()
    states: list[dict[str, object]] = []
    while time.monotonic() - started < _DEADLINE_SECONDS:
        found = list(collection.list_search_indexes(SEARCH_INDEX_NAME))
        state = (
            {
                "status": found[0].get("status"),
                "queryable": found[0].get("queryable"),
                "latest_is_target": found[0].get("latestDefinition") == definition,
            }
            if found
            else {"status": None}
        )
        if not states or {k: v for k, v in states[-1].items() if k != "at"} != state:
            states.append({**state, "at": round(time.monotonic() - started, 1)})
        if (
            state.get("status") == "READY"
            and state.get("queryable")
            and state.get("latest_is_target")
        ):
            return time.monotonic() - started, states
        time.sleep(_POLL_SECONDS)
    message = f"mongot did not serve the index within {_DEADLINE_SECONDS} s: {states}"
    raise TimeoutError(message)


def counted(collection: Records, operator: dict[str, object]) -> int:
    found = list(
        collection.aggregate(
            [{"$searchMeta": {"index": SEARCH_INDEX_NAME, **operator, "count": {"type": "total"}}}]
        )
    )
    return int(found[0]["count"]["total"]) if found else 0


def version_visible(collection: Records, key: str, expected: int) -> float:
    started = time.monotonic()
    while counted(collection, {"in": {"path": "version_keys", "value": [key]}}) < expected:
        if time.monotonic() - started > _DEADLINE_SECONDS:
            message = f"mongot did not count version {key} within {_DEADLINE_SECONDS} s"
            raise TimeoutError(message)
        time.sleep(_POLL_SECONDS)
    return time.monotonic() - started


def probes(collection: Records) -> dict[str, int]:
    """What a few queries count, so the report shows the index answers as the server asks."""
    return {
        "word 'episcopus'": counted(
            collection, {"text": {"query": "episcopus", "path": "segments"}}
        ),
        "word start 'episc'": counted(collection, {"text": {"query": "episc", "path": "segments"}}),
        "phrase 'de nob. gen.' (exact)": counted(
            collection,
            {"phrase": {"query": "de nob gen", "path": {"value": "segments", "multi": "exact"}}},
        ),
    }


def measure(rg_data: Path, container: str) -> dict[str, object]:
    report: dict[str, object] = {"mongot_container": container}
    started = time.monotonic()
    records = rg_records(rg_data)
    report["records"] = len(records)
    report["segment_texts"] = sum(len(record["segments"]) for record in records)  # type: ignore[arg-type]
    report["text_characters"] = sum(
        len(text)
        for record in records
        for text in record["segments"]  # type: ignore[attr-defined]
    )
    report["seconds_reading_rg"] = round(time.monotonic() - started, 1)
    url = os.environ["DMW_TEST_MONGO_URL"]
    client: MongoClient[dict[str, object]] = MongoClient(url)
    database = client["search_prepare_bench"]
    database.drop_collection(_COLLECTION)
    collection = database[_COLLECTION]
    with MemorySampler(container) as memory:
        memory.phase = "insert"
        started = time.monotonic()
        for start in range(0, len(records), _BATCH):
            collection.insert_many(records[start : start + _BATCH])
        report["seconds_inserting"] = round(time.monotonic() - started, 1)

        memory.phase = "previous definition, fresh"
        collection.create_search_index(
            SearchIndexModel(definition=PREVIOUS_DEFINITION, name=SEARCH_INDEX_NAME)
        )
        seconds, states = wait_serving(collection, PREVIOUS_DEFINITION)
        report["previous_fresh"] = {"seconds": round(seconds, 1), "states": states}

        memory.phase = "upgrade to today's definition"
        collection.update_search_index(SEARCH_INDEX_NAME, SEARCH_INDEX_DEFINITION)
        seconds, states = wait_serving(collection, SEARCH_INDEX_DEFINITION)
        report["upgrade"] = {
            "seconds": round(seconds, 1),
            "states": states,
            "probes": probes(collection),
        }

        memory.phase = "today's definition, fresh"
        collection.drop_search_index(SEARCH_INDEX_NAME)
        while list(collection.list_search_indexes(SEARCH_INDEX_NAME)):
            time.sleep(_POLL_SECONDS)
        collection.create_search_index(
            SearchIndexModel(definition=SEARCH_INDEX_DEFINITION, name=SEARCH_INDEX_NAME)
        )
        seconds, states = wait_serving(collection, SEARCH_INDEX_DEFINITION)
        report["today_fresh"] = {
            "seconds": round(seconds, 1),
            "states": states,
            "probes": probes(collection),
        }

        memory.phase = "one more version"
        started = time.monotonic()
        ids = [record["_id"] for record in records]
        for start in range(0, len(ids), _BATCH):
            collection.update_many(
                {"_id": {"$in": ids[start : start + _BATCH]}},
                {"$addToSet": {"version_keys": _NEXT_VERSION}},
            )
        marked = time.monotonic() - started
        visible = version_visible(collection, _NEXT_VERSION, len(records))
        report["next_version"] = {
            "seconds_marking": round(marked, 1),
            "seconds_until_counted": round(visible, 1),
        }
        database.drop_collection(_COLLECTION)
        report["from_git"] = asyncio.run(
            measure_from_git(rg_data, url, lambda phase: setattr(memory, "phase", phase))
        )
    report["mongot_memory_mib"] = memory.report()
    report["memory_samples_failed"] = memory.failures
    report["mongot"] = mongot_facts(container)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("--rg-data", type=Path, required=True)
    parser.add_argument("--mongot-container", required=True)
    parser.add_argument("--output", type=Path)
    options = parser.parse_args()
    report = measure(options.rg_data, options.mongot_container)
    text = readable_json_text(report)
    sys.stdout.write(text + "\n")
    if options.output is not None:
        options.output.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
