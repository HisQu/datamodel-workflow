"""A Git remote's address as DMW reads, compares and shows it. Pure, and it never raises:
an address that Python's URL parser can't read is shown as such and compared as written.

- `readable_remote`: whether the parser reads the address whole, its port included; the
  Git read refuses one it can't (`check_mirror_settings`).
- `shown_remote`: host and path only, with no user, password, query or fragment, for every
  title, message and log line that names a remote.
- `remote_identity`: one repository, however its address is written. Host names compare
  without case; a path compares as written, but for a trailing `/`, except on GitHub, whose
  owner and repository names compare without case and take an optional `.git`.
"""

from __future__ import annotations

from typing import Final
from urllib.parse import SplitResult, urlsplit

CASE_INSENSITIVE_PATH_HOSTS: Final = frozenset({"github.com"})
"""Hosts whose repository paths compare without case and with an optional `.git`: GitHub's
owner and repository names do (the import's links already read `github.com` the same way)."""
UNREADABLE: Final = "an unreadable address"


def readable_remote(address: str) -> bool:
    """Whether `address` is a local path, or a URL the parser reads with its port."""
    return "://" not in address or _split(address) is not None


def shown_remote(address: str) -> str:
    """`address` as text may show it: host and path, never a user, password, query or
    fragment. A local path is shown as written; an unreadable URL as `UNREADABLE`."""
    if "://" not in address:
        return address
    parts = _split(address)
    if parts is None:
        return UNREADABLE
    return f"{_host(parts)}{parts.path}"


def remote_identity(address: str) -> str:
    """The one repository `address` names, for comparing addresses (see the module)."""
    if "://" not in address:
        return address.rstrip("/")
    parts = _split(address)
    if parts is None:
        return address
    host = _host(parts)
    path = parts.path.rstrip("/")
    if (parts.hostname or "") in CASE_INSENSITIVE_PATH_HOSTS:
        path = path.lower().removesuffix(".git")
    return f"{parts.scheme.lower()}://{host}{path}"


def _host(parts: SplitResult) -> str:
    host = (parts.hostname or "").lower()
    return host if parts.port is None else f"{host}:{parts.port}"


def _split(address: str) -> SplitResult | None:
    """`address` split, its port read; `None` when the parser refuses either."""
    try:
        parts = urlsplit(address)
        _ = parts.port
    except ValueError:
        return None
    return parts
