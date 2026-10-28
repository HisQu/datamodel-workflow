"""Writing to one repository as DMW's GitHub App: a new branch with files, and a draft pull
request from it (V14; ADR-0035 amendment D10, ADR-0037 D8; built provisionally, awaiting
acceptance).

The installation executes a release a person authorised in DMW (ADR-0037 D8), so no person's
GitHub token is used: an installation token is minted for exactly the one named repository
with `contents: write` and `pull_requests: write`, used for this write and revoked after it.
Nothing is merged, nothing is force-pushed, and an existing branch is never moved. The write
is idempotent by its branch: a pull request already open from it is returned as it is, and a
branch that holds exactly these files on the same base gets its pull request opened.

Endpoints follow GitHub's REST API, version 2022-11-28 (Git database and pulls).
"""

from __future__ import annotations

import base64
from contextlib import suppress
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Protocol, final
from urllib.parse import quote

from pydantic import BaseModel, ConfigDict, RootModel, SecretStr

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.provider_http import provider_unavailable

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from dmw.kernel.provider_http import ProviderResponse

PROVIDER_NAME: Final = "GitHub"
_API_VERSION: Final = "2022-11-28"
_WRITE_PERMISSIONS: Final = {"contents": "write", "pull_requests": "write"}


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
    """`owner/name`."""
    base_branch: str
    branch: str
    """A new branch; never one that holds other files."""
    files: tuple[FileToWrite, ...]
    commit_message: str
    title: str
    body: str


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


class _Pull(_Model):
    number: int
    html_url: str
    head: _Sha


class _Pulls(RootModel[list[_Pull]]):
    model_config = ConfigDict(frozen=True)


@final
class GitHubRepositoryWriter:
    __slots__ = ("_api_url", "_http", "_jwt")

    def __init__(self, *, api_url: str, http: HttpSender, app_jwt: Callable[[], SecretStr]) -> None:
        self._api_url = api_url
        self._http = http
        self._jwt = app_jwt

    async def open_draft_pull_request(self, draft: PullRequestDraft) -> OpenedPullRequest:
        """`PERMISSION_DENIED` if the App is not installed on the repository or lacks write
        access; `EXPORT_TARGET_FAILED` if the branch holds something else;
        `DEPENDENCY_UNAVAILABLE` if GitHub does not answer as expected."""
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
        owner = draft.repository.split("/", 1)[0]
        pulls = await self._api(
            "GET",
            f"{repository}/pulls?state=open&head={quote(owner)}:{quote(draft.branch, safe='')}",
            bearer=token,
        )
        open_pulls = _ok(pulls, 200).parsed(_Pulls, provider=PROVIDER_NAME).root
        if open_pulls:
            found = open_pulls[0]
            return OpenedPullRequest(
                found.number, found.html_url, draft.branch, found.head.sha, already_open=True
            )
        base = (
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
        existing = await self._api(
            "GET", f"{repository}/git/ref/heads/{_ref(draft.branch)}", bearer=token
        )
        if existing.status == 200:
            head = existing.parsed(_Ref, provider=PROVIDER_NAME).object.sha
            if (await self._commit(repository, head, token)).tree.sha != tree:
                raise DmwError(
                    ErrorCode.EXPORT_TARGET_FAILED,
                    f"The branch {draft.branch} already exists in {draft.repository} with other "
                    "files; DMW never moves an existing branch.",
                    details={"repository": draft.repository, "branch": draft.branch},
                )
        elif existing.status == 404:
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

    async def _installation_token(self, full_name: str, repository: str) -> SecretStr:
        found = await self._api("GET", f"{repository}/installation", bearer=self._jwt())
        if found.status == 404:
            raise _not_writable(full_name)
        installation = _ok(found, 200).parsed(_Installation, provider=PROVIDER_NAME)
        response = await self._api(
            "POST",
            f"/app/installations/{installation.id}/access_tokens",
            bearer=self._jwt(),
            body={"repositories": [full_name.split("/", 1)[1]], "permissions": _WRITE_PERMISSIONS},
        )
        if response.status in {403, 404, 422}:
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
            "User-Agent": "DMW",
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


def _not_writable(full_name: str) -> DmwError:
    return DmwError(
        ErrorCode.PERMISSION_DENIED,
        "DMW's GitHub App is not installed on this repository with write access to contents "
        "and pull requests.",
        details={"provider": "github", "repository": full_name, "rule": "installed"},
    )
