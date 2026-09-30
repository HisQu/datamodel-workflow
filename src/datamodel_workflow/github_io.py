from __future__ import annotations

import base64
from collections.abc import Mapping
import logging
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Literal, Optional
from urllib.parse import quote

from jose import jwt
import requests
import requests_cache

from .ontology_file_manifest import generation_context_entry

logger = logging.getLogger(__name__)

GITHUB_API_URL = "https://api.github.com"


class GitHubFileNotFoundError(requests.RequestException):
    """Raised when a requested file does not exist at a GitHub tag."""


class GitHubPublicationConflictError(requests.RequestException):
    """Publication would overwrite a changed branch or an existing release."""



REPO_OWNER = "HisQu"
VERSION_FILE = "VERSION"
CHANGELOG_FILE = "CHANGELOG.md"

ONTOLOGY_REPO_NAME = os.getenv("GITHUB_ONTOLOGY_REPO_NAME", "Ontology-Development")
ANNOTATION_GUIDELINES_PATH = "files/guidelines/rg_annotation_guidelines.md"
ANNOTATION_RELEVANT_LABELS_PATH = "files/guidelines/relevant-labels.md"

COMMITTER = {"name": "Datamodel-Workflow", "email": "kontakt@datamodel.hisqu.de"}
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
SCOPED_VERSION_RE = re.compile(
    r"^(?P<branch>[a-z0-9][a-z0-9_-]*)_v(?P<version>\d+\.\d+\.\d+)$"
)

CACHE_PATH = os.getenv("GITHUB_CACHE_PATH", "/tmp/github_cache.sqlite")
session = requests_cache.CachedSession(
    CACHE_PATH,
    expire_after=1800,
    allowable_methods=("GET",),
    allowable_codes=(200, 203, 300, 301, 308),
    stale_if_error=True,
)


class GitHubAppAuth:
    def __init__(
        self,
        *,
        app_id: str | None,
        installation_id: str | None,
        private_key: str | None,
        private_key_path: str | None,
        api_url: str = GITHUB_API_URL,
    ) -> None:
        self.app_id = app_id
        self.installation_id = installation_id
        self.private_key = private_key
        self.private_key_path = private_key_path
        self.api_url = api_url
        self._installation_token: str | None = None
        self._installation_token_expires_at = 0.0
        self._lock = Lock()

    @classmethod
    def from_env(cls) -> GitHubAppAuth:
        return cls(
            app_id=os.getenv("GITHUB_APP_ID"),
            installation_id=os.getenv("GITHUB_APP_INSTALLATION_ID"),
            private_key=os.getenv("GITHUB_APP_PRIVATE_KEY"),
            private_key_path=os.getenv("GITHUB_APP_PRIVATE_KEY_PATH"),
        )

    def is_configured(self) -> bool:
        return bool(
            self.app_id
            and self.installation_id
            and (self.private_key or self.private_key_path)
        )

    def headers(self) -> dict:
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
                .replace(tzinfo=timezone.utc)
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
            return self.private_key.replace("\\n", "\n")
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
        return jwt.encode(payload, self._private_key_value(), algorithm="RS256")


_github_auth = GitHubAppAuth.from_env()


def is_github_auth_configured() -> bool:
    return _github_auth.is_configured()


def _get_github_headers() -> dict:
    return _github_auth.headers()


def _get_file_sha(repo_name: str, file_path: str, branch: str = "main") -> str | None:
    response = session.get(
        f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/contents/{file_path}?ref={branch}",
        headers=_get_github_headers(),
        expire_after=60,
    )
    if response.status_code == 404:
        logger.debug("File %s does not exist in %s", file_path, branch)
        return None
    response.raise_for_status()
    return response.json()["sha"]


def _put_github_file(
    repo_name: str,
    file_path: str,
    content: str,
    msg: str,
    *,
    branch: str,
    sha: str | None = None,
):
    target_branch = str(branch or "").strip()
    if not target_branch:
        raise ValueError("GitHub writes require an explicit target branch.")
    requests.put(
        f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/contents/{file_path}",
        headers=_get_github_headers(),
        json={
            "message": msg,
            "content": base64.b64encode(content.encode()).decode(),
            "branch": target_branch,
            **({"sha": sha} if sha else {}),
            "committer": COMMITTER,
        },
    ).raise_for_status()


def _git_request(repo_name: str, method: str, path: str, **kwargs) -> dict:
    response = requests.request(
        method,
        f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/git/{path}",
        headers=_get_github_headers(),
        timeout=30,
        **kwargs,
    )
    response.raise_for_status()
    return response.json()


