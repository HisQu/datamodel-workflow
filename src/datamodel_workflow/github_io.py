from __future__ import annotations

import base64
import logging
import os
import re
from pathlib import Path
from typing import Optional

import requests
import requests_cache

logger = logging.getLogger(__name__)

GITHUB_API_URL = "https://api.github.com"
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")

REPO_OWNER = "HisQu"
VERSION_FILE = "VERSION"
CHANGELOG_FILE = "CHANGELOG.md"

ONTOLOGY_REPO_NAME = os.getenv("GITHUB_ONTOLOGY_REPO_NAME")
ONTOLOGY_TTL_RAW = "files/raw/rg_ontology.ttl"
ONTOLOGY_TTL_PROCESSED = "files/processed/rg_ontology.ttl"
ANNOTATION_GUIDELINES_PATH = "files/guidelines/rg_annotation_guidelines.md"

COMMITTER = {"name": "Datamodel-Workflow", "email": "kontakt@datamodel.hisqu.de"}

LOCAL_ONTOLOGY_PATH = os.getenv("LOCAL_ONTOLOGY_PATH", "").strip().strip("\"'")
LOCAL_ONTOLOGY_VERSION = os.getenv("LOCAL_ONTOLOGY_VERSION", "2.0").strip().lstrip("v")
LOCAL_ONTOLOGY_TAG = f"v{LOCAL_ONTOLOGY_VERSION}" if LOCAL_ONTOLOGY_VERSION else ""
LOCAL_ANNOTATION_GUIDELINES_PATH = (
    os.getenv("LOCAL_ANNOTATION_GUIDELINES_PATH", "").strip().strip("\"'")
)

CACHE_PATH = os.getenv("GITHUB_CACHE_PATH", "/tmp/github_cache.sqlite")
session = requests_cache.CachedSession(
    CACHE_PATH,
    expire_after=1800,
    allowable_methods=("GET",),
    allowable_codes=(200, 203, 300, 301, 308),
    stale_if_error=True,
)


def _get_github_headers() -> dict:
    return {
        "Authorization": f"token {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
    }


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
    sha: str | None = None,
    branch: str = "main",
):
    requests.put(
        f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/contents/{file_path}",
        headers=_get_github_headers(),
        json={
            "message": msg,
            "content": base64.b64encode(content.encode()).decode(),
            "branch": branch,
            **({"sha": sha} if sha else {}),
            "committer": COMMITTER,
        },
    ).raise_for_status()


def _get_github_tags(repo_name: str) -> list[dict]:
    if _local_ontology_enabled():
        return [{"name": LOCAL_ONTOLOGY_TAG, "commit": "local"}]

    url = f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/tags"
    response = session.get(url, headers=_get_github_headers(), expire_after=60)
    response.raise_for_status()
    tags = response.json()
    return [{"name": tag["name"], "commit": tag["commit"]["sha"]} for tag in tags]


def _get_file_from_branch(repo_name: str, file_path: str, branch: str = "main") -> tuple[str, str]:
    file_url = f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/contents/{file_path}?ref={branch}"
    file_response = session.get(file_url, headers=_get_github_headers(), expire_after=60)
    logger.info("GET %s -> from_cache=%s", file_url, getattr(file_response, "from_cache", False))
    file_response.raise_for_status()
    file_content = file_response.json()

    content = base64.b64decode(file_content["content"]).decode("utf-8")
    commit_sha = file_content["sha"]
    return content, commit_sha


def _get_file_from_tag(repo_name: str, file_path: str, tag: str) -> tuple[str, str]:
    if _is_local_ontology_request(file_path, tag):
        return _read_local_ontology(), "local"
    if _is_local_annotation_guidelines_request(file_path, tag):
        return _read_local_annotation_guidelines(), "local"

    file_url = f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/contents/{file_path}?ref={tag}"
    file_response = session.get(file_url, headers=_get_github_headers(), expire_after=60)
    logger.info("GET %s -> from_cache=%s", file_url, getattr(file_response, "from_cache", False))

    if file_response.status_code == 404:
        logger.error("File not found at %s in tag %s", file_path, tag)
        raise requests.RequestException(f"File {file_path} not found in tag {tag}")

    file_response.raise_for_status()
    file_content = file_response.json()

    content = base64.b64decode(file_content["content"]).decode("utf-8")
    commit_sha = file_content["sha"]
    return content, commit_sha


