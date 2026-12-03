"""Spec: V14, ADR-0037 D8 and Johannes's decision of 28 Oct, evening ("a draft PR on
HisQu/hisqu.github.io"): a confirmed release is written as DMW's GitHub App, with an
installation token for exactly the one repository and only contents and pull requests write,
to a new branch with one commit, and opened as a draft pull request. Nothing is merged, no
existing branch is moved, and running the write again finds the same pull request. GitHub is
an in-memory fake here; all names are fictional."""

from __future__ import annotations

import base64
import hashlib
import json
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Final

import pytest
from pydantic import SecretStr

from dmw.accounts import FileToWrite, GitHubRepositoryWriter, PullRequestDraft
from dmw.accounts.external_connections.github.adapter import locate_repository
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.provider_http import ProviderResponse

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

API: Final = "https://api.github.invalid"
WEB: Final = "https://github.invalid"
REPOSITORY: Final = "fictional-org/site"
APP_JWT: Final = "app-jwt-fictional"
TOKEN: Final = "installation-token-fictional"  # noqa: S105 - fictional
BASE_COMMIT: Final = "b" * 40
BASE_TREE: Final = "t" * 40
NOT_GRANTED: Final = "The permissions requested are not granted to this installation."


@dataclass(frozen=True, slots=True)
class _Body:
    """A request's JSON body, read as the fake needs it."""

    value: dict[str, JsonValue]

    def text(self, key: str) -> str:
        found = self.value[key]
        assert isinstance(found, str)
        return found

    def texts(self, key: str) -> tuple[str, ...]:
        found = self.value[key]
        assert isinstance(found, list)
        return tuple(entry for entry in found if isinstance(entry, str))

    def objects(self, key: str) -> list[_Body]:
        found = self.value[key]
        assert isinstance(found, list)
        return [_Body(entry) for entry in found if isinstance(entry, dict)]


def _body(raw: bytes | None) -> _Body:
    parsed: JsonValue = json.loads(raw) if raw else {}
    assert isinstance(parsed, dict)
    return _Body(parsed)


