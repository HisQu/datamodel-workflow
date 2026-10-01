from __future__ import annotations

import base64
import logging
import re
import time
from datetime import datetime, UTC
from pathlib import Path
from threading import Lock
from collections.abc import Mapping
from typing import Any, Literal
from urllib.parse import quote

from jose import jwt  # type: ignore[import-untyped]  # python-jose ships no stubs.
from pydantic import SecretStr
import requests
from pymongo.errors import PyMongoError

from .ontology_defaults import (
    ANNOTATION_GUIDELINES_PATH as ANNOTATION_GUIDELINES_PATH,
    ANNOTATION_RELEVANT_LABELS_PATH as ANNOTATION_RELEVANT_LABELS_PATH,
    ONTOLOGY_TTL_PROCESSED as ONTOLOGY_TTL_PROCESSED,
    ONTOLOGY_TTL_RAW as ONTOLOGY_TTL_RAW,
)
from .ontology_versions import (
    SCOPED_VERSION_RE as SCOPED_VERSION_RE,
    SEMVER_RE as SEMVER_RE,
    build_scoped_tag_name as build_scoped_tag_name,
    normalize_ontology_version as normalize_ontology_version,
    strip_scoped_tag_name as strip_scoped_tag_name,
)
from .runtime.snapshots import get_snapshot_source
from .datamodel_snapshots.content_cache import SnapshotIntegrityError
from .datamodel_snapshots.source import SnapshotSourceError
from .github_errors import (
    GitHubFileNotFoundError as GitHubFileNotFoundError,
    GitHubPublicationConflictError,
    MovedReleaseTagError,
)
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from .application_settings import load_github_settings
from .runtime_settings import GitHubSettings
from .ontology_file_manifest import generation_context_entry

logger = logging.getLogger(__name__)

GITHUB_API_URL = "https://api.github.com"

REPO_OWNER = "HisQu"
VERSION_FILE = "VERSION"
CHANGELOG_FILE = "CHANGELOG.md"

github_settings = load_github_settings()
ONTOLOGY_REPO_NAME = github_settings.ontology_repo_name

COMMITTER = {"name": "Datamodel-Workflow", "email": "kontakt@datamodel.hisqu.de"}

session = requests.Session()


class GitHubAppAuth:
    def __init__(
        self,
        *,
        app_id: str | None,
        installation_id: str | None,
        private_key: str | SecretStr | None,
        private_key_path: str | None,
        api_url: str = GITHUB_API_URL,
    ) -> None:
        self.app_id = app_id
        self.installation_id = installation_id
        self.private_key = (
            SecretStr(private_key) if isinstance(private_key, str) else private_key
        )
        self.private_key_path = private_key_path
        self.api_url = api_url
        self._installation_token: str | None = None
        self._installation_token_expires_at = 0.0
        self._lock = Lock()

    @classmethod
    def from_settings(cls, settings: GitHubSettings) -> GitHubAppAuth:
        return cls(
            app_id=settings.app_id,
            installation_id=settings.installation_id,
            private_key=settings.private_key,
            private_key_path=settings.private_key_path,
        )

    def is_configured(self) -> bool:
        return bool(
            self.app_id
            and self.installation_id
            and (self.private_key or self.private_key_path)
        )

    def headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.installation_token()}",
            "Accept": "application/vnd.github+json",
        }

    def installation_token(self) -> str:
        """
        Return a valid installation token for the GitHub App, fetching a new one if necessary.
        """
        now = time.time()
        cached_token = self._get_cached_installation_token(now)
        if cached_token:
            return cached_token

        # no valid token available, fetch a new one with a lock to avoid race
        with self._lock:
            now = time.time()
            cached_token = self._get_cached_installation_token(now)
            if cached_token:
                return cached_token

            if not self.installation_id:
                raise RuntimeError("GITHUB_APP_INSTALLATION_ID is not configured.")

            response = requests.post(
                f"{self.api_url}/app/installations/{self.installation_id}/access_tokens",
                headers={
                    "Authorization": f"Bearer {self._create_app_jwt()}",
                    "Accept": "application/vnd.github+json",
                },
                timeout=20,
            )
            response.raise_for_status()
            payload = response.json()
            self._installation_token = payload["token"]
            self._installation_token_expires_at = (
                datetime.strptime(payload["expires_at"], "%Y-%m-%dT%H:%M:%SZ")
                .replace(tzinfo=UTC)
                .timestamp()
                if payload.get("expires_at")
                else now + 3600
            )
            return self._installation_token

    def _get_cached_installation_token(self, now: float) -> str | None:
        # return the cached token if it is still valid and none else
        if self._installation_token and self._installation_token_expires_at - now > 60:
            return self._installation_token
        return None

    def _private_key_value(self) -> str:
        if self.private_key:
            return self.private_key.get_secret_value().replace("\\n", "\n")
        if self.private_key_path:
            return Path(self.private_key_path).read_text(encoding="utf-8")
        raise RuntimeError("GitHub App private key is not configured.")

    def _create_app_jwt(self) -> str:
        if not self.app_id:
            raise RuntimeError("GITHUB_APP_ID is not configured.")

        now = int(time.time())
        payload = {
            "iat": now - 60,
            "exp": now + 540,
            "iss": self.app_id,
        }
        encoded: str = jwt.encode(payload, self._private_key_value(), algorithm="RS256")
        return encoded


