"""What a person's line names of an upstream repository: the repository, the branch, tag or
commit, or both, in every form people paste (Daniel and Johannes, 3 Dec: "old and new link,
protocoll version as well, like .git or https ssh etc"). The one reader of such a line;
`upstream_imports.requested_version` completes what it leaves out from the pins.

- A GitHub repository in any address form: `https://`, `http://`, `git://`, `ssh://git@`,
  `git@github.com:`, or no scheme (`github.com/…`, `www.github.com/…`); with or without
  `.git` and a trailing `/`. It reads as `https://github.com/<owner>/<name>`, owner and name
  by the kernel's GitHub rule (`github_repository`).
- A GitHub link into it names the ref too: `/tree/<ref>`, `/commits/<ref>`, `/commit/<sha>`
  (a full commit), `/releases/tag/<tag>`, the download links old and new
  (`/archive/<ref>.zip`, `/archive/refs/heads|tags/<ref>.tar.gz`), and one segment that is no
  GitHub page (`github.com/<owner>/<name>/<branch>`), as people write a branch. A ref may be
  written URL-encoded (`feature%2Foffices`).
- Another host's address, `scheme://` or `git@host:path`, as written: whether its SSH and
  HTTPS addresses name one repository is that host's, so the pins must name it alike.
- A branch, tag or commit alone; or an address and then a branch, tag or commit.

Pure. Anything it cannot read is refused with `REPOSITORY_REFERENCE_UNREADABLE`, its cause
naming the part, never an address's credentials (`shown_remote`).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final, NoReturn
from urllib.parse import unquote, urlsplit

from dmw.content.term_alignment.upstream_modules import is_commit, is_upstream_ref
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.problem_causes import RepositoryReferenceUnreadableCause
from dmw.kernel.remote_addresses import (
    GITHUB_HOST,
    UNREADABLE,
    github_repository,
    shown_remote,
)

_SCP_ADDRESS: Final = re.compile(r"(?P<user>[^@/\s]+)@(?P<host>[^:/\s]+):(?P<path>\S+)")
"""Git's `user@host:path`, as GitHub's "SSH" clone button writes it."""
_SCHEMELESS_GITHUB: Final = re.compile(r"(?:www\.)?github\.com/\S*", re.IGNORECASE)
_GITHUB_HOSTS: Final = frozenset({GITHUB_HOST, f"www.{GITHUB_HOST}"})
_SSH_SCHEMES: Final = frozenset({"ssh", "git+ssh", "ssh+git"})
_SSH_USER: Final = "git"
"""The forges' fixed SSH user (`git@github.com:`): no credential. Any other user part of an
address is refused, never forwarded."""
_WITHHELD: Final = "…"
"""Stands in a refusal for text DMW can't show safely: an address it can't show without its
user part, or a word that may be a token (`_may_be_token`)."""
_TOKEN_PREFIXES: Final = ("ghp_", "gho_", "ghu_", "ghs_", "ghr_", "github_pat_", "glpat-")
"""GitHub's and GitLab's access token prefixes."""
_TOKEN_LENGTH: Final = 30
"""A word this long with no `/` or `.` that is no commit reads as a token, not a ref."""
_ARCHIVE_SUFFIXES: Final = (".tar.gz", ".zip")
_PAGES: Final = frozenset(
    {
        "actions", "activity", "archive", "blame", "blob", "branches", "commit", "commits",
        "compare", "discussions", "forks", "graphs", "issues", "labels", "milestones",
        "network", "projects", "pull", "pulls", "pulse", "raw", "releases", "security",
        "settings", "stargazers", "tags", "tree", "watchers", "wiki",
    }
)  # fmt: skip
"""GitHub's own pages under a repository: a single segment that is none of them is a ref."""


@dataclass(frozen=True, slots=True)
class VersionReference:
    repository: str | None
    """The repository's address as the pins compare it (`remote_identity`); `None` if the
    line names none."""
    ref: str | None
    """A branch, tag or commit; `None` if the line names none."""


def version_reference(text: str) -> VersionReference:
    """What `text` names (see the module); refused, naming the part, when it can't be read."""
    words = text.split()
    if len(words) > 2:
        _unreadable(" ".join(words[2:]))
    addressed = [_address(word) for word in words]
    if len(words) == 2:
        first, second = addressed
        if first is None or second is not None:
            _unreadable(words[1] if first is not None else words[0])
        return VersionReference(first.repository, _ref(words[1]))
    if not words:
        return VersionReference(None, None)
    return addressed[0] or VersionReference(None, _ref(words[0]))