def commit_github_files(
    repo_name: str,
    files: Mapping[str, str],
    message: str,
    *,
    branch: str,
    expected_head: str,
) -> str:
    """Publish one complete file set without overwriting concurrent commits."""
    if not branch.strip() or not expected_head or not files:
        raise ValueError("Batch publication requires a branch, base commit, and files.")
    for path in files:
        if not path or path.startswith("/") or ".." in path.split("/"):
            raise ValueError(f"Invalid publication path: {path}")
    parent = _git_request(repo_name, "GET", f"commits/{expected_head}")
    entries = []
    for path, content in sorted(files.items()):
        blob = _git_request(repo_name, "POST", "blobs", json={
            "content": base64.b64encode(content.encode("utf-8")).decode("ascii"),
            "encoding": "base64",
        })
        entries.append({"path": path, "mode": "100644", "type": "blob", "sha": blob["sha"]})
    tree = _git_request(repo_name, "POST", "trees", json={
        "base_tree": parent["tree"]["sha"], "tree": entries,
    })
    commit = _git_request(repo_name, "POST", "commits", json={
        "message": message, "tree": tree["sha"], "parents": [expected_head],
        "committer": COMMITTER,
    })["sha"]
    if get_head_commit_sha(repo_name, branch, fresh=True) != expected_head:
        raise GitHubPublicationConflictError("Ontology branch changed; reload before publishing.")
    try:
        # A concurrent child of expected_head is not an ancestor of this commit,
        # so GitHub rejects it even if it arrives after the fresh head check.
        _git_request(repo_name, "PATCH", f"refs/heads/{quote(branch, safe='/')}",
                     json={"sha": commit, "force": False})
    except requests.HTTPError as exc:
        if exc.response is not None and exc.response.status_code in (409, 422):
            raise GitHubPublicationConflictError(
                "Ontology branch changed or cannot be advanced; reload before publishing."
            ) from exc
        raise
    _invalidate_cache_urls(repo_name, list(files), branch=branch)
    return commit


def normalize_ontology_version(branch_slug: str, version: str) -> str:
    """Return a bare SemVer and reject tags scoped to another branch."""
    normalized_branch = (branch_slug or "main").strip().lower()
    raw_version = str(version or "").strip()
    scoped_match = SCOPED_VERSION_RE.fullmatch(raw_version)
    if scoped_match:
        scoped_branch = scoped_match.group("branch")
        if scoped_branch != normalized_branch:
            raise ValueError(
                f"Ontology version {version!r} belongs to branch "
                f"{scoped_branch!r}, not {normalized_branch!r}."
            )
        return scoped_match.group("version")
    normalized_version = raw_version.removeprefix("v")
    if not SEMVER_RE.fullmatch(normalized_version):
        raise ValueError(f"Invalid semantic version: {version}")
    return normalized_version


def build_scoped_tag_name(branch_slug: str, version: str) -> str:
    """
    For a given branch slug and version,
    build a tag name in the format {branch_slug}_v{version}.
    """
    normalized_branch = (branch_slug or "main").strip().lower()
    normalized_version = normalize_ontology_version(normalized_branch, version)
    return f"{normalized_branch}_v{normalized_version}"


def strip_scoped_tag_name(tag_name: str, branch_slug: str) -> str:
    prefix = f"{branch_slug}_v"
    if not tag_name.startswith(prefix):
        raise ValueError(f"Tag '{tag_name}' does not belong to branch '{branch_slug}'.")
    return tag_name[len(prefix) :]


