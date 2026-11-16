"""A deploy rehearsal's search, before and after the switch (scripts/deploy_rehearse.py,
docs/deploy.md D-12; the search guide's SG-8: nobody waits for a search index). Fictional data
only; standard library only, as the deploy scripts.

On the old stack Ada imports a small corpus and searches it until it finds, as people did before
the deploy: the old stack's search index then holds its records, in the old stack's definition.
On the new stack, right after its start, every search must answer within ANSWER_SECONDS, while
the new stack prepares its index (`index: preparing`) or once it has (`ready`), and the same
search must find the same document within READY_SECONDS, nobody's search driving it. A deploy
that leaves people's searches waiting fails the rehearsal.
"""

from __future__ import annotations

import json
import time
import urllib.parse
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from sandbox_runner import SandboxError, accounts, seeds

if TYPE_CHECKING:
    from pathlib import Path

SEARCH_FILE: Final = "search.json"
# The old stack may build its index inside the first search (before SG-8) and refuse while its
# search engine starts; it is given what the server's own readiness wait allows.
OLD_FINDS_SECONDS: Final = 900
ANSWER_SECONDS: Final = 10.0
"""Far below the 120 s a search waited on the server on 16 Nov; a search that prepares would not
answer within it."""
READY_SECONDS: Final = 300
"""RG's corpus took 60 s from a fresh index on a production-sized stack (SG-8); this corpus is
three notes."""
POLL_SECONDS: Final = 5
WORDS: Final = "benefice"
FOUND: Final = "note-benefice"
_SEGMENTATION: Final = {
    "format": "dmw-segmentation/1",
    "document_segment_type": "note",
    "rules": {},
}
_NOTES: Final = (
    {"key": FOUND, "text": "Ortwin Fabelmann asks for a benefice in Sonstwo; granted."},
    {"key": "note-convent", "text": "Imma Erfunden, abbess of a made-up convent."},
    {"key": "note-layman", "text": "Konrad Beispiel, layman. No petitions recorded."},
)


@dataclass(frozen=True, slots=True)
class Searched:
    """One search's answer as the rehearsal judges it."""

    seconds: float
    index: str
    """`ready`, or `preparing`; an old stack that has no such field is `ready`."""
    keys: tuple[str, ...]


def stage(origin: str, seed_files: Path) -> str:
    """The corpus on the old stack, found by its search; its check line."""
    token = _ada(origin, seed_files)
    created = accounts.api(
        origin, "POST", "/projects", {"name": "Fictional search", "start_with_dmw_library": False},
        token,
    )  # fmt: skip
    project = accounts.text_at(created, "id")
    corpus_body = {"name": "Fictional notes", "segmentation": _SEGMENTATION}
    corpus = accounts.text_at(
        accounts.api(origin, "POST", f"/projects/{project}/corpora", corpus_body, token),
        "corpus_id",
    )
    imported = {
        "mode": "replace_all",
        "expected_version": None,
        "segmentation": None,
        "documents": [{**note, "metadata": {}} for note in _NOTES],
    }
    accounts.api(origin, "POST", f"/corpora/{corpus}/imports", imported, token)
    state = {"project": project, "corpus": corpus}
    (seed_files / SEARCH_FILE).write_text(json.dumps(state) + "\n", encoding="utf-8")  # noqa: TID251
    deadline = time.monotonic() + OLD_FINDS_SECONDS
    while True:
        try:
            found = search(origin, token, project, corpus)
        except SandboxError:
            found = None
        if found is not None and found.keys == (FOUND,):
            return f"the old stack's search found {FOUND} after {found.seconds:.1f} s"
        if time.monotonic() > deadline:
            message = f"the old stack's search didn't find {FOUND} within {OLD_FINDS_SECONDS} s"
            raise SandboxError(message)
        time.sleep(POLL_SECONDS)


def staged(seed_files: Path) -> bool:
    return (seed_files / SEARCH_FILE).is_file()


def answered(origin: str, seed_files: Path) -> list[str]:
    """On the new stack right after its start: each search answers at once, and the staged
    one finds its document within READY_SECONDS; check lines, or SandboxError."""
    state = json.loads((seed_files / SEARCH_FILE).read_text(encoding="utf-8"))
    token = _ada(origin, seed_files)
    started = time.monotonic()
    lines: list[str] = []
    while True:
        found = search(origin, token, state["project"], state["corpus"])
        waited = time.monotonic() - started
        if found.seconds > ANSWER_SECONDS:
            message = (
                f"a search on the new stack took {found.seconds:.1f} s, {waited:.0f} s after its "
                f"start; people's searches must not wait for the index ({ANSWER_SECONDS:.0f} s)"
            )
            raise SandboxError(message)
        if waited > READY_SECONDS:  # a find after the bound fails too
            message = (
                f"the new stack's search did not find within {READY_SECONDS} s ({waited:.0f} s)"
            )
            raise SandboxError(message)
        if not lines or found.index == "ready":
            keys = ", ".join(found.keys) or "nothing"
            lines.append(
                f"{waited:.0f} s after the start: index {found.index}, answered in "
                f"{found.seconds:.1f} s, found {keys}"
            )
        if found.index == "ready":
            if found.keys != (FOUND,):
                message = f"the new stack's ready search found {list(found.keys)}, not {FOUND}"
                raise SandboxError(message)
            return lines
        time.sleep(POLL_SECONDS)


def search(origin: str, token: str, project: str, corpus: str) -> Searched:
    query = urllib.parse.urlencode({"query": WORDS, "corpus": corpus})
    started = time.monotonic()
    answer = accounts.api(origin, "GET", f"/projects/{project}/search?{query}", None, token)
    seconds = time.monotonic() - started
    index = answer.get("index", "ready") if isinstance(answer, dict) else None
    hits = answer.get("hits") if isinstance(answer, dict) else None
    if index not in {"ready", "preparing"} or not isinstance(hits, list):
        message = f"the search's answer is not a search result: {str(answer)[:300]}"
        raise SandboxError(message)
    keys = tuple(sorted(str(hit.get("document_key")) for hit in hits if isinstance(hit, dict)))
    return Searched(seconds=seconds, index=index, keys=keys)


def _ada(origin: str, seed_files: Path) -> str:
    people = json.loads((seed_files / seeds.ACCOUNTS_FILE).read_text(encoding="utf-8"))
    ada = people["administrator"]
    return accounts.session_token(
        origin, accounts.Account(ada["email"], ada["name"], ada["password"])
    )