@dataclass
class FakeGitHub:
    """The REST endpoints the writer uses, with GitHub's answers."""

    installed: bool = True
    token_refusal: str | None = None
    """GitHub's message when it refuses the scoped token (422)."""
    rewrite_after_opening: bool = False
    """Someone rewrites `main` right after a pull request opens."""
    permissions: dict[str, str] = field(
        default_factory=lambda: {"contents": "write", "pull_requests": "write", "metadata": "read"}
    )
    refs: dict[str, str] = field(default_factory=lambda: {"main": BASE_COMMIT})
    commits: dict[str, tuple[str, tuple[str, ...]]] = field(
        default_factory=lambda: {BASE_COMMIT: (BASE_TREE, ())}
    )
    """Each commit's tree and parents."""
    blobs: dict[str, bytes] = field(default_factory=dict)
    trees: dict[str, dict[str, str]] = field(default_factory=dict)
    pulls: list[dict[str, JsonValue]] = field(default_factory=list)
    token_requests: list[dict[str, JsonValue]] = field(default_factory=list)
    calls: list[tuple[str, str, str]] = field(default_factory=list)

    async def send(  # noqa: PLR0911, PLR0912 - one fake endpoint per branch
        self, method: str, url: str, *, headers: Mapping[str, str], body: bytes | None = None
    ) -> ProviderResponse:
        path = url.removeprefix(API)
        bearer = headers["Authorization"].removeprefix("Bearer ")
        self.calls.append((method, path.split("?")[0], bearer))
        sent = _body(body)
        repo = f"/repos/{REPOSITORY}"
        if path == f"{repo}/installation":
            installation = {"id": 7001, "permissions": self.permissions}
            return _answer(200, installation) if self.installed else _answer(404, {})
        if path == "/app/installations/7001/access_tokens":
            self.token_requests.append(sent.value)
            if self.token_refusal is not None:
                return _answer(422, {"message": self.token_refusal})
            return _answer(201, {"token": TOKEN})
        if bearer != TOKEN:
            return _answer(401, {})
        if method == "DELETE" and path == "/installation/token":
            return _answer(204, {})
        if path.startswith(f"{repo}/pulls?"):
            head = path.split("head=", 1)[1].split(":", 1)[1].replace("%2F", "/")
            return _answer(200, [pull for pull in self.pulls if pull["branch"] == head])
        if path.startswith(f"{repo}/git/ref/heads/"):
            sha = self.refs.get(path.removeprefix(f"{repo}/git/ref/heads/"))
            return _answer(200, {"object": {"sha": sha}}) if sha else _answer(404, {})
        if path.startswith(f"{repo}/compare/"):
            base, head = path.removeprefix(f"{repo}/compare/").split("...")
            if base not in self.commits:
                return _answer(404, {})
            return _answer(200, {"status": self._compared(base, head)})
        if path.startswith(f"{repo}/git/commits/"):
            sha = path.removeprefix(f"{repo}/git/commits/")
            tree, parents = self.commits[sha]
            return _answer(
                200,
                {"sha": sha, "tree": {"sha": tree}, "parents": [{"sha": p} for p in parents]},
            )
        if path == f"{repo}/git/blobs":
            content = base64.b64decode(sent.text("content"))
            sha = _object_name(content)
            self.blobs[sha] = content
            return _answer(201, {"sha": sha})
        if path == f"{repo}/git/trees":
            entries = {entry.text("path"): entry.text("sha") for entry in sent.objects("tree")}
            sha = _object_name(
                compact_json_text([sent.text("base_tree"), sorted(entries.items())]).encode()
            )
            self.trees[sha] = entries
            return _answer(201, {"sha": sha})
        if path == f"{repo}/git/commits":
            sha = _object_name(compact_json_text(sent.value, sort_keys=True).encode())
            self.commits[sha] = (sent.text("tree"), sent.texts("parents"))
            return _answer(201, {"sha": sha})
        if path == f"{repo}/git/refs":
            self.refs[sent.text("ref").removeprefix("refs/heads/")] = sent.text("sha")
            return _answer(201, {"ref": sent.text("ref")})
        if method == "POST" and path == f"{repo}/pulls":
            number = len(self.pulls) + 1
            self.pulls.append(
                {
                    "number": number,
                    "html_url": f"https://github.invalid/{REPOSITORY}/pull/{number}",
                    "head": {"sha": self.refs[sent.text("head")]},
                    "branch": sent.text("head"),
                    "draft": sent.value["draft"],
                    "base": {"ref": sent.text("base")},
                    "title": sent.text("title"),
                    "body": sent.text("body"),
                }
            )
            if self.rewrite_after_opening:
                self.commits["e" * 40] = ("w" * 40, ())
                self.refs["main"] = "e" * 40
            return _answer(201, self.pulls[-1])
        if method == "PATCH" and path.startswith(f"{repo}/pulls/"):
            pull = self.pulls[int(path.removeprefix(f"{repo}/pulls/")) - 1]
            pull.update(sent.value)
            return _answer(200, pull)
        return _answer(404, {})

    def _compared(self, base: str, head: str) -> str:
        """GitHub's comparison status of `head` against `base`."""
        pending, seen = [head], set()
        while pending:
            sha = pending.pop()
            if sha == base:
                return "identical" if sha == head else "ahead"
            if sha not in seen:
                seen.add(sha)
                pending.extend(self.commits[sha][1])
        return "diverged"


