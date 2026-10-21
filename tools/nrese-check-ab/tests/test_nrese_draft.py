"""The draft-check request the harness sends, checked without a server: NRESE refuses a
request whose pinned hashes do not match its inputs, so the hashes must be right."""

from __future__ import annotations

import hashlib
import json

from dmw_check_ab.cases import build_case
from dmw_check_ab.nrese_draft import DraftReply, draft_request, n_triples

BUILD = "nrese-server 0.1.0 nrese:draft-check/1"


def test_the_pinned_hashes_are_those_of_the_inputs() -> None:
    body = json.loads(
        draft_request(BUILD, "reasoning", data="<a> <b> <c> .\n", schema="", scope="case")
    )

    assert body["protocol"] == "dmw-store-check/1"
    assert body["input_hashes"]["@active_data"] == hashlib.sha256(b"<a> <b> <c> .\n").hexdigest()
    assert body["input_hashes"]["@active_schema"] == hashlib.sha256(b"").hexdigest()
    assert "query" not in body["inputs"]


def test_the_triples_sent_are_the_triples_dmw_checks() -> None:
    case = build_case("rl-cax-dw")

    text, count = n_triples(case.sources)

    assert count == len([line for line in text.splitlines() if line]) == 5


def test_the_reply_is_read_with_the_fields_the_route_sends() -> None:
    reply = DraftReply.model_validate_json(
        '{"terminal_status":"completed","complete":true,"unsupported":[],'
        '"detail":"1 consistency violations, 32 inferred statements","observed_ask":null,'
        '"logical_consistent":false,"unsatisfiable_classes":["http://e/A"]}'
    )

    assert reply.logical_consistent is False
    assert reply.unsatisfiable_classes == ["http://e/A"]
