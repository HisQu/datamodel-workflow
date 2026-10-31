"""Walk files: which seed, who signs in, in which language, and the actions they take.

    {"seed": "rg-texts",
     "segments": [
       {"as": "administrator", "actions": [{"goto": "/workflows", "shot": "workflows"}]},
       {"as": "historian", "locale": "en-GB", "actions": [{"goto": "/threads", "dump": true}]},
       {"actions": [{"goto": "/sign-in", "shot": "sign-in"}]}]}

`seed` names a recipe (seeds.recipe). A segment's `as` is a person the seed made; a segment
without one runs signed out. This side checks the shape the job needs;
`frontend/scripts/sandbox/drive.ts` owns the actions, refuses one it doesn't know, and refuses a
person the seed didn't make before its browser starts."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from . import SandboxError, seeds

if TYPE_CHECKING:
    from pathlib import Path

# Names a walk's fleet job and its results, so it stays a plain word.
WALK_NAME: Final = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")


@dataclass(frozen=True, slots=True)
class Walk:
    """A checked walk file: its name, its seed, and its text as the job carries it."""

    name: str
    seed: str
    text: str

    @property
    def digest(self) -> str:
        return digest(self.text)


def digest(text: str) -> str:
    """A walk's SHA-256, which its summary names."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_walk(path: Path) -> Walk:
    """The walk in `path`, or SandboxError naming what is wrong with it."""
    name = path.stem.lower()
    if WALK_NAME.fullmatch(name) is None:
        message = f"{path.name}: a walk's file name is a plain word (a-z, 0-9, -), up to 40 long"
        raise SandboxError(message)
    try:
        walk = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as error:
        message = f"{path}: {error}"
        raise SandboxError(message) from error
    problems = shape_problems(walk)
    if problems:
        message = f"{path.name}: " + "; ".join(problems)
        raise SandboxError(message)
    # Compact, so the job's step carries it as one short argument.
    text = json.dumps(walk, ensure_ascii=False, separators=(",", ":"))  # noqa: TID251 - bare Python
    return Walk(name=name, seed=str(walk["seed"]), text=text)


def shape_problems(walk: object) -> list[str]:
    if not isinstance(walk, dict):
        return ["a walk is a JSON object with `seed` and `segments`"]
    problems = []
    try:
        seeds.recipe(str(walk.get("seed")))
    except SandboxError as error:
        problems.append(f"`seed`: {error}")
    segments = walk.get("segments")
    if not isinstance(segments, list) or not segments:
        return [*problems, "`segments` is a list of at least one segment"]
    for number, segment in enumerate(segments, start=1):
        if not isinstance(segment, dict):
            problems.append(f"segment {number} is a JSON object")
            continue
        if not isinstance(segment.get("as", "signed out"), str) or segment.get("as") == "":
            problems.append(f"segment {number}: `as` names a person the seed made")
        if not isinstance(segment.get("locale", ""), str):
            problems.append(f"segment {number}: `locale` is a text such as de-DE")
        actions = segment.get("actions")
        if not isinstance(actions, list) or not actions:
            problems.append(f"segment {number}: `actions` is a list of at least one action")
        elif not all(isinstance(action, dict) for action in actions):
            problems.append(f"segment {number}: each action is a JSON object")
    return problems
