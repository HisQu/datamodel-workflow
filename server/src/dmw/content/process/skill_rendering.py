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
only the allowed frontmatter keys. `read_skill_file` is its inverse for a `SKILL.md` an
upstream folder holds, which a pin follows (M6).
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Final, NoReturn

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.json_forms import compact_json_text, jcs_digest

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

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
    listing: dict[str, JsonValue] = {
        path: hashlib.sha256(content).hexdigest() for path, content in files.items()
    }
    return jcs_digest(listing)


def _yaml_string(text: str) -> str:
    """A double-quoted YAML scalar; JSON's string escapes are valid YAML ones."""
    return compact_json_text(text)


@dataclass(frozen=True, slots=True)
class SkillFileFields:
    """What a skill item takes from an Agent Skills folder's `SKILL.md`."""

    name: str
    description: str
    body: str


_FRONTMATTER: Final = re.compile(r"\A---\n(?P<header>.*?)\n---[ \t]*(?:\n|\Z)", re.DOTALL)
_TOP_LEVEL_KEY: Final = re.compile(r"(?P<key>[A-Za-z0-9_-]+):(?:[ \t]+(?P<value>.*))?")
_BLOCK_INDICATORS: Final = frozenset({">", ">-", ">+", "|", "|-", "|+"})
_SINGLE_QUOTED: Final = re.compile(r"'((?:[^']|'')*)'")
_COMMENT: Final = re.compile(r"[ \t]+#.*")


def read_skill_file(text: str) -> SkillFileFields:
    """The inverse of `render_skill` for an upstream `SKILL.md` (M6): `name` and
    `description` from its frontmatter, one line each, and the body after the one empty line.
    Other keys stay in the pinned source file only. Plain, quoted and block scalars, no other
    YAML; the caller validates. `INVALID_VALUE` saying what is missing."""
    found = _FRONTMATTER.match(text)
    if found is None:
        _refuse_skill_file("SKILL.md starts with no frontmatter between '---' lines.")
    fields: dict[str, list[str]] = {}
    current: list[str] | None = None
    for line in found.group("header").split("\n"):
        key = _TOP_LEVEL_KEY.fullmatch(line)
        if key is not None:
            current = fields.setdefault(key.group("key"), [])
            current.append(key.group("value") or "")
        elif current is not None and (not line.strip() or line[0] in " \t"):
            current.append(line.strip())
        elif line.strip() and not line.startswith("#"):
            _refuse_skill_file(f"SKILL.md's frontmatter line '{line[:40]}' is no key.")
    name, description = (_scalar(fields.get(key), key) for key in ("name", "description"))
    return SkillFileFields(
        name=name, description=description, body=text[found.end() :].removeprefix("\n")
    )


def _scalar(lines: list[str] | None, key: str) -> str:
    """A frontmatter value on one line: a quoted scalar, or plain and block lines joined."""
    if not lines:
        _refuse_skill_file(f"SKILL.md's frontmatter names no {key}.")
    first, rest = lines[0].strip(), [line for line in lines[1:] if line]
    if first[:1] in {'"', "'"}:
        quoted = None if rest else _quoted(first)
        if quoted is None:
            _refuse_skill_file(f"SKILL.md's {key} is no one-line quoted string.")
        return quoted
    first = "" if first in _BLOCK_INDICATORS else first.split(" #", 1)[0].rstrip()
    return " ".join(part for part in (first, *rest) if part)


def _quoted(text: str) -> str | None:
    """A quoted scalar, then at most a ` # comment`; `None` for anything else."""
    if text[0] == "'":
        single = _SINGLE_QUOTED.match(text)
        loaded, end = (None, 0) if single is None else (single[1].replace("''", "'"), single.end())
    else:
        try:  # JSON's string escapes are valid YAML ones
            loaded, end = json.JSONDecoder().raw_decode(text)
        except json.JSONDecodeError:
            return None
    rest = text[end:]
    if not isinstance(loaded, str) or (rest and not _COMMENT.fullmatch(rest)):
        return None
    return loaded


def _refuse_skill_file(message: str) -> NoReturn:
    raise DmwError(ErrorCode.INVALID_VALUE, message, details={"rule": "skill_file"})
