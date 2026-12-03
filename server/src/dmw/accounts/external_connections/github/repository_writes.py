"""Writing to one repository as DMW's GitHub App: a new branch with files, and a draft pull
request from it (V14; ADR-0035 amendment D10, ADR-0037 D8; built provisionally, awaiting
acceptance).

The installation executes a release a person authorised in DMW (ADR-0037 D8), so no person's
GitHub token is used: an installation token is minted for exactly the one named repository
with `contents: write` and `pull_requests: write`, used for this write and revoked after it.
Nothing is merged, nothing is force-pushed, and an existing branch is never moved. The write
is idempotent by content: a branch, with or without an open pull request, counts as this
release only if its head is exactly these files on the base it was cut from, and an open pull
request's base branch must be the requested one; anything else is refused.

Endpoints follow GitHub's REST API, version 2022-11-28 (Git database and pulls).
"""

from __future__ import annotations

import base64
import re
from contextlib import suppress
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final, Protocol, final
from urllib.parse import quote

from pydantic import BaseModel, ConfigDict, RootModel, SecretStr

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.provider_http import provider_unavailable
from dmw.kernel.remote_addresses import shown_remote

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from pydantic import JsonValue

    from dmw.accounts.external_connections.model import RepositoryLocator
    from dmw.kernel.provider_http import ProviderResponse

PROVIDER_NAME: Final = "GitHub"
_API_VERSION: Final = "2022-11-28"
_WRITE_PERMISSIONS: Final = {"contents": "write", "pull_requests": "write"}
_FULL_NAME: Final = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")


class HttpSender(Protocol):
    """What the writer needs of the kernel's `ProviderHttp`: one request, any status back."""

    async def send(
        self, method: str, url: str, *, headers: Mapping[str, str], body: bytes | None = None
    ) -> ProviderResponse: ...


@dataclass(frozen=True, slots=True)
class FileToWrite:
    path: str
    content: bytes


@dataclass(frozen=True, slots=True)
class PullRequestDraft:
    repository: str
    """`owner/name`, or a Git address on the App's host."""
    base_branch: str
    branch: str
    """A new branch; never one that holds other files."""
    files: tuple[FileToWrite, ...]
    commit_message: str
    title: str
    body: str
    base_commit: str | None = None
    """The commit the new branch is cut from, which must be in the base branch's history;
    `None`: the base branch's head. A change made against one upstream commit is cut from it,
    so a moved base shows as Git's conflict in the pull request, never as an overwrite."""


@dataclass(frozen=True, slots=True)
class OpenedPullRequest:
    number: int
    url: str
    branch: str
    commit: str
    already_open: bool
    """True: the pull request was open from an earlier run of the same release."""


class _Model(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)


class _Installation(_Model):
    id: int
    permissions: dict[str, str] | None = None
    """What the installation was granted, by permission: `read`, `write` or `admin`."""


class _Token(_Model):
    token: SecretStr


class _Sha(_Model):
    sha: str


class _RefObject(_Model):
    sha: str


class _Ref(_Model):
    object: _RefObject


class _Commit(_Model):
    sha: str
    tree: _Sha
    parents: tuple[_Sha, ...]


class _Branch(_Model):
    ref: str


class _Pull(_Model):
    number: int
    html_url: str
    head: _Sha
    base: _Branch


class _Pulls(RootModel[list[_Pull]]):
    model_config = ConfigDict(frozen=True)


class _Comparison(_Model):
    status: str


