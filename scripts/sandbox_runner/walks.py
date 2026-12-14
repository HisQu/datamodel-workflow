"""Walk files: which seed, who signs in, in which language, and the actions they take.

    {"seed": "rg-texts",
     "segments": [
       {"as": "administrator", "actions": [{"goto": "/workflows", "shot": "workflows"}]},
       {"as": "historian", "locale": "en-GB", "actions": [{"goto": "/threads", "dump": true}]},
       {"actions": [{"goto": "/sign-in", "shot": "sign-in"}]}]}

`seed` names a recipe (seeds.recipe). A segment's `as` is a person the seed made; a segment
without one runs signed out. This side checks the shape the job needs;
`frontend/scripts/sandbox/drive.ts` owns the actions, refuses one it doesn't know, and refuses a
person the seed didn't make before its browser starts.

A walk with a real agent adds, beside `seed` and `segments`:
- `connectors`: the people whose PC runs DMW's connector, paired on the job's host with the
  host's own Codex sign-in (job_body.py), such as `["administrator"]`;
- `minutes`: how long the walk may take, when its agent's turns need more than WALK_MIN.

A walk may name `after`, a module of the app's own that runs once the walk has ended, whether
it passed or not: `python -m <module> --sandbox-after` against the still running app
(job_body.after_walk, server/tests/e2e/sandbox_seed.py `after_walk`), writing what it reads
into the walk's results, `after/`. The counterpart of a `staged-over-api:` seed.

An `attach` action names files beside the walk file; they are read here, from the walk's own
folder, and travel in its text (`with_attached_files`), since only the text reaches the host."""

from __future__ import annotations

import base64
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
# How long a walk may take on its own; `minutes` gives a walk with an agent's turns more.
WALK_MIN: Final = 10
MOST_WALK_MINUTES: Final = 110
# A walk travels as one argument of its job's step (job.spec), and Linux takes at most 128 KiB in
# one: the files a walk attaches, in base64 in its text, stay well below that.
MOST_ATTACHED_BYTES: Final = 64 * 1024


@dataclass(frozen=True, slots=True)
class Walk:
    """A checked walk file: its name, its seed, its text as the job carries it, and what its
    job needs for it (connectors, a scripted agent on them, minutes, the module run after it)."""

    name: str
    seed: str
    text: str
    connectors: tuple[str, ...] = ()
    scripted_agent: bool = False
    minutes: int = WALK_MIN
    after: str | None = None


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
    return checked(name, with_attached_files(walk, path.parent), path.name)


def with_attached_files(walk: object, folder: Path) -> object:
    """The walk with each `attach` action carrying its files (`files`: base64 by the names it
    gives), read from `folder`, the walk's own. A name outside it or not a file there, a `files`
    the walk sets itself, or more than MOST_ATTACHED_BYTES in all is refused (SandboxError)."""
    segments = walk.get("segments") if isinstance(walk, dict) else None
    actions = [
        action
        for segment in (segments if isinstance(segments, list) else [])
        if isinstance(segment, dict) and isinstance(segment.get("actions"), list)
        for action in segment["actions"]
        if isinstance(action, dict) and "attach" in action
    ]
    root = folder.resolve()
    total = 0
    for action in actions:
        if "files" in action:
            message = "`attach` names the files; their `files` are read from the walk's folder"
            raise SandboxError(message)
        given = action["attach"]
        names = given if isinstance(given, list) else [given]
        files = {name: _attached(root, name) for name in names}
        total += sum(len(content) for content in files.values())
        action["files"] = {
            name: base64.b64encode(content).decode("ascii") for name, content in files.items()
        }
    # A respond's answer, JSON, travels as its text ("answer"): the fleet refuses long base64.
    for segment in segments if isinstance(segments, list) else []:
        for action in segment.get("actions", []) if isinstance(segment, dict) else []:
            if isinstance(action, dict) and "respond" in action:
                answer = _attached(root, action.get("with"))
                total += len(answer)
                action["answer"] = answer.decode("utf-8")
    if total > MOST_ATTACHED_BYTES:
        message = f"a walk attaches at most {MOST_ATTACHED_BYTES} bytes in all, not {total}"
        raise SandboxError(message)
    return walk


def _attached(root: Path, name: object) -> bytes:
    if not isinstance(name, str) or not name:
        message = "`attach` names a file, or a list of files, beside the walk file"
        raise SandboxError(message)
    file = (root / name).resolve()
    if not file.is_relative_to(root) or not file.is_file():
        message = f"`attach`: {name} is not a file in the walk's folder {root}"
        raise SandboxError(message)
    return file.read_bytes()


def walk_of(name: str, text: str) -> Walk:
    """A walk as its job's step was given it (job.spec), on the job's host."""
    return checked(name, json.loads(text), name)


def checked(name: str, walk: object, where: str) -> Walk:
    problems = shape_problems(walk)
    if problems or not isinstance(walk, dict):
        message = f"{where}: " + "; ".join(problems)
        raise SandboxError(message)
    # Compact, so the job's step carries it as one short argument.
    text = json.dumps(walk, ensure_ascii=False, separators=(",", ":"))  # noqa: TID251 - bare Python
    return Walk(
        name=name,
        seed=str(walk["seed"]),
        text=text,
        connectors=tuple(walk.get("connectors", ())),
        scripted_agent=walk.get("scripted_agent", False) is True,
        minutes=walk.get("minutes", WALK_MIN),
        after=walk.get("after"),
    )


def shape_problems(walk: object) -> list[str]:
    if not isinstance(walk, dict):
        return ["a walk is a JSON object with `seed` and `segments`"]
    problems = agent_problems(walk)
    after = walk.get("after")
    if after is not None and (not isinstance(after, str) or not seeds.MODULE.fullmatch(after)):
        problems.append("`after` names a module of the app's own, such as tests.e2e.audit")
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


def agent_problems(walk: dict[str, object]) -> list[str]:
    """What is wrong with a real-agent walk's `connectors`, `scripted_agent` and `minutes`."""
    problems = []
    people = walk.get("connectors", [])
    if not isinstance(people, list) or not all(isinstance(p, str) and p for p in people):
        problems.append("`connectors` lists the people whose PC runs a connector")
    scripted = walk.get("scripted_agent", False)
    if not isinstance(scripted, bool) or (scripted and not people):
        problems.append("`scripted_agent` is true or false, and true only with `connectors`")
    minutes = walk.get("minutes", WALK_MIN)
    if not isinstance(minutes, int) or not 1 <= minutes <= MOST_WALK_MINUTES:
        problems.append(f"`minutes` is a whole number from 1 to {MOST_WALK_MINUTES}")
    return problems
