"""How turns are prepared, built once from the `[threads]` settings: an agent's turn and a tool's,
over the same selectors."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.threads.preparation.selector_reads import SelectorReader
from dmw.threads.preparation.selector_values import SelectorValueReader
from dmw.threads.preparation.tool_turns import ToolPreparationPolicy, ToolTurnBuilder
from dmw.threads.preparation.turn_builder import TurnBuilder
from dmw.threads.preparation.turn_policy import PreparationPolicy
from dmw.threads.protocol.draft_messages import draft_read_limit

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.kernel.config import ThreadsSettings
    from dmw.threads.frozen_scopes.service import SourceInputs
    from dmw.threads.ports import MemoryPermissions, ReasoningLevelPreferences
    from dmw.threads.preparation.earlier_results import EarlierResults


@dataclass(frozen=True, slots=True)
class TurnPreparation:
    agent_turns: TurnBuilder
    tool_turns: ToolTurnBuilder


def build_turn_preparation(  # noqa: PLR0913 - the parts, by keyword
    settings: ThreadsSettings,
    *,
    content: ContentModule,
    earlier_results: EarlierResults,
    source_inputs: SourceInputs,
    saving_permissions: MemoryPermissions | None,
    reasoning_levels: ReasoningLevelPreferences | None,
    server_version: str,
) -> TurnPreparation:
    selectors = SelectorReader(content, earlier_results)
    return TurnPreparation(
        agent_turns=TurnBuilder(
            content,
            selectors,
            PreparationPolicy(
                maximum_turn_input_bytes=settings.maximum_turn_input_bytes,
                maximum_draft_bytes=draft_read_limit(settings.connector_hub.maximum_frame_bytes),
                characters_per_token=settings.preparation.estimated_characters_per_token,
                default_timeout_seconds=settings.default_turn_timeout_seconds,
                default_maximum_tool_rounds=settings.default_maximum_tool_rounds,
                server_version=server_version,
            ),
            saving_permissions,
            reasoning_levels,
        ),
        tool_turns=ToolTurnBuilder(
            content,
            selectors,
            SelectorValueReader(content, source_inputs),
            ToolPreparationPolicy(
                maximum_inline_input_bytes=settings.tools.maximum_inline_input_bytes,
                default_tool_timeout_seconds=settings.tools.default_tool_timeout_seconds,
                server_version=server_version,
            ),
        ),
    )