def _object_name(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()[:40]


def _answer(status: int, value: object) -> ProviderResponse:
    return ProviderResponse(status=status, body=compact_json_text(value).encode())


def _writer(github: FakeGitHub) -> GitHubRepositoryWriter:
    return GitHubRepositoryWriter(
        api_url=API,
        http=github,
        app_jwt=lambda: SecretStr(APP_JWT),
        locate=lambda remote: locate_repository(WEB, remote),
    )


def _draft(content: bytes = b"@prefix ex: <https://example.invalid/> .\n") -> PullRequestDraft:
    return PullRequestDraft(
        repository=REPOSITORY,
        base_branch="main",
        branch="dmw-release/onto-2.1.0",
        files=(
            FileToWrite("public/onto.ttl", content),
            FileToWrite("public/onto/index.html", b"<html/>"),
        ),
        commit_message="Release Fictional ontology 2.1.0",
        title="Release Fictional ontology 2.1.0",
        body="Made by DMW.",
    )


@pytest.mark.asyncio
async def test_a_release_is_one_commit_on_a_new_branch_and_a_draft_pull_request() -> None:
    github = FakeGitHub()

    opened = await _writer(github).open_draft_pull_request(_draft())

    assert github.token_requests == [
        {"repositories": ["site"], "permissions": {"contents": "write", "pull_requests": "write"}}
    ]
    assert opened.number == 1
    assert not opened.already_open
    assert github.pulls[0]["draft"] is True
    assert github.pulls[0]["base"] == {"ref": "main"}
    assert github.refs["main"] == BASE_COMMIT, "the base branch never moves"
    tree_sha, parents = github.commits[github.refs["dmw-release/onto-2.1.0"]]
    assert parents == (BASE_COMMIT,)
    assert {path: github.blobs[sha] for path, sha in github.trees[tree_sha].items()} == {
        "public/onto.ttl": b"@prefix ex: <https://example.invalid/> .\n",
        "public/onto/index.html": b"<html/>",
    }
    assert ("DELETE", "/installation/token", TOKEN) in github.calls


@pytest.mark.asyncio
async def test_running_the_write_again_finds_the_same_pull_request() -> None:
    github = FakeGitHub()
    first = await _writer(github).open_draft_pull_request(_draft())

    again = await _writer(github).open_draft_pull_request(_draft())

    assert again.number == first.number
    assert again.already_open
    assert len(github.pulls) == 1


@pytest.mark.asyncio
async def test_a_changed_release_never_passes_for_the_open_pull_request() -> None:
    # BA16-02: the same version and branch, other bytes, while the first pull request is open.
    github = FakeGitHub()
    first = await _writer(github).open_draft_pull_request(_draft())

    with pytest.raises(DmwError) as refused:
        await _writer(github).open_draft_pull_request(_draft(b"something else\n"))

    assert refused.value.code is ErrorCode.EXPORT_TARGET_FAILED
    assert [pull["number"] for pull in github.pulls] == [first.number]
    assert github.refs["dmw-release/onto-2.1.0"] == first.commit


@pytest.mark.asyncio
async def test_an_open_pull_request_on_another_base_is_not_this_release() -> None:
    github = FakeGitHub()
    await _writer(github).open_draft_pull_request(_draft())
    github.refs["release"] = BASE_COMMIT

    with pytest.raises(DmwError) as refused:
        await _writer(github).open_draft_pull_request(replace(_draft(), base_branch="release"))

    assert refused.value.code is ErrorCode.EXPORT_TARGET_FAILED


@pytest.mark.asyncio
async def test_the_same_release_is_found_again_after_its_base_moved_on() -> None:
    github = FakeGitHub()
    first = await _writer(github).open_draft_pull_request(_draft())
    github.commits["c" * 40] = ("u" * 40, (BASE_COMMIT,))
    github.refs["main"] = "c" * 40

    again = await _writer(github).open_draft_pull_request(_draft())
    github.pulls.clear()
    reopened = await _writer(github).open_draft_pull_request(_draft())

    assert (again.already_open, again.commit) == (True, first.commit)
    assert (reopened.already_open, reopened.commit) == (False, first.commit)


@pytest.mark.asyncio
async def test_a_branch_that_holds_other_files_is_never_moved() -> None:
    github = FakeGitHub()
    await _writer(github).open_draft_pull_request(_draft())
    github.pulls.clear()
    branch_head = github.refs["dmw-release/onto-2.1.0"]

    with pytest.raises(DmwError) as refused:
        await _writer(github).open_draft_pull_request(_draft(b"something else\n"))

    assert refused.value.code is ErrorCode.EXPORT_TARGET_FAILED
    assert github.refs["dmw-release/onto-2.1.0"] == branch_head
    assert not github.pulls


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "github",
    [FakeGitHub(installed=False), FakeGitHub(token_refusal=NOT_GRANTED)],
    ids=["not installed", "no write permission"],
)
async def test_without_the_apps_write_access_nothing_is_written(github: FakeGitHub) -> None:
    with pytest.raises(DmwError) as refused:
        await _writer(github).open_draft_pull_request(_draft())

    assert refused.value.code is ErrorCode.PERMISSION_DENIED
    assert not github.blobs
    assert not github.pulls


@pytest.mark.asyncio
async def test_a_missing_app_permission_is_named_and_nothing_is_asked_or_written() -> None:
    # The App may be installed on the repository with read access only (3 Dec, the
    # ontology draft pull request): the refusal names what the installation lacks.
    github = FakeGitHub(permissions={"contents": "read", "pull_requests": "write"})

    with pytest.raises(DmwError) as refused:
        await _writer(github).open_draft_pull_request(_draft())

    assert refused.value.code is ErrorCode.PERMISSION_DENIED
    assert refused.value.details["rule"] == "app_permission"
    assert refused.value.details["missing"] == ["contents: write"]
    assert not github.token_requests
    assert not github.blobs


@pytest.mark.asyncio
async def test_a_token_github_refuses_for_its_permissions_names_them() -> None:
    # GitHub may name no grants on the installation and refuse the scoped token instead.
    github = FakeGitHub(token_refusal=NOT_GRANTED)

    with pytest.raises(DmwError) as refused:
        await _writer(github).open_draft_pull_request(_draft())

    assert refused.value.details["rule"] == "app_permission"
    assert refused.value.details["missing"] == ["contents: write", "pull_requests: write"]


@pytest.mark.asyncio
async def test_a_token_refused_for_another_reason_gives_githubs_own_message() -> None:
    github = FakeGitHub(token_refusal="Validation Failed: fictional reason")  # noqa: S106

    with pytest.raises(DmwError) as refused:
        await _writer(github).open_draft_pull_request(_draft())

    assert refused.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE
    assert refused.value.details["provider_message"] == "Validation Failed: fictional reason"
    assert "missing" not in refused.value.details
    assert not github.blobs