_github_auth = GitHubAppAuth.from_settings(github_settings)


def is_github_auth_configured() -> bool:
    return _github_auth.is_configured()


def get_github_write_headers() -> dict[str, str]:
    return _github_auth.headers()


def get_github_read_headers() -> dict[str, str]:
    """Use App auth first, then explicit read credentials or opt-in public access.

    Read credentials are never used by mutation helpers, even if the supplied
    token itself has broader permissions at GitHub.
    """
    if (
        github_settings.read_token or github_settings.public_reads
    ) and not is_github_auth_configured():
        headers = {"Accept": "application/vnd.github+json"}
        if github_settings.read_token:
            headers["Authorization"] = (
                f"Bearer {github_settings.read_token.get_secret_value()}"
            )
        return headers
    return get_github_write_headers()


def _read_github(
    url: str, *, params: Mapping[str, str | int] | None = None
) -> requests.Response:
    """Read mutable metadata fresh; immutable source caching belongs to SnapshotSource."""
    return session.get(
        url,
        headers=get_github_read_headers(),
        params=params,
        timeout=(5, 30),
    )


def _get_file_sha(repo_name: str, file_path: str, branch: str = "main") -> str | None:
    try:
        return read_github_file_at_ref(
            repo_name,
            file_path,
            ref_type="branch",
            ref_name=branch,
        )[2]
    except requests.HTTPError as error:
        if error.response is not None and error.response.status_code == 404:
            return None
        raise


def put_github_file(
    repo_name: str,
    file_path: str,
    content: str,
    msg: str,
    *,
    branch: str,
    sha: str | None = None,
) -> dict[str, object]:
    target_branch = str(branch or "").strip()
    if not target_branch:
        raise InvalidRequest(
            "GitHub writes require an explicit target branch.",
            code="github.write.branch_required",
        )
    response = requests.put(
        f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/contents/{file_path}",
        headers=get_github_write_headers(),
        json={
            "message": msg,
            "content": base64.b64encode(content.encode()).decode(),
            "branch": target_branch,
            **({"sha": sha} if sha else {}),
            "committer": COMMITTER,
        },
        timeout=(5, 30),
    )
    response.raise_for_status()
    invalidate_snapshot_refs(repo_name, branch=target_branch)
    payload: dict[str, object] = response.json()
    return payload


