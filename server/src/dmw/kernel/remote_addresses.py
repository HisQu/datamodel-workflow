"""A Git remote's address as DMW reads, shows, admits and compares it: one rule for module A's
GitHub locator, module B's pinned modules, mirrors and corpus seeds. Pure, and it never
raises: an address that Python's URL parser can't read is shown as such and compared as
written.

- `readable_remote`: whether the parser reads a `scheme://` address whole, its port too.
- `plain_remote`: what a pin may name: a readable `scheme://` address with no user, password,
  query or fragment (credentials come from external connections, never from an address).
- `shown_remote`: host and path only, for every title, message and log line naming a remote.
- `remote_identity`: one repository, however its address is written. Host names compare
  without case and keep an IPv6 host's brackets; a path compares as written, but for a
  trailing `/`, and a query is part of it. On GitHub, owner and name compare without case
  and `.git` is optional (`github_repository`, `github_repository_key`).
"""

from __future__ import annotations

from typing import Final
from urllib.parse import SplitResult, quote, urlsplit

GITHUB_HOST: Final = "github.com"
"""The host whose repository paths follow `github_repository` in an identity. Module A's
locator applies the same rule to the GitHub host it is configured with."""
UNREADABLE: Final = "an address DMW does not read"


def readable_remote(address: str) -> bool:
    """Whether `address` is a local path, or a URL the parser reads with its port."""
    return "://" not in address or _split(address) is not None


def plain_remote(address: str) -> bool:
    """Whether a pin may name `address`: a readable `scheme://` URL with a host or a path,
    and no user, password, query or fragment."""
    parts = _split(address) if "://" in address else None
    return (
        parts is not None
        and bool(parts.hostname or parts.path.strip("/"))
        and parts.username is None
        and parts.password is None
        and not parts.query
        and not parts.fragment
    )


def shown_remote(address: str) -> str:
    """`address` as text may show it: host and path, never a user, password, query or
    fragment; anything not a readable `scheme://` URL as `UNREADABLE`."""
    parts = _split(address) if "://" in address else None
    if parts is None:
        return UNREADABLE
    return f"{_host(parts)}{parts.path}"


def public_remote(address: str) -> str:
    """`address` as a reader may follow it: scheme, host and path, never a user, password,
    query or fragment; anything not a readable `scheme://` URL as `UNREADABLE`."""
    parts = _split(address) if "://" in address else None
    if parts is None:
        return UNREADABLE
    return f"{parts.scheme.lower()}://{_host(parts)}{parts.path}"


def remote_identity(address: str) -> str:
    """The one repository `address` names, for comparing addresses (see the module)."""
    if "://" not in address:
        return address.rstrip("/")
    parts = _split(address)
    if parts is None:
        return address
    path = parts.path.rstrip("/")
    if (parts.hostname or "") == GITHUB_HOST and (named := github_repository(path)) is not None:
        path = f"/{github_repository_key(*named)}"
    query = f"?{parts.query}" if parts.query else ""
    return f"{parts.scheme.lower()}://{_host(parts)}{path}{query}"


def file_at_commit(address: str, commit: str, path: str) -> str | None:
    """A link a reader may follow to the file at `path` at `commit` of the repository
    `address`, as its host shows a file, whatever form the address takes; `None` for a host
    whose file pages DMW doesn't know (only GitHub's today) or an address it can't read."""
    parts = _split(address) if "://" in address else None
    if parts is None or (parts.hostname or "").lower() != GITHUB_HOST:
        return None
    named = github_repository(parts.path)
    if named is None:
        return None
    owner, name = named
    return f"https://{GITHUB_HOST}/{owner}/{name}/blob/{quote(commit)}/{quote(path.lstrip('/'))}"


def github_repository(path: str) -> tuple[str, str] | None:
    """The owner and name a GitHub repository path names, as written: `/<owner>/<name>`,
    with an optional trailing `/` and `.git` (lowercase, as Git writes it); `None` for any
    other shape. Owner and name compare by `github_repository_key`."""
    segments = path.strip("/").removesuffix(".git").split("/")
    if len(segments) != 2 or not all(segments):
        return None
    return segments[0], segments[1]


def github_repository_key(owner: str, name: str) -> str:
    """The one key of a GitHub repository, `<owner>/<name>` without case, as GitHub compares
    them: an identity's path and module A's lease comparison both use it."""
    return f"{owner}/{name}".lower()


def _host(parts: SplitResult) -> str:
    host = (parts.hostname or "").lower()
    if ":" in host:
        host = f"[{host}]"
    return host if parts.port is None else f"{host}:{parts.port}"


def _split(address: str) -> SplitResult | None:
    """`address` split, its port read; `None` when the parser refuses either."""
    try:
        parts = urlsplit(address)
        _ = parts.port
    except ValueError:
        return None
    return parts