def _invalidate_cache_urls(repo_name: str, file_paths: list[str], tag_name: Optional[str] = None):
    try:
        for file_path in file_paths:
            session.cache.delete(
                f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/contents/{file_path}?ref=main"
            )

        if tag_name:
            ref_url = f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/git/refs/tags/{tag_name}"
            session.cache.delete(ref_url)

        tags_url = f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/tags"
        session.cache.delete(tags_url)

        head_url = f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/git/ref/heads/main"
        session.cache.delete(head_url)
    except Exception as exc:
        logger.warning("Could not invalidate cache: %s", exc)


def get_head_commit_sha(repo_name: str, branch: str = "main") -> str:
    response = session.get(
        f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/git/ref/heads/{branch}",
        headers=_get_github_headers(),
        expire_after=60,
    )
    response.raise_for_status()
    return response.json()["object"]["sha"]


def create_tag_ref(repo_name: str, tag_name: str, commit_sha: str) -> None:
    requests.post(
        f"{GITHUB_API_URL}/repos/{REPO_OWNER}/{repo_name}/git/refs",
        headers=_get_github_headers(),
        json={"ref": f"refs/tags/{tag_name}", "sha": commit_sha},
    ).raise_for_status()


def get_processed_ontology_content(
    ontology_version: str,
    *,
    repo_name: str = ONTOLOGY_REPO_NAME,
    processed_path: str = ONTOLOGY_TTL_PROCESSED,
) -> str:
    if _is_local_ontology_version(ontology_version):
        return _read_local_ontology()

    tag_to_fetch = (
        ontology_version if ontology_version.startswith("v") else f"v{ontology_version}"
    )
    fetched_content, _ = _get_file_from_tag(repo_name, processed_path, tag_to_fetch)
    return fetched_content or ""


def _local_ontology_enabled() -> bool:
    return bool(LOCAL_ONTOLOGY_PATH and LOCAL_ONTOLOGY_TAG)


def _is_local_ontology_version(ontology_version: str) -> bool:
    if not _local_ontology_enabled():
        return False
    normalized = str(ontology_version or "").strip().lstrip("v")
    return normalized == LOCAL_ONTOLOGY_VERSION


def _is_local_ontology_request(file_path: str, tag: str) -> bool:
    return (
        _is_local_ontology_version(tag)
        and file_path in {ONTOLOGY_TTL_RAW, ONTOLOGY_TTL_PROCESSED}
    )


def _is_local_annotation_guidelines_request(file_path: str, tag: str) -> bool:
    return (
        bool(LOCAL_ANNOTATION_GUIDELINES_PATH)
        and _is_local_ontology_version(tag)
        and file_path == ANNOTATION_GUIDELINES_PATH
    )


def _read_local_ontology() -> str:
    ontology_path = Path(LOCAL_ONTOLOGY_PATH).expanduser()
    if not ontology_path.exists():
        raise requests.RequestException(f"Local ontology file not found: {ontology_path}")
    if not ontology_path.is_file():
        raise requests.RequestException(f"Local ontology path is not a file: {ontology_path}")
    return ontology_path.read_text(encoding="utf-8")


def _read_local_annotation_guidelines() -> str:
    guidelines_path = Path(LOCAL_ANNOTATION_GUIDELINES_PATH).expanduser()
    if not guidelines_path.exists():
        raise requests.RequestException(
            f"Local annotation guidelines file not found: {guidelines_path}"
        )
    if not guidelines_path.is_file():
        raise requests.RequestException(
            f"Local annotation guidelines path is not a file: {guidelines_path}"
        )
    return guidelines_path.read_text(encoding="utf-8")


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

    normalized_version = version[1:] if version.startswith("v") else version
    if not changelog_content.strip() or not normalized_version:
        return ""

    matches = list(_CHANGELOG_HEADER_RE.finditer(changelog_content))
    for idx, match in enumerate(matches):
        if match.group("version") != normalized_version:
            continue

        start = match.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(changelog_content)
        return changelog_content[start:end].strip("\n").strip()

    return ""


def get_changelog_entry_for_tag(repo_name: str, tag: str) -> str:
    """Fetch CHANGELOG.md for a tag and return the entry body for that version."""

    if _is_local_ontology_version(tag):
        return ""

    tag_to_fetch = tag if tag.startswith("v") else f"v{tag}"
    try:
        changelog_content, _ = _get_file_from_tag(repo_name, CHANGELOG_FILE, tag_to_fetch)
    except requests.RequestException:
        return ""

    return extract_changelog_entry(changelog_content or "", tag_to_fetch)


def _get_processed_ontology_content(
    ontology_version: str,
    *,
    repo_name: str = ONTOLOGY_REPO_NAME,
    processed_path: str = ONTOLOGY_TTL_PROCESSED,
) -> str:
    # Backward-compatible helper name for existing callsites.
    return get_processed_ontology_content(
        ontology_version,
        repo_name=repo_name,
        processed_path=processed_path,
    )