@final
class GitHubRepositoryWriter:
    __slots__ = ("_api_url", "_http", "_jwt", "_locate")

    def __init__(
        self,
        *,
        api_url: str,
        http: HttpSender,
        app_jwt: Callable[[], SecretStr],
        locate: Callable[[str], RepositoryLocator | None],
    ) -> None:
        self._api_url = api_url
        self._http = http
        self._jwt = app_jwt
        self._locate = locate

    async def open_draft_pull_request(self, draft: PullRequestDraft) -> OpenedPullRequest:
        """`INVALID_VALUE` for an address on another host; `PERMISSION_DENIED` if the App is
        not installed on the repository or lacks write access; `EXPORT_TARGET_FAILED` if the
        base branch is missing or lacks the base commit, or the branch holds something else;
        `DEPENDENCY_UNAVAILABLE` if GitHub does not answer as expected."""
        draft = replace(draft, repository=self._full_name(draft.repository))
        repository = _repository_path(draft.repository)
        token = await self._installation_token(draft.repository, repository)
        try:
            return await self._write(draft, repository, token)
        finally:
            # Best effort: the token expires within the hour anyway.
            with suppress(DmwError):
                await self._api("DELETE", "/installation/token", bearer=token)

    async def _write(
        self, draft: PullRequestDraft, repository: str, token: SecretStr
    ) -> OpenedPullRequest:
        """One rule for "this release already exists": the branch's head is exactly these
        files on the base it was cut from, so a run again after a stop finds its own work even
        when the base branch moved on since, and anything else on the branch is refused."""
        if draft.base_commit is not None:
            await self._require_in_base_branch(repository, draft, token)
        owner = draft.repository.split("/", 1)[0]
        pulls = await self._api(
            "GET",
            f"{repository}/pulls?state=open&head={quote(owner)}:{quote(draft.branch, safe='')}",
            bearer=token,
        )
        open_pulls = _ok(pulls, 200).parsed(_Pulls, provider=PROVIDER_NAME).root
        if open_pulls:
            found = open_pulls[0]
            if found.base.ref != draft.base_branch:
                raise _other_release(draft)
            await self._require_release(repository, found.head.sha, draft, token)
            return OpenedPullRequest(
                found.number, found.html_url, draft.branch, found.head.sha, already_open=True
            )
        existing = await self._api(
            "GET", f"{repository}/git/ref/heads/{_ref(draft.branch)}", bearer=token
        )
        if existing.status == 200:
            head = existing.parsed(_Ref, provider=PROVIDER_NAME).object.sha
            await self._require_release(repository, head, draft, token)
        elif existing.status == 404:
            head = await self._new_branch(repository, draft, token)
        else:
            raise provider_unavailable(PROVIDER_NAME)
        opened = _ok(
            await self._api(
                "POST",
                f"{repository}/pulls",
                bearer=token,
                body={
                    "title": draft.title,
                    "body": draft.body,
                    "head": draft.branch,
                    "base": draft.base_branch,
                    "draft": True,
                },
            ),
            201,
        ).parsed(_Pull, provider=PROVIDER_NAME)
        return OpenedPullRequest(
            opened.number, opened.html_url, draft.branch, head, already_open=False
        )

    async def _new_branch(self, repository: str, draft: PullRequestDraft, token: SecretStr) -> str:
        """One commit of the files on the draft's base commit, else on the base branch's head,
        as the new branch; its sha."""
        base = draft.base_commit or (
            _ok(
                await self._api(
                    "GET", f"{repository}/git/ref/heads/{_ref(draft.base_branch)}", bearer=token
                ),
                200,
            )
            .parsed(_Ref, provider=PROVIDER_NAME)
            .object.sha
        )
        base_tree = (await self._commit(repository, base, token)).tree.sha
        tree = await self._tree(repository, base_tree, draft.files, token)
        head = (
            _ok(
                await self._api(
                    "POST",
                    f"{repository}/git/commits",
                    bearer=token,
                    body={"message": draft.commit_message, "tree": tree, "parents": [base]},
                ),
                201,
            )
            .parsed(_Sha, provider=PROVIDER_NAME)
            .sha
        )
        _ok(
            await self._api(
                "POST",
                f"{repository}/git/refs",
                bearer=token,
                body={"ref": f"refs/heads/{draft.branch}", "sha": head},
            ),
            201,
        )
        return head

    async def _require_release(
        self, repository: str, head: str, draft: PullRequestDraft, token: SecretStr
    ) -> None:
        """`EXPORT_TARGET_FAILED` unless `head` is one commit holding exactly the draft's
        files on its own parent, the base it was cut from: the draft's base commit if it names
        one."""
        commit = await self._commit(repository, head, token)
        if len(commit.parents) != 1 or draft.base_commit not in {None, commit.parents[0].sha}:
            raise _other_release(draft)
        parent_tree = (await self._commit(repository, commit.parents[0].sha, token)).tree.sha
        if commit.tree.sha != await self._tree(repository, parent_tree, draft.files, token):
            raise _other_release(draft)

    async def _require_in_base_branch(
        self, repository: str, draft: PullRequestDraft, token: SecretStr
    ) -> None:
        """`EXPORT_TARGET_FAILED` unless the base branch exists (a tag is no pull request's
        base) and its history holds the base commit: after a rewrite of the branch, a pull
        request from that commit would carry changes the branch no longer has."""
        found = await self._api(
            "GET", f"{repository}/git/ref/heads/{_ref(draft.base_branch)}", bearer=token
        )
        if found.status == 404:
            raise _base_refused(draft, f"has no branch {draft.base_branch}")
        head = _ok(found, 200).parsed(_Ref, provider=PROVIDER_NAME).object.sha
        compared = _ok(
            await self._api(
                "GET", f"{repository}/compare/{draft.base_commit}...{head}", bearer=token
            ),
            200,
        ).parsed(_Comparison, provider=PROVIDER_NAME)
        if compared.status not in {"ahead", "identical"}:
            raise _base_refused(
                draft, f"no longer holds commit {draft.base_commit} in {draft.base_branch}"
            )

    def _full_name(self, repository: str) -> str:
        if _FULL_NAME.fullmatch(repository):
            return repository
        located = self._locate(repository)
        if located is None:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"{shown_remote(repository)} is no repository on the GitHub host DMW's App is "
                "installed on.",
                details={"provider": "github", "rule": "github_repository"},
            )
        return located.full_name

    async def _installation_token(self, full_name: str, repository: str) -> SecretStr:
        found = await self._api("GET", f"{repository}/installation", bearer=self._jwt())
        if found.status == 404:
            raise _not_writable(full_name)
        installation = _ok(found, 200).parsed(_Installation, provider=PROVIDER_NAME)
        missing = _missing_permissions(installation.permissions)
        if missing:
            raise _lacks_permissions(full_name, missing)
        response = await self._api(
            "POST",
            f"/app/installations/{installation.id}/access_tokens",
            bearer=self._jwt(),
            body={"repositories": [full_name.split("/", 1)[1]], "permissions": _WRITE_PERMISSIONS},
        )
        if response.status == 422:  # GitHub: the requested permissions are not granted
            raise _lacks_permissions(full_name, _requested_permissions(), exact=False)
        if response.status in {403, 404}:
            raise _not_writable(full_name)
        return _ok(response, 201).parsed(_Token, provider=PROVIDER_NAME).token

    async def _commit(self, repository: str, sha: str, token: SecretStr) -> _Commit:
        response = await self._api("GET", f"{repository}/git/commits/{sha}", bearer=token)
        return _ok(response, 200).parsed(_Commit, provider=PROVIDER_NAME)

    async def _tree(
        self, repository: str, base_tree: str, files: tuple[FileToWrite, ...], token: SecretStr
    ) -> str:
        entries = []
        for file in files:
            blob = _ok(
                await self._api(
                    "POST",
                    f"{repository}/git/blobs",
                    bearer=token,
                    body={
                        "content": base64.b64encode(file.content).decode("ascii"),
                        "encoding": "base64",
                    },
                ),
                201,
            ).parsed(_Sha, provider=PROVIDER_NAME)
            entries.append({"path": file.path, "mode": "100644", "type": "blob", "sha": blob.sha})
        response = await self._api(
            "POST",
            f"{repository}/git/trees",
            bearer=token,
            body={"base_tree": base_tree, "tree": entries},
        )
        return _ok(response, 201).parsed(_Sha, provider=PROVIDER_NAME).sha

    async def _api(
        self,
        method: str,
        path: str,
        *,
        bearer: SecretStr,
        body: dict[str, object] | None = None,
    ) -> ProviderResponse:
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": _API_VERSION,
            "Authorization": f"Bearer {bearer.get_secret_value()}",
        }
        if body is not None:
            headers["Content-Type"] = "application/json"
        return await self._http.send(
            method,
            f"{self._api_url}{path}",
            headers=headers,
            body=None if body is None else compact_json_text(body).encode(),
        )


