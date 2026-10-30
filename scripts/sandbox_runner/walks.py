"""Walk files: which seed, who signs in, in which language, and the actions they take.

    {"seed": "rg-texts",
     "segments": [
       {"as": "administrator", "actions": [{"goto": "/workflows", "shot": "workflows"}]},
       {"as": "historian", "locale": "en-GB", "actions": [{"goto": "/threads", "dump": true}]}]}

This side checks the shape the job needs; `frontend/scripts/sandbox/drive.ts` owns the actions
and refuses one it doesn't know. A segment runs in its role's own browser context, which keeps
its cookies and page from one segment of that role to the next."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Literal, get_args

from . import SandboxError

if TYPE_CHECKING:
    from collections.abc import Collection
    from pathlib import Path

Role = Literal["administrator", "historian"]
ROLES: Final = get_args(Role)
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


def read_walk(path: Path, seeds: Collection[str]) -> Walk:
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
    problems = shape_problems(walk, seeds)
    if problems:
        message = f"{path.name}: " + "; ".join(problems)
        raise SandboxError(message)
    # Compact, so the job's step carries it as one short argument.
    text = json.dumps(walk, ensure_ascii=False, separators=(",", ":"))  # noqa: TID251 - bare Python
    return Walk(name=name, seed=str(walk["seed"]), text=text)


def shape_problems(walk: object, seeds: Collection[str]) -> list[str]:
    if not isinstance(walk, dict):
        return ["a walk is a JSON object with `seed` and `segments`"]
    problems = []
    if walk.get("seed") not in seeds:
        problems.append(f"`seed` is one of {', '.join(sorted(seeds))}")
    segments = walk.get("segments")
    if not isinstance(segments, list) or not segments:
        return [*problems, "`segments` is a list of at least one segment"]
    for number, segment in enumerate(segments, start=1):
        if not isinstance(segment, dict) or segment.get("as") not in ROLES:
            problems.append(f"segment {number}: `as` is one of {', '.join(ROLES)}")
            continue
        if not isinstance(segment.get("locale", ""), str):
            problems.append(f"segment {number}: `locale` is a text such as de-DE")
        actions = segment.get("actions")
        if not isinstance(actions, list) or not actions:
            problems.append(f"segment {number}: `actions` is a list of at least one action")
        elif not all(isinstance(action, dict) for action in actions):
            problems.append(f"segment {number}: each action is a JSON object")
    return problems
