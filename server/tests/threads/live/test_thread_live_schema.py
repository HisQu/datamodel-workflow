"""The browser socket's schema (threads.md T-17): committed files equal a fresh export, and
the models read and write their own messages."""

from __future__ import annotations

from pathlib import Path
from typing import Final

from dmw.threads import (
    write_thread_live_schemas,
)

SCHEMA_ROOT: Final = Path(__file__).resolve().parents[4] / "schema"


def test_committed_thread_live_schemas_equal_a_fresh_export(tmp_path: Path) -> None:
    for path in write_thread_live_schemas(tmp_path):
        committed = SCHEMA_ROOT / "thread-live" / path.name
        assert committed.read_bytes() == path.read_bytes(), (
            f"{committed.name} is out of date: run `uv run dmw-export-schemas ../schema`"
        )
