"""A delivered skill's Tools section says to run each bundled tool exactly as the MCP
endpoint serves `run_tool`: the tool's name and a call its input schema accepts (W2-6,
ADR-0016, design pass K-04). The rendering is module B's, the schema the endpoint's; this
test holds the two together. Fictional data only."""

from __future__ import annotations

import json
import re

from dmw.api.mcp.tools.item_tools import RunToolInput
from dmw.api.mcp.tools.registry import MCP_TOOLS
from dmw.content.process.skill_rendering import BundledToolSummary, render_skill
from dmw.content.process.skills import SkillContent
from dmw.kernel.refs import VersionRef

SKILL = VersionRef.parse("0192f0d2-0000-7000-8000-00000000000a@" + "a" * 40)
TOOL = VersionRef.parse("0192f0d2-0000-7000-8000-00000000000b@" + "b" * 40)


def test_the_tools_section_calls_run_tool_as_the_endpoint_serves_it() -> None:
    skill = SkillContent(
        kind="skill",
        name="fictional-expansion",
        description="Expand abbreviations in fictional entries.",
        files=(),
        body="# Expansion\n",
    )
    rendered = render_skill(
        SKILL,
        skill,
        {},
        (
            BundledToolSummary(
                path="scripts/expand.mjs",
                reference=TOOL,
                name="expand_abbreviations",
                description="Expand known abbreviations.",
            ),
        ),
    )
    text = rendered.files["SKILL.md"].decode()
    line = next(line for line in text.splitlines() if "expand_abbreviations" in line)
    named = re.search(r"DMW's `([a-z_]+)` tool, `(\{.*\})`", line)

    assert named is not None, line
    assert named.group(1) in MCP_TOOLS, "the tool the skill names is served"
    call = RunToolInput.model_validate(json.loads(named.group(2)))
    assert call.tool == str(TOOL), "the pinned version, as the turn may run it"
