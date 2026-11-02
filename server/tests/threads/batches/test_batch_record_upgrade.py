"""Spec (E4, stored data): batches stored before E4 have no `parent` or `pilot`, and their
assembly manifests no `stale_units`. They read as before: no step waits for them, no pilot,
nothing stale; a manifest with nothing stale keeps its bytes. No migration is needed."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Final

from dmw.content.public.process import AboxBatchContent
from dmw.threads.batches.persistence.batches import StoredBatch

_AT: Final = datetime(2026, 11, 1, tzinfo=UTC)
_DIGEST: Final = "sha256-jcs:" + "0" * 64
_VITA: Final = "0192f0c1-0000-7000-8000-000000000001@" + "a" * 40
_PART: Final = "0192f0c1-0000-7000-8000-00000000000a#7"
_PRE_E4_MANIFEST: Final = {
    "format": "dmw-abox-batch/1",
    "vita": _VITA,
    "plan_digest": _DIGEST,
    "required_units": ["u1", "u2"],
    "part_outputs": [_PART],
    "complete": False,
    "missing_units": ["u2"],
    "membership": [[_PART]],
    "digest": _DIGEST,
    "assembly_tool": "assemble_vita_abox@1",
}


def _pre_e4_batch() -> dict[str, object]:
    """A batch document as the code before E4 wrote it: no parent, no pilot."""
    return {
        "_id": uuid.UUID("0192f0c1-0000-7000-8000-0000000000b1"),
        "project_id": uuid.UUID("0192f0c1-0000-7000-8000-0000000000c1"),
        "title": "Fictional batch",
        "created_by": uuid.UUID("0192f0c1-0000-7000-8000-0000000000d1"),
        "creation_key": None,
        "created_at": _AT,
        "connector_id": uuid.UUID("0192f0c1-0000-7000-8000-0000000000e1"),
        "workflow": "0192f0c1-0000-7000-8000-0000000000f1@" + "b" * 40,
        "content_version": "0192f0c1-0000-7000-8000-0000000000f2@" + "c" * 40,
        "corpus_version": "0192f0c1-0000-7000-8000-0000000000f3@" + "d" * 40,
        "scope": None,
        "assemblies": [_PRE_E4_MANIFEST],
        "scope_digest": "",
        "unit_count": 2,
        "settings": {
            "concurrency": None,
            "human_steps": "queue",
            "change_sets": {"mode": "per_item"},
        },
        "thread_settings": {},
        "state": "running",
        "pause_reason": None,
        "held_until": None,
        "revision": 3,
        "started_at": _AT,
        "finished_at": None,
        "updated_at": _AT,
    }


def test_a_batch_stored_before_e4_reads_without_parent_pilot_or_stale_parts() -> None:
    batch = StoredBatch.from_document(_pre_e4_batch())

    assert batch.parent is None, "no step waits for it"
    assert batch.pilot is None
    assert batch.assemblies[0].stale_units == ()
    assert not batch.assemblies[0].complete


def test_a_manifest_with_nothing_stale_keeps_its_stored_bytes() -> None:
    manifest = AboxBatchContent.model_validate(_PRE_E4_MANIFEST)

    assert manifest.model_dump(mode="json") == _PRE_E4_MANIFEST
