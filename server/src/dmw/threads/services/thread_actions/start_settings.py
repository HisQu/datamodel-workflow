"""The settings a start gives its Run (threads.md T-3): the defaults a start without its own
takes, and whether the Run stops before agent steps (O4 of the workflow design proposal,
section 0.8; built provisionally, awaiting acceptance)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.threads.domain.settings import ThreadSettings
from dmw.threads.protocol.turns import TurnTools

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.kernel.refs import VersionRef
    from dmw.threads.services.dependencies import ThreadsPolicy

DEFAULT_PERMISSION_PROFILE: Final = "dmw_tools_only"
"""The connector's built-in profile: DMW's tools only (Q-46 proposal (1))."""


def default_settings(policy: ThreadsPolicy) -> ThreadSettings:
    return ThreadSettings(
        route=None,
        step_routes={},
        permission_profile=DEFAULT_PERMISSION_PROFILE,
        reply_tools=TurnTools(
            dmw=list(policy.default_reply_tools), skill_servers=[], agent_skills=[]
        ),
        reply_item_kinds=(),
        agent_instructions=None,
        history_preamble=policy.default_history_preamble,
    )


async def with_agent_step_stop(
    content: ContentModule,
    settings: ThreadSettings,
    workflow: VersionRef | None,
    *,
    continuing_job: bool,
) -> ThreadSettings:
    """The settings with "Stop before agent steps" as the start sets it. A batch item
    (`continuing_job`) never stops: its batch runs on its own. A start that says keeps its
    word. Otherwise a Run of a Workflow not yet proven (`proven: false`, WI-2.7) stops, and
    one whose Workflow nobody has said it of starts as today (5A)."""
    if continuing_job:
        stops = False
    elif "stop_before_agent_steps" in settings.model_fields_set:
        return settings
    else:
        opened = None if workflow is None else await content.process_items.open_workflow(workflow)
        stops = opened is not None and opened.proven is False
    return settings.model_copy(update={"stop_before_agent_steps": stops})