def git_request(
    repo_name: str,
    method: str,
    path: str,
    *,
    json: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Fresh Git database requests use the application's mutation credentials."""
    response = requests.request(
        method,
        f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/git/{path.lstrip('/')}",
        headers=get_github_write_headers(),
        timeout=30,
        json=json,
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise IntegrityViolation("GitHub returned a non-object response.")
    return payload


def commit_files(
    repo_name: str,
    files: Mapping[str, bytes],
    *,
    base_tree: str,
    parent_commit: str,
    message: str,
    commit_time: str | None = None,
) -> str:
    """Create one immutable commit; its branch remains unchanged until advance."""
    if not files or not base_tree or not parent_commit:
        raise InvalidRequest(
            "Git publication requires files and a pinned parent tree.",
            code="github.publication.commit_inputs_required",
        )
    entries = []
    for path, content in sorted(files.items()):
        if not path or path.startswith("/") or ".." in path.split("/"):
            raise InvalidRequest(
                f"Invalid publication path: {path}",
                code="github.publication.invalid_path",
            )
        blob = git_request(
            repo_name,
            "POST",
            "blobs",
            json={
                "content": base64.b64encode(content).decode("ascii"),
                "encoding": "base64",
            },
        )
        entries.append(
            {"path": path, "mode": "100644", "type": "blob", "sha": blob["sha"]}
        )
    tree = git_request(
        repo_name, "POST", "trees", json={"base_tree": base_tree, "tree": entries}
    )
    actor = {**COMMITTER, **({"date": commit_time} if commit_time else {})}
    commit = git_request(
        repo_name,
        "POST",
        "commits",
        json={
            "message": message,
            "tree": tree["sha"],
            "parents": [parent_commit],
            "author": actor,
            "committer": actor,
        },
    )
    return str(commit["sha"])


def advance_branch(repo_name: str, branch: str, commit: str) -> None:
    """Fast-forward only; a concurrent sibling of the pinned parent is rejected."""
    if not branch.strip():
        raise InvalidRequest(
            "GitHub writes require an explicit target branch.",
            code="github.write.branch_required",
        )
    try:
        git_request(
            repo_name,
            "PATCH",
            f"refs/heads/{quote(branch, safe='/')}",
            json={"sha": commit, "force": False},
        )
    except requests.HTTPError as error:
        if error.response is not None and error.response.status_code in (409, 422):
            raise GitHubPublicationConflictError(
                "Publication branch changed or cannot be advanced."
            ) from error
        raise
    invalidate_snapshot_refs(repo_name, branch=branch)


def list_github_release_tags(
    repo_name: str, branch_slug: str = "main"
) -> list[dict[str, str]]:
    url = f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/tags"
    tags = []
    page = 1
    while True:
        response = _read_github(
            url,
            params={"per_page": 100, "page": page},
        )
        response.raise_for_status()
        page_tags = response.json()
        if not page_tags:
            break
        tags.extend(page_tags)
        if len(page_tags) < 100:
            break
        page += 1

    prefix = f"{branch_slug}_v"
    return [
        {
            "name": f"v{strip_scoped_tag_name(tag['name'], branch_slug)}",
            "scoped_name": tag["name"],
            "commit": tag["commit"]["sha"],
        }
        for tag in tags
        if tag["name"].startswith(prefix)
    ]


def _get_file_from_branch(
    repo_name: str, file_path: str, branch: str = "main"
) -> tuple[str, str]:
    content, _, blob_sha = read_github_file_at_ref(
        repo_name,
        file_path,
        ref_type="branch",
        ref_name=branch,
    )
    return content, blob_sha


def _get_file_from_tag(repo_name: str, file_path: str, tag: str) -> tuple[str, str]:
    try:
        content, _, blob_sha = read_github_file_at_ref(
            repo_name,
            file_path,
            ref_type="tag",
            ref_name=tag,
        )
    except requests.HTTPError as error:
        if error.response is not None and error.response.status_code == 404:
            raise GitHubFileNotFoundError(
                "Requested file is unavailable at this release.",
                response=error.response,
            ) from error
        raise
    return content, blob_sha


def read_github_file_at_ref(
    repo_name: str,
    file_path: str,
    *,
    ref_type: Literal["branch", "tag", "commit"],
    ref_name: str,
) -> tuple[str, str, str]:
    if ref_type not in {"branch", "tag", "commit"}:
        raise InvalidRequest(
            f"Unsupported GitHub ref type: {ref_type}",
            code="github.ref.unsupported_type",
        )

    try:
        resolved = get_snapshot_source().resolve_file(
            f"{REPO_OWNER}/{repo_name}",
            ref_type,
            ref_name,
            file_path,
        )
        if resolved.ref_moved:
            raise MovedReleaseTagError(
                f"Release tag moved: {ref_name}; select its recorded commit."
            )
        source = resolved.source
        if source.expected_blob_sha is None:
            raise SnapshotIntegrityError(
                "Verified source is missing its Git blob hash."
            )
        return (
            source.content.decode("utf-8"),
            source.commit_sha,
            source.expected_blob_sha,
        )
    except MovedReleaseTagError:
        raise
    except (SnapshotSourceError, SnapshotIntegrityError) as error:
        raise requests.RequestException(str(error)) from error


def invalidate_snapshot_refs(
    repo_name: str,
    *,
    tag_name: str | None = None,
    branch: str = "main",
) -> None:
    """Invalidate mutable snapshot refs after writes; file blobs stay content-addressed."""
    try:
        source = get_snapshot_source()
        source.invalidate(
            f"{REPO_OWNER}/{repo_name}", ref_type="branch", ref_name=branch
        )
        if tag_name:
            source.invalidate(
                f"{REPO_OWNER}/{repo_name}", ref_type="tag", ref_name=tag_name
            )
    except (SnapshotSourceError, SnapshotIntegrityError, PyMongoError) as error:
        logger.warning("Could not invalidate cache (%s)", type(error).__name__)


def get_head_commit_sha(repo_name: str, branch: str = "main") -> str:
    return (
        get_snapshot_source()
        .resolve_ref(
            f"{REPO_OWNER}/{repo_name}",
            "branch",
            branch,
        )
        .commit_sha
    )


def get_tag_ref(repo_name: str, tag_name: str) -> dict[str, Any] | None:
    """Read the exact tag object without peeling annotated tags."""
    try:
        return git_request(repo_name, "GET", f"ref/tags/{quote(tag_name, safe='')}")
    except requests.HTTPError as error:
        if error.response is not None and error.response.status_code == 404:
            return None
        raise


def get_tag_ref_sha(repo_name: str, tag_name: str) -> str | None:
    value = get_tag_ref(repo_name, tag_name)
    return str(value["object"]["sha"]) if value is not None else None


def create_branch_ref(
    repo_name: str, branch_name: str, source_branch: str = "main"
) -> str:
    """Create a new branch pointing to the head commit of the source branch,
    and return the commit SHA.
    """
    # Establish mutation authority before resolving or caching the source ref.
    get_github_write_headers()
    commit_sha = get_head_commit_sha(repo_name, source_branch)
    create_branch_at_commit(repo_name, branch_name, commit_sha)
    return commit_sha


def create_branch_at_commit(repo_name: str, branch_name: str, commit_sha: str) -> None:
    """Create a branch from the exact base used to prepare its release."""
    git_request(
        repo_name,
        "POST",
        "refs",
        json={"ref": f"refs/heads/{branch_name}", "sha": commit_sha},
    )
    invalidate_snapshot_refs(repo_name, branch=branch_name)


def delete_branch_ref(repo_name: str, branch_name: str) -> None:
    requests.delete(
        f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/git/refs/heads/{branch_name}",
        headers=get_github_write_headers(),
    ).raise_for_status()
    invalidate_snapshot_refs(repo_name, branch=branch_name)


def create_tag_ref(repo_name: str, tag_name: str, commit_sha: str) -> None:
    try:
        git_request(
            repo_name,
            "POST",
            "refs",
            json={"ref": f"refs/tags/{tag_name}", "sha": commit_sha},
        )
    except requests.HTTPError as error:
        if error.response is None or error.response.status_code != 422:
            raise
        existing = get_tag_ref_sha(repo_name, tag_name)
        if existing != commit_sha:
            if existing is None:
                raise
            raise GitHubPublicationConflictError(
                "Release tag already points to another object."
            ) from error
    invalidate_snapshot_refs(repo_name, tag_name=tag_name)


def delete_tag_ref(repo_name: str, tag_name: str) -> None:
    requests.delete(
        f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/git/refs/tags/{tag_name}",
        headers=get_github_write_headers(),
    ).raise_for_status()
    invalidate_snapshot_refs(repo_name, tag_name=tag_name)


def get_processed_ontology_content(
    ontology_version: str,
    *,
    branch_slug: str = "main",
    repo_name: str = ONTOLOGY_REPO_NAME,
    processed_path: str | None = None,
) -> str:
    processed_path = processed_path or generation_context_entry().processed_path
    tag_to_fetch = build_scoped_tag_name(branch_slug, ontology_version)
    fetched_content, _ = _get_file_from_tag(repo_name, processed_path, tag_to_fetch)
    return fetched_content or ""


_CHANGELOG_HEADER_RE = re.compile(
    r"^##\s+(?P<version>\d+\.\d+\.\d+)\s+\(\d{4}-\d{2}-\d{2}\)\s*$",
    re.MULTILINE,
)


def extract_changelog_entry(changelog_content: str, version: str) -> str:
    """Return the changelog entry body for a given version.

    The changelog is expected to contain entries with headers like:
    `## 1.13.3 (2026-04-02)`

    The returned entry includes everything below that header until the next header.
    Leading/trailing blank lines are trimmed.
    """

    normalized_version = version
    if "_v" in normalized_version:
        normalized_version = normalized_version.rsplit("_v", 1)[1]
    normalized_version = (
        normalized_version[1:]
        if normalized_version.startswith("v")
        else normalized_version
    )
    if not changelog_content.strip() or not normalized_version:
        return ""

    matches = list(_CHANGELOG_HEADER_RE.finditer(changelog_content))
    for idx, match in enumerate(matches):
        if match.group("version") != normalized_version:
            continue

        start = match.end()
        end = (
            matches[idx + 1].start()
            if idx + 1 < len(matches)
            else len(changelog_content)
        )
        return changelog_content[start:end].strip("\n").strip()

    return ""


def get_changelog_entry_for_tag(repo_name: str, tag: str) -> str:
    """Fetch CHANGELOG.md for a tag and return the entry body for that version."""

    tag_to_fetch = tag
    try:
        changelog_content, _ = _get_file_from_tag(
            repo_name, CHANGELOG_FILE, tag_to_fetch
        )
    except requests.RequestException:
        return ""

    return extract_changelog_entry(changelog_content or "", tag_to_fetch)


def _get_processed_ontology_content(
    ontology_version: str,
    *,
    branch_slug: str = "main",
    repo_name: str = ONTOLOGY_REPO_NAME,
    processed_path: str | None = None,
) -> str:
    # Backward-compatible helper name for existing callsites.
    return get_processed_ontology_content(
        ontology_version,
        branch_slug=branch_slug,
        repo_name=repo_name,
        processed_path=processed_path,
    )
