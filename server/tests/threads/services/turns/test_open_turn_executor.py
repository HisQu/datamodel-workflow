"""Spec: F67 (demo round 3). The open turn says what runs it, the agent or a tool, and when it
was requested, so a tool step never shows "Agent working" and its elapsed time counts from
its request. Pure, over synthetic logs; fictional IDs."""

from __future__ import annotations

from dmw.kernel.ids import TurnId
from dmw.threads.domain.path_types import TurnExecutor
from dmw.threads.domain.path_view import fold_path
from tests.threads.log_builder import OUTLINE, LogBuilder
from tests.threads.tool_turn_log import built_in_tool_request


def test_a_tool_turn_is_run_by_a_tool_and_an_agent_turn_by_the_agent() -> None:
    log = LogBuilder().started(workflow=True)
    log.attached()
    tool_turn = TurnId.generate()
    tool_request = log.appended(
        built_in_tool_request(
            tool_turn, step_key="annotate", based_on_entry=log.entries[-1].number
        ),
        by_system=True,
    )

    tool_view = fold_path(log.entries, OUTLINE, first_own_number=1)
    agent_log = LogBuilder().started(workflow=True)
    agent_log.attached()
    agent_log.requested(TurnId.generate(), step_key="annotate")
    agent_view = fold_path(agent_log.entries, OUTLINE, first_own_number=1)

    assert tool_view.open_turn is not None
    assert tool_view.open_turn.executor is TurnExecutor.TOOL
    assert tool_view.open_turn.requested_at == log.entries[tool_request - 1].at
    assert agent_view.open_turn is not None
    assert agent_view.open_turn.executor is TurnExecutor.AGENT
