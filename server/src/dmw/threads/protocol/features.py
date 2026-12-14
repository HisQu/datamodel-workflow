"""The features this server speaks (connector-protocol.md, Versioning and features). A
connection agrees to those both sides list; each feature's name stays beside its messages."""

from __future__ import annotations

from typing import Final

from dmw.threads.protocol.agent_program_messages import AGENT_PROGRAMS_FEATURE
from dmw.threads.protocol.agent_sign_in_messages import AGENT_SIGN_IN_FEATURE
from dmw.threads.protocol.agent_sign_out_messages import AGENT_SIGN_OUT_FEATURE
from dmw.threads.protocol.connector_messages import AGENT_SESSION_EVICTION_FEATURE
from dmw.threads.protocol.draft_messages import RUN_BOXES_FEATURE
from dmw.threads.protocol.page_messages import PAGES_FEATURE
from dmw.threads.protocol.tool_approval_messages import TOOL_APPROVALS_FEATURE
from dmw.threads.protocol.tool_runs import TOOL_RUNS_V2_FEATURE
from dmw.threads.protocol.tool_turns import (
    TOOL_MODEL_PROVISIONING_FEATURE,
    TOOL_RUNS_IN_TURN_FEATURE,
)
from dmw.threads.protocol.turns import RUN_PERMISSION_MODES_FEATURE, STEP_INSTRUCTIONS_FEATURE
from dmw.threads.protocol.update_messages import UPDATES_FEATURE
from dmw.threads.protocol.workspace_messages import WORKSPACES_FEATURE

SERVER_FEATURES: Final = frozenset(
    {
        TOOL_RUNS_V2_FEATURE,
        TOOL_RUNS_IN_TURN_FEATURE,
        WORKSPACES_FEATURE,
        PAGES_FEATURE,
        AGENT_SIGN_IN_FEATURE,
        AGENT_SIGN_OUT_FEATURE,
        AGENT_PROGRAMS_FEATURE,
        TOOL_APPROVALS_FEATURE,
        AGENT_SESSION_EVICTION_FEATURE,
        TOOL_MODEL_PROVISIONING_FEATURE,
        STEP_INSTRUCTIONS_FEATURE,
        RUN_BOXES_FEATURE,
        UPDATES_FEATURE,
        RUN_PERMISSION_MODES_FEATURE,
    }
)