def _address(word: str) -> VersionReference | None:
    """The repository and ref an address names; `None` for a word that is no address."""
    if _SCHEMELESS_GITHUB.fullmatch(word):
        word = f"https://{word}"
    elif scp := _SCP_ADDRESS.fullmatch(word):
        word = f"ssh://{scp['user']}@{scp['host']}/{scp['path']}"
    if "://" not in word:
        return None
    try:
        parts = urlsplit(word)
        _ = parts.port
    except ValueError:
        _unreadable(word)
    host = (parts.hostname or "").lower()
    # Credentials come from external connections, never from an address (`plain_remote`).
    credentials = parts.password is not None or (
        parts.username is not None
        and (parts.scheme.lower() not in _SSH_SCHEMES or parts.username != _SSH_USER)
    )
    named = host or parts.path.strip("/")  # a host, or a path as `file://` names one
    if not named or parts.query or parts.fragment or credentials:
        _unreadable(word)
    if host in _GITHUB_HOSTS:
        return _github(parts.path)
    return VersionReference(word.rstrip("/"), None)


def _github(path: str) -> VersionReference:
    segments = [segment for segment in path.split("/") if segment]
    named = github_repository("/".join(segments[:2]))
    if named is None:
        _unreadable(f"{GITHUB_HOST}{path}")
    owner, name = named
    rest = segments[2:]
    return VersionReference(
        f"https://{GITHUB_HOST}/{owner}/{name}", _linked_ref(rest) if rest else None
    )


def _linked_ref(rest: list[str]) -> str:
    """The ref a GitHub link names after `<owner>/<name>/`."""
    page, *after = rest
    joined = unquote("/".join(after))
    if page in {"tree", "commits"} and after:
        return _ref(joined)
    if page == "commit" and is_commit(joined):
        return joined
    if page == "releases" and len(after) >= 2 and after[0] == "tag":
        return _ref(unquote("/".join(after[1:])))
    if page == "archive" and joined.endswith(_ARCHIVE_SUFFIXES):
        named = next(
            joined.removesuffix(suffix) for suffix in _ARCHIVE_SUFFIXES if joined.endswith(suffix)
        )
        return _ref(named.removeprefix("refs/heads/").removeprefix("refs/tags/"))
    if page not in _PAGES and not after:
        return _ref(unquote(page))
    return _unreadable("/".join(rest))


def _ref(text: str) -> str:
    """`text` as a branch, tag or commit; refused when it is none, or starts as an access
    token does, which a pasted line must never carry into a Run."""
    if not is_upstream_ref(text) or text.startswith(_TOKEN_PREFIXES):
        _unreadable(text)
    return text


def _unreadable(part: str) -> NoReturn:
    """The refusal naming `part`, in its message and its cause alike (both are logged): each
    address in it as `shown_remote` shows one, without a user, password, query or fragment;
    address-like text it can't read that way is withheld, whichever exit refuses."""
    shown = " ".join(_shown(word) for word in part.split())
    raise DmwError(
        ErrorCode.REPOSITORY_REFERENCE_UNREADABLE,
        f"DMW cannot read “{shown}” as a repository link, branch, tag or commit.",
        details=RepositoryReferenceUnreadableCause(unread=shown).model_dump(),
    )


def _shown(word: str) -> str:
    if scp := _SCP_ADDRESS.fullmatch(word):
        word = f"ssh://{scp['user']}@{scp['host']}/{scp['path']}"
    if "://" not in word:
        return _WITHHELD if "@" in word or _may_be_token(word) else word
    shown = shown_remote(word)
    return _WITHHELD if shown in {UNREADABLE, ""} else shown


def _may_be_token(word: str) -> bool:
    """A word pasted beside a link that may be an access token: a known token prefix, or a
    long run with no `/` or `.` that is no commit ID. Short refs and paths stay readable."""
    return word.startswith(_TOKEN_PREFIXES) or (
        len(word) >= _TOKEN_LENGTH and "/" not in word and "." not in word and not is_commit(word)
    )
