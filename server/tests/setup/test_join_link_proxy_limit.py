"""The web container's request limits for join links (#192.2): a seminar room of thirty people
opens one link from one shared address, previewing and joining at once. Their requests have a
bucket of their own, so they neither run out of sign-in's ten nor lock sign-in out for the
room. Guessing secrets is held by the server's per-address backoff on failed secrets."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Final

NGINX: Final = (Path(__file__).resolve().parents[3] / "frontend" / "nginx.conf").read_text(
    encoding="utf-8"
)
SEMINAR_ROOM_REQUESTS: Final = 60
"""Thirty people, each previewing the link and joining through it."""


def _regex_location_for(path: str) -> str:
    """The body of the first regex location that matches `path`, as nginx picks it."""
    for match, body in re.findall(r"location\s+~\s+(\S+)\s*\{([^}]*)\}", NGINX):
        if re.search(match, path):
            return str(body)
    message = f"no regex location matches {path}"
    raise AssertionError(message)


def _zone_rate_per_minute(zone: str) -> int:
    found = re.search(rf"limit_req_zone \$binary_remote_addr zone={zone}:\S+ rate=(\d+)r/m;", NGINX)
    assert found is not None, zone
    return int(found[1])


def _limit(body: str) -> tuple[str, int]:
    found = re.search(r"limit_req zone=(\w+) burst=(\d+) nodelay;", body)
    assert found is not None, body
    return found[1], int(found[2])


def test_a_seminar_room_previews_and_joins_through_one_link_within_its_own_bucket() -> None:
    for route in ("preview", "join"):
        zone, burst = _limit(_regex_location_for(f"/api/accounts/join-links/{route}"))
        assert zone != _limit(_regex_location_for("/api/accounts/sessions"))[0]
        assert burst >= SEMINAR_ROOM_REQUESTS
        assert _zone_rate_per_minute(zone) >= SEMINAR_ROOM_REQUESTS
