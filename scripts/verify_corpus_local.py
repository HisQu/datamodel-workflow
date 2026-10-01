"""Check source correction and explicit thread refresh on the isolated local app.

Uses a dedicated fictional record and reviewer; no model or publication calls.
The same operation/thread IDs make repeated verification safe after a lost response.
"""

from __future__ import annotations

import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.verify_wp2_local import request, require
from scripts.verify_wp3_local import local_database, login

DOCUMENT_ID = "99992602"
THREAD_ID = "thread_wp26_api_review"
SECTIONS = [
    "[Synthetic WP26] Petcr petitioned.\r\nAn OCR example.",
    "No historical claim.",
]


def seed() -> None:
    client, database = local_database()
    try:
        record = database["RG_raw"].find_one({"id": DOCUMENT_ID})
        require(
            record is None or record.get("wp26_synthetic") is True,
            "The dedicated source ID belongs to another record.",
        )
        if record is None:
            database["RG_raw"].insert_one(
                {
                    "id": DOCUMENT_ID,
                    "header": SECTIONS[0],
                    "subentries": SECTIONS[1:],
                    "wp26_synthetic": True,
                    "purpose": "Fictional source correction API check",
                }
            )
    finally:
        client.close()


def verify(session: requests.Session) -> None:
    source = request(
        session, "GET", "/api/corpus/source", params={"document_id": DOCUMENT_ID}
    )
    original = source["original"]
    thread = request(
        session,
        "POST",
        "/api/threads/intents",
        expected=201,
        json={
            "thread_id": THREAD_ID,
            "document_ids": [DOCUMENT_ID],
            "task": "datamodel",
            "branch": "main",
            "intent": "Synthetic source revision check; do not generate a model.",
        },
    )
    before = thread["documents"]
    edit = {
        "document_id": DOCUMENT_ID,
        "expected_revision": original["revision"],
        "sections": [SECTIONS[0].replace("Petcr", "Peter"), *SECTIONS[1:]],
        "reason": "Correct the fictional OCR typo",
    }
    if source["current"] == original:
        preview = request(session, "POST", "/api/corpus/preview", json=edit)
        require("Peter" in preview["diff"], "Preview is missing the correction.")
    command = dict(edit, operation_id="wp26-local-ocr-correction-v1")
    saved = request(
        session, "POST", "/api/corpus/revisions", expected=201, json=command
    )
    replay = request(
        session, "POST", "/api/corpus/revisions", expected=201, json=command
    )
    require(
        saved["revision"] == replay["revision"],
        "Repeated save created a second revision.",
    )
    require(
        saved["current"] == saved["revision"]["document"],
        "The synthetic fixture has another current correction; inspect it before reusing.",
    )
    old = request(
        session,
        "GET",
        "/api/corpus/source",
        params={
            "document_id": DOCUMENT_ID,
            "revision": original["revision"],
        },
    )
    require(
        old["revision"]["sections"] == SECTIONS, "Original exact source text changed."
    )
    unchanged = request(session, "GET", f"/api/threads/{THREAD_ID}")
    require(
        unchanged["documents"] == before,
        "A source edit silently updated thread evidence.",
    )
    refreshed = request(
        session,
        "PUT",
        f"/api/threads/{THREAD_ID}/documents",
        json={
            "expected_revision": unchanged["revision"],
            "document_ids": [DOCUMENT_ID],
            "refresh_document_ids": [DOCUMENT_ID],
        },
    )
    require(
        refreshed["documents"] == [saved["current"]],
        "Explicit refresh missed the correction.",
    )
    history = request(
        session, "GET", "/api/corpus/history", params={"document_id": DOCUMENT_ID}
    )
    require(len(history["items"]) == 2, "Expected one original and one correction.")
    print(
        "PASS: preview, exact original, idempotent save, history, pinned thread and explicit refresh."
    )


if __name__ == "__main__":
    seed()
    with requests.Session() as session:
        login(session)
        verify(session)
    print("Local synthetic check only; no paid model calls or publication.")
