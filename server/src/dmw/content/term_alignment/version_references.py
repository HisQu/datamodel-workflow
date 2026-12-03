"""What a person's line names of an upstream repository: the repository, the branch, tag or
commit, or both, in every form people paste (Daniel and Johannes, 3 Dec: "old and new link,
protocoll version as well, like .git or https ssh etc"). The one reader of such a line;
`upstream_imports.requested_version` completes what it leaves out from the pins.

- A GitHub repository in any address form: `https://`, `http://`, `git://`, `ssh://git@`,
  `git@github.com:`, or no scheme (`github.com/…`, `www.github.com/…`); with or without
  `.git` and a trailing `/`. It reads as `https://github.com/<owner>/<name>`.
- A GitHub link into it names the ref too: `/tree/<ref>`, `/commit/<sha>`, `/commits/<ref>`,
  `/releases/tag/<tag>`, the download links old and new (`/archive/<ref>.zip`,
  `/archive/refs/heads|tags/<ref>.tar.gz`), and one segment that is no GitHub page
  (`github.com/<owner>/<name>/<branch>`), as people write a branch.
- Another host's address, `scheme://` or `git@host:path`: SSH and Git's own protocol read as
  `https://` at the same host and path; `http` and `https` stay as written.
- A branch, tag or commit alone; or an address and then a branch, tag or commit.

Pure. Anything it cannot read is refused with `REPOSITORY_REFERENCE_UNREADABLE`, its cause
naming the part.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final, NoReturn
from urllib.parse import urlsplit

from dmw.content.term_alignment.upstream_modules import is_upstream_ref
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.problem_causes import RepositoryReferenceUnreadableCause
from dmw.kernel.remote_addresses import GITHUB_HOST, shown_remote

_SCP_ADDRESS: Final = re.compile(r"(?P<user>[^@/\s]+)@(?P<host>[^:/\s]+):(?P<path>\S+)")
"""Git's `user@host:path`, as GitHub's "SSH" clone button writes it."""
_SCHEMELESS_GITHUB: Final = re.compile(r"(?:www\.)?github\.com/\S*", re.IGNORECASE)
_AS_HTTPS: Final = frozenset({"ssh", "git", "git+ssh", "ssh+git"})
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
        port = parts.port
    except ValueError:
        _unreadable(shown_remote(word))
    scheme = parts.scheme.lower()
    host = (parts.hostname or "").lower().removeprefix("www.")
    # Credentials come from external connections, never from an address (`plain_remote`);
    # SSH's user (`git@`) is no credential. The refusal never repeats one.
    credentials = parts.password is not None or (parts.username and scheme not in _AS_HTTPS)
    named = host or parts.path.strip("/")  # a host, or a path as `file://` names one
    if not named or parts.query or parts.fragment or credentials:
        _unreadable(shown_remote(word))
    if host == GITHUB_HOST:
        return _github(parts.path)
    if scheme in _AS_HTTPS:  # the same repository over HTTPS, at that protocol's own port
        scheme, port = "https", None
    shown_port = "" if port is None else f":{port}"
    return VersionReference(f"{scheme}://{host}{shown_port}{parts.path.rstrip('/')}", None)


def _github(path: str) -> VersionReference:
    segments = [segment for segment in path.split("/") if segment]
    if len(segments) < 2:
        _unreadable(f"{GITHUB_HOST}{path}")
    owner, name, *rest = segments
    repository = f"https://{GITHUB_HOST}/{owner}/{name.removesuffix('.git')}"
    return VersionReference(repository, _linked_ref(rest) if rest else None)


def _linked_ref(rest: list[str]) -> str:
    """The ref a GitHub link names after `<owner>/<name>/`."""
    page, *after = rest
    joined = "/".join(after)
    if page in {"tree", "commits"} and after:
        return _ref(joined)
    if page == "commit" and len(after) == 1:
        return _ref(after[0])
    if page == "releases" and len(after) >= 2 and after[0] == "tag":
        return _ref("/".join(after[1:]))
    if page == "archive" and joined.endswith(_ARCHIVE_SUFFIXES):
        named = next(
            joined.removesuffix(suffix) for suffix in _ARCHIVE_SUFFIXES if joined.endswith(suffix)
        )
        return _ref(named.removeprefix("refs/heads/").removeprefix("refs/tags/"))
    if page not in _PAGES and not after:
        return _ref(page)
    return _unreadable("/".join(rest))


def _ref(text: str) -> str:
    if not is_upstream_ref(text):
        _unreadable(text)
    return text


def _unreadable(part: str) -> NoReturn:
    raise DmwError(
        ErrorCode.REPOSITORY_REFERENCE_UNREADABLE,
        f"DMW cannot read “{part}” as a repository link, branch, tag or commit.",
        details=RepositoryReferenceUnreadableCause(unread=part).model_dump(),
    )
