"""The browser socket's schema (threads.md T-17): committed files equal a fresh export, and
the models read and write their own messages."""

from __future__ import annotations

from pathlib import Path
from typing import Final

from pydantic import TypeAdapter

from dmw.threads import (
    BrowserToServerMessage,
    ServerToBrowserMessage,
    Subscribe,
    write_thread_live_schemas,
)

SCHEMA_ROOT: Final = Path(__file__).resolve().parents[4] / "schema"


def test_committed_thread_live_schemas_equal_a_fresh_export(tmp_path: Path) -> None:
    for path in write_thread_live_schemas(tmp_path):
        committed = SCHEMA_ROOT / "thread-live" / path.name
        assert committed.read_bytes() == path.read_bytes(), (
            f"{committed.name} is out of date: run `uv run dmw-export-schemas ../schema`"
        )


def test_browser_messages_parse_by_their_type() -> None:
    parsed = TypeAdapter[BrowserToServerMessage](BrowserToServerMessage).validate_json(
        '{"type": "subscribe", "thread_id": "01a152ca-c391-7296-9821-9f03d519951a", '
        '"after_entry": 4}'
    )

    assert isinstance(parsed, Subscribe)
    assert parsed.after_entry == 4


def test_server_messages_round_trip() -> None:
    adapter = TypeAdapter[ServerToBrowserMessage](ServerToBrowserMessage)
    text = (
        '{"type":"resync_required","thread_id":"01a152ca-c391-7296-9821-9f03d519951a",'
        '"last_entry_number":1200}'
    )

    assert adapter.dump_json(adapter.validate_json(text)).decode() == text