def _get_github_tags(repo_name: str, branch_slug: str = "main") -> list[dict]:
    url = f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/tags"
    tags = []
    page = 1
    while True:
        response = session.get(
            url,
            headers=_get_github_headers(),
            params={"per_page": 100, "page": page},
            expire_after=60,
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
    file_url = f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/contents/{file_path}?ref={branch}"
    file_response = session.get(
        file_url, headers=_get_github_headers(), expire_after=60
    )
    logger.info(
        "GET %s -> from_cache=%s", file_url, getattr(file_response, "from_cache", False)
    )
    file_response.raise_for_status()
    file_content = file_response.json()

    content = base64.b64decode(file_content["content"]).decode("utf-8")
    commit_sha = file_content["sha"]
    return content, commit_sha


def _get_file_from_tag(repo_name: str, file_path: str, tag: str) -> tuple[str, str]:
    file_url = f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/contents/{file_path}?ref={tag}"
    file_response = session.get(
        file_url, headers=_get_github_headers(), expire_after=60
    )
    logger.info(
        "GET %s -> from_cache=%s", file_url, getattr(file_response, "from_cache", False)
    )

    if file_response.status_code == 404:
        logger.error("File not found at %s in tag %s", file_path, tag)
        raise GitHubFileNotFoundError(
            f"File {file_path} not found in tag {tag}",
            response=file_response,
        )

    file_response.raise_for_status()
    file_content = file_response.json()

    content = base64.b64decode(file_content["content"]).decode("utf-8")
    commit_sha = file_content["sha"]
    return content, commit_sha


def _get_file_commit_sha(repo_name: str, file_path: str, ref: str) -> str | None:
    response = session.get(
        f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/commits",
        headers=_get_github_headers(),
        params={"sha": ref, "path": file_path, "per_page": 1},
        expire_after=60,
    )
    if response.status_code == 404:
        return None
    response.raise_for_status()
    commits = response.json()
    if not commits:
        return None
    return commits[0].get("sha")


def _get_file_from_ref(
    repo_name: str,
    file_path: str,
    *,
    ref_type: Literal["branch", "tag", "commit"],
    ref_name: str,
) -> tuple[str, str | None, str]:
    if ref_type not in {"branch", "tag", "commit"}:
        raise ValueError(f"Unsupported GitHub ref type: {ref_type}")

    content, blob_sha = (
        _get_file_from_branch(repo_name, file_path, ref_name)
        if ref_type == "branch"
        else _get_file_from_tag(repo_name, file_path, ref_name)
    )
    commit_sha = _get_file_commit_sha(repo_name, file_path, ref_name)
    if commit_sha is None and ref_type == "commit":
        commit_sha = ref_name
    return content, commit_sha, blob_sha


def _delete_cached_responses_for_urls(urls: set[str]) -> None:
    """Delete requests-cache entries by response URL rather than guessed cache key."""
    if not urls:
        return

    keys_to_delete = [
        cache_key
        for cache_key, cached_response in session.cache.responses.items()
        if getattr(cached_response, "url", None) in urls
    ]
    if keys_to_delete:
        session.cache.delete(*keys_to_delete)


def _invalidate_cache_urls(
    repo_name: str,
    file_paths: list[str],
    tag_name: Optional[str] = None,
    branch: str = "main",
):
    try:
        urls_to_delete = {
            f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/contents/{file_path}?ref={branch}"
            for file_path in file_paths
        }

        if tag_name:
            ref_url = f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/git/refs/tags/{tag_name}"
            urls_to_delete.add(ref_url)

        tags_url = f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/tags"
        urls_to_delete.add(tags_url)
        for page in range(1, 11):
            urls_to_delete.add(f"{tags_url}?page={page}&per_page=100")
            urls_to_delete.add(f"{tags_url}?per_page=100&page={page}")

        head_url = (
            f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/git/ref/heads/{branch}"
        )
        urls_to_delete.add(head_url)
        _delete_cached_responses_for_urls(urls_to_delete)
    except Exception as exc:
        logger.warning("Could not invalidate cache: %s", exc)


def get_head_commit_sha(repo_name: str, branch: str = "main", *, fresh: bool = False) -> str:
    if fresh:
        return _git_request(repo_name, "GET", f"ref/heads/{quote(branch, safe='/')}")["object"]["sha"]
    response = session.get(
        f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/git/ref/heads/{branch}",
        headers=_get_github_headers(),
        expire_after=60,
    )
    response.raise_for_status()
    return response.json()["object"]["sha"]


def get_tag_ref_sha(repo_name: str, tag_name: str) -> str | None:
    """Read the exact tag object identity; annotated tags are not peeled."""
    try:
        return _git_request(repo_name, "GET", f"ref/tags/{quote(tag_name, safe='')}")["object"]["sha"]
    except requests.HTTPError as exc:
        if exc.response is not None and exc.response.status_code == 404:
            return None
        raise


def create_branch_ref(
    repo_name: str, branch_name: str, source_branch: str = "main"
) -> str:
    """Create a new branch pointing to the head commit of the source branch,
    and return the commit SHA.
    """
    commit_sha = get_head_commit_sha(repo_name, source_branch)
    requests.post(
        f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/git/refs",
        headers=_get_github_headers(),
        json={"ref": f"refs/heads/{branch_name}", "sha": commit_sha},
    ).raise_for_status()
    _invalidate_cache_urls(repo_name, [], branch=branch_name)
    return commit_sha


def delete_branch_ref(repo_name: str, branch_name: str) -> None:
    requests.delete(
        f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/git/refs/heads/{branch_name}",
        headers=_get_github_headers(),
    ).raise_for_status()


def create_tag_ref(repo_name: str, tag_name: str, commit_sha: str) -> None:
    try:
        _git_request(
            repo_name, "POST", "refs",
            json={"ref": f"refs/tags/{tag_name}", "sha": commit_sha},
        )
    except requests.HTTPError as exc:
        if exc.response is None or exc.response.status_code != 422:
            raise
        existing_sha = get_tag_ref_sha(repo_name, tag_name)
        if existing_sha != commit_sha:
            if existing_sha is None:
                raise
            raise GitHubPublicationConflictError(
                f"Release tag {tag_name} already points to another object."
            ) from exc
    _invalidate_cache_urls(repo_name, [], tag_name=tag_name)


def delete_tag_ref(repo_name: str, tag_name: str) -> None:
    requests.delete(
        f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/git/refs/tags/{tag_name}",
        headers=_get_github_headers(),
    ).raise_for_status()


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
