"""The web container gives a project checkpoint's download its own proxy timeouts (ADR-0042
D4): `git bundle create` sends no byte while it counts and compresses, so the first byte of a
large project's checkpoint can come after `/api/`'s 120 s. Fictional paths only."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Final

NGINX: Final = (Path(__file__).resolve().parents[3] / "frontend" / "nginx.conf").read_text(
    encoding="utf-8"
)
PROJECT: Final = "01a15e50-0000-7000-8000-00000000c0de"


def _locations() -> list[tuple[str, dict[str, str]]]:
    """Each `location` of the web container: its match and its directives."""
    found = []
    for match, body in re.findall(r"location\s+([^{]+?)\s*\{([^}]*)\}", NGINX):
        directives = {}
        for line in body.split(";"):
            words = line.split()
            if words and not words[0].startswith("#"):
                directives[words[0]] = " ".join(words[1:])
        found.append((match, directives))
    return found


def _seconds(value: str) -> int:
    assert value.endswith("s"), value
    return int(value.removesuffix("s"))


def _regex_location_for(path: str) -> dict[str, str]:
    """The regex location nginx picks for `path`, ahead of any prefix location (nginx's
    order: the first matching regex wins over the longest prefix without `^~`)."""
    for match, directives in _locations():
        if match.startswith("~ ") and re.search(match.removeprefix("~ "), path):
            return directives
    message = f"no regex location matches {path}; /api/'s 120 s would apply"
    raise AssertionError(message)


def test_the_checkpoint_download_has_its_own_timeouts_and_streams_unbuffered() -> None:
    # Spec: the orchestrator's brief of 2 Nov (package checkpoint-proxy): its own location,
    # at least the /git/ route's timeouts, buffering off; the measured time to the first byte
    # of an RG-sized checkpoint sets the floor (ADR-0042 D4).
    checkpoint = _regex_location_for(f"/api/projects/{PROJECT}/checkpoint")
    git = dict(_locations())["/git/"]

    assert checkpoint == {**checkpoint, "proxy_pass": "http://dmw_server", "proxy_buffering": "off"}
    for timeout in ("proxy_read_timeout", "proxy_send_timeout"):
        assert _seconds(checkpoint[timeout]) >= _seconds(git[timeout]) >= 300


def test_only_the_checkpoint_path_gets_the_long_timeouts() -> None:
    # Spec: every other API path keeps /api/'s location, its WebSocket headers included.
    for path in (
        f"/api/projects/{PROJECT}/checkpoints",
        f"/api/projects/{PROJECT}/checkpoint/x",
        f"/api/projects/{PROJECT}/sources",
        "/api/projects/checkpoint",
    ):
        assert not any(
            match.startswith("~ ") and "checkpoint" in match and re.search(match[2:], path)
            for match, _ in _locations()
        ), path