@pytest.mark.asyncio
async def test_a_change_made_on_one_commit_is_cut_from_that_commit_not_the_moved_head() -> None:
    github = FakeGitHub()
    moved = "c" * 40
    github.commits[moved] = ("u" * 40, (BASE_COMMIT,))
    github.refs["main"] = moved

    opened = await _writer(github).open_draft_pull_request(
        replace(_draft(), base_commit=BASE_COMMIT)
    )

    tree_sha, parents = github.commits[opened.commit]
    assert parents == (BASE_COMMIT,)
    assert github.refs["main"] == moved, "the base branch never moves"
    assert set(github.trees[tree_sha]) == {"public/onto.ttl", "public/onto/index.html"}
    assert github.pulls[0]["base"] == {"ref": "main"}


@pytest.mark.asyncio
@pytest.mark.parametrize("base_branch", ["main", "v1"], ids=["rewritten branch", "tag"])
async def test_a_base_commit_the_base_branch_does_not_hold_is_refused(base_branch: str) -> None:
    # The followed branch was rewritten past the imported commit, or the pins follow a tag:
    # a pull request from that commit would carry changes the branch no longer has.
    github = FakeGitHub()
    rewritten = "d" * 40
    github.commits[rewritten] = ("u" * 40, ())
    github.refs["main"] = rewritten

    with pytest.raises(DmwError) as refused:
        await _writer(github).open_draft_pull_request(
            replace(_draft(), base_branch=base_branch, base_commit=BASE_COMMIT)
        )

    assert refused.value.code is ErrorCode.EXPORT_TARGET_FAILED
    assert refused.value.details["rule"] == "base_branch"
    assert not github.blobs
    assert not github.pulls


@pytest.mark.asyncio
@pytest.mark.parametrize("with_pull_request", [True, False], ids=["open", "branch only"])
async def test_a_branch_rebased_onto_another_commit_is_not_this_proposal(
    *, with_pull_request: bool
) -> None:
    # Someone rebased DMW's branch onto the moved head, keeping its files.
    github = FakeGitHub()
    moved = "c" * 40
    github.commits[moved] = ("u" * 40, (BASE_COMMIT,))
    github.refs["main"] = moved
    rebased = await _writer(github).open_draft_pull_request(_draft())
    if not with_pull_request:
        github.pulls.clear()

    with pytest.raises(DmwError) as refused:
        await _writer(github).open_draft_pull_request(replace(_draft(), base_commit=BASE_COMMIT))

    assert refused.value.code is ErrorCode.EXPORT_TARGET_FAILED
    assert github.refs["dmw-release/onto-2.1.0"] == rebased.commit


@pytest.mark.asyncio
async def test_a_git_address_names_the_repository_on_the_apps_host_only() -> None:
    github = FakeGitHub()

    opened = await _writer(github).open_draft_pull_request(
        replace(_draft(), repository=f"{WEB}/{REPOSITORY}.git")
    )
    with pytest.raises(DmwError) as refused:
        await _writer(FakeGitHub()).open_draft_pull_request(
            replace(_draft(), repository=f"https://github.com/{REPOSITORY}")
        )

    assert opened.number == 1
    assert refused.value.code is ErrorCode.INVALID_VALUE


@pytest.mark.asyncio
async def test_a_draft_found_again_carries_the_text_of_this_run() -> None:
    github = FakeGitHub()
    await _writer(github).open_draft_pull_request(_draft())

    again = await _writer(github).open_draft_pull_request(replace(_draft(), body="Moved since."))

    assert again.already_open
    assert github.pulls[0]["body"] == "Moved since."


@pytest.mark.asyncio
async def test_a_base_rewritten_while_the_draft_opens_marks_the_draft() -> None:
    github = FakeGitHub(rewrite_after_opening=True)

    opened = await _writer(github).open_draft_pull_request(
        replace(_draft(), base_commit=BASE_COMMIT)
    )

    assert opened.base_rewritten
    assert str(github.pulls[0]["title"]).startswith("[Base rewritten] ")
    assert BASE_COMMIT[:12] in str(github.pulls[0]["body"])


@pytest.mark.asyncio
async def test_a_base_commit_github_no_longer_knows_is_refused_as_rewritten() -> None:
    github = FakeGitHub()

    with pytest.raises(DmwError) as refused:
        await _writer(github).open_draft_pull_request(replace(_draft(), base_commit="f" * 40))

    assert refused.value.details["rule"] == "base_branch"
    assert not github.blobs
