"""`skill_rendering@1`: a skill version as an Agent Skills folder (processes.md P-8,
ADR-0016). Pure.

    <name>/SKILL.md            frontmatter name, description, metadata.dmw-skill; the body;
                               a generated "Tools" section for bundled tools
    <name>/references/…        bundled artifacts, byte for byte as their text
    <name>/assets/…

Bundled tools are not written as files: they run only through DMW's `run_tool`, never
through the agent's shell (P-10), so the folder names them and says how to call them. The
folder's digest is the JCS SHA-256 of `{path: sha256 of the file}`; turns record it.

The result passes the Agent Skills reference validator's rules: `SKILL.md` starts with
YAML frontmatter holding `name` (equal to the folder name, 1 to 64 lowercase letters,
digits and single hyphens) and a non-empty `description` of at most 1024 characters, and
only the allowed frontmatter keys.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.process.skills import SkillContent
    from dmw.kernel.refs import VersionRef

SKILL_RENDERING: Final = "skill_rendering@1"
SKILL_FILE_NAME: Final = "SKILL.md"
ALLOWED_FRONTMATTER_KEYS: Final = frozenset(
    {"name", "description", "license", "allowed-tools", "metadata", "compatibility"}
)


@dataclass(frozen=True, slots=True)
class BundledToolSummary:
    """What the Tools section says about one bundled tool."""

    path: str
    reference: VersionRef
    name: str
    description: str


@dataclass(frozen=True, slots=True)
class RenderedSkill:
    name: str
    """The folder name, equal to the skill's name."""
    files: Mapping[str, bytes]
    """Relative path inside the folder → bytes, `SKILL.md` first."""
    digest: str
    rendering: str = SKILL_RENDERING


def render_skill(
    reference: VersionRef,
    skill: SkillContent,
    artifacts: Mapping[str, str],
    tools: tuple[BundledToolSummary, ...],
) -> RenderedSkill:
    """The skill's folder. `artifacts` maps each bundled artifact's path to its text as
    resolved for the Thread; `tools` summarises each bundled tool."""
    body = skill.body if skill.body.endswith("\n") else f"{skill.body}\n"
    lines = [
        "---",
        f"name: {skill.name}",
        f"description: {_yaml_string(skill.description)}",
        "metadata:",
        f"  dmw-skill: {_yaml_string(str(reference))}",
        "---",
        "",
        body,
    ]
    if tools:
        lines.extend(["## Tools", ""])
        lines.extend(
            f"- `{tool.name}` ({tool.path}): {tool.description} Run it with DMW's "
            f'`run_tool` tool, `{{"tool": "{tool.reference}"}}`; never run it in a shell.'
            for tool in tools
        )
        lines.append("")
    files: dict[str, bytes] = {SKILL_FILE_NAME: "\n".join(lines).encode()}
    for path in sorted(artifacts):
        files[path] = artifacts[path].encode()
    return RenderedSkill(
        name=skill.name, files=MappingProxyType(files), digest=rendered_skill_digest(files)
    )


def rendered_skill_digest(files: Mapping[str, bytes]) -> str:
    listing = {path: hashlib.sha256(content).hexdigest() for path, content in files.items()}
    canonical = json.dumps(listing, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return f"sha256:{hashlib.sha256(canonical.encode()).hexdigest()}"


def _yaml_string(text: str) -> str:
    """A double-quoted YAML scalar; JSON's string escapes are valid YAML ones."""
    return json.dumps(text, ensure_ascii=False)
