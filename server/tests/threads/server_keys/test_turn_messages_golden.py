"""Spec: an API route makes the run's agent instructions the system message of a new session and
every other block, a step's own agent instructions included, one user message (connector.md
CN-6; WD-1+3 D-2: never a system message). schema/turn-messages/golden.json holds module C's
cases; this adapter (the server's server keys) and the connector
(connector/test/routes/turnMessagesGolden.test.ts) both reproduce them, so neither side can
change the rule alone."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Final

import pytest

from dmw.threads.protocol.turns import TurnStart
from dmw.threads.server_keys.turns import _turn_messages

SCHEMA_ROOT: Final = Path(__file__).resolve().parents[4] / "schema"
GOLDEN: Final = SCHEMA_ROOT / "turn-messages" / "golden.json"
CASES: Final = json.loads(GOLDEN.read_text(encoding="utf-8"))["cases"]
TURN: Final = json.loads(
    (SCHEMA_ROOT / "connector-protocol" / "examples" / "turn.start.json").read_text(
        encoding="utf-8"
    )
)["payload"]
"""What the messages don't read: the protocol's example turn."""


@pytest.mark.parametrize("case", CASES, ids=[case["name"] for case in CASES])
def test_the_server_keys_make_module_cs_golden_messages(case: dict[str, object]) -> None:
    session = {**TURN["agent_session"], "mode": case["mode"]}
    turn = TurnStart.model_validate({**TURN, "agent_session": session, "input": case["input"]})

    assert _turn_messages(turn) == case["messages"]