def _repository_path(full_name: str) -> str:
    owner, name = full_name.split("/", 1)
    return f"/repos/{quote(owner, safe='')}/{quote(name, safe='')}"


def _ref(branch: str) -> str:
    return quote(branch, safe="/")


def _ok(response: ProviderResponse, status: int) -> ProviderResponse:
    if response.status in {401, 403}:
        raise DmwError(
            ErrorCode.PERMISSION_DENIED,
            "DMW's GitHub App may not write to this repository.",
            details={"provider": "github", "rule": "write_permission"},
        )
    if response.status != status:
        raise provider_unavailable(PROVIDER_NAME)
    return response


def _other_release(draft: PullRequestDraft) -> DmwError:
    return DmwError(
        ErrorCode.EXPORT_TARGET_FAILED,
        f"The branch {draft.branch} in {draft.repository} already holds another release or "
        f"base than this one; DMW never moves an existing branch or pull request.",
        details={"repository": draft.repository, "branch": draft.branch},
    )


def _missing_permissions(granted: Mapping[str, str] | None) -> tuple[str, ...]:
    """The write permissions the installation lacks, as GitHub names them (`contents: write`);
    none when GitHub names no grants, so the token request decides."""
    if granted is None:
        return ()
    return tuple(
        f"{name}: {level}"
        for name, level in _WRITE_PERMISSIONS.items()
        if granted.get(name) not in {"write", "admin"}
    )


def _requested_permissions() -> tuple[str, ...]:
    return tuple(f"{name}: {level}" for name, level in _WRITE_PERMISSIONS.items())


def _lacks_permissions(full_name: str, missing: tuple[str, ...], *, exact: bool = True) -> DmwError:
    missing_names: list[JsonValue] = [*missing]
    lacked = ", ".join(missing) if exact else f"at least one of {', '.join(missing)}"
    return DmwError(
        ErrorCode.PERMISSION_DENIED,
        f"DMW's GitHub App lacks {lacked} on this repository; an owner of the repository "
        "grants it in the App's installation settings.",
        details={
            "provider": "github",
            "repository": full_name,
            "rule": "app_permission",
            "missing": missing_names,
        },
    )


def _base_refused(draft: PullRequestDraft, problem: str) -> DmwError:
    return DmwError(
        ErrorCode.EXPORT_TARGET_FAILED,
        f"{draft.repository} {problem}, so DMW opens no pull request there: import the module "
        "again from a branch.",
        details={"repository": draft.repository, "rule": "base_branch"},
    )


def _not_writable(full_name: str) -> DmwError:
    return DmwError(
        ErrorCode.PERMISSION_DENIED,
        "DMW's GitHub App is not installed on this repository with write access to contents "
        "and pull requests.",
        details={"provider": "github", "repository": full_name, "rule": "installed"},
    )
