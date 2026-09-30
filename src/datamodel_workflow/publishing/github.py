"""GitHub Git database adapter using the application's installation authentication."""

from __future__ import annotations

import base64
from collections.abc import Mapping
from typing import Any
from urllib.parse import quote

import requests

from .. import github_io
from ..errors import IntegrityViolation, InvalidRequest
from .core import PublicationCandidate


class GitHubPublisher:
    def __init__(self, repository: str) -> None:
        if "/" not in repository or repository.split("/", 1)[0] != github_io.REPO_OWNER:
            raise InvalidRequest("repository must belong to configured GitHub owner")
        self.repository = repository
        self.base = f"{github_io.GITHUB_API_URL}/repos/{repository}/git"

    def _request(self, method: str, path: str, *, json: dict[str, Any] | None = None) -> dict[str, Any]:
        response = requests.request(method, self.base + path,
                                    headers=github_io._get_github_headers(),
                                    timeout=30, json=json)
        response.raise_for_status()
        result = response.json()
        if not isinstance(result, dict):
            raise TypeError("GitHub returned a non-object response")
        return result

    def head(self, repository: str, branch: str) -> str:
        return str(self._request("GET", f"/ref/heads/{quote(branch, safe='/')}")["object"]["sha"])

    def commit(self, candidate: PublicationCandidate, files: Mapping[str, bytes],
               commit_time: str) -> str:
        parent = self._request("GET", f"/commits/{candidate.expected_head}")
        base_tree = str(parent["tree"]["sha"])
        created = candidate.new_source_paths()
        if created:
            tree = self._request("GET", f"/trees/{base_tree}?recursive=1")
            entries = tree.get("tree")
            if tree.get("truncated") is not False or not isinstance(entries, list):
                raise IntegrityViolation("cannot verify new source paths against complete base tree")
            existing = {entry.get("path") for entry in entries if isinstance(entry, dict)}
            if created & existing:
                raise InvalidRequest("new owned source path already exists at expected Git head")
        entries = []
        for path, content in sorted(files.items()):
            if path.startswith("/") or ".." in path.split("/"):
                raise InvalidRequest(f"invalid publication path: {path}")
            blob = self._request("POST", "/blobs", json={
                "content": base64.b64encode(content).decode("ascii"), "encoding": "base64"})
            entries.append({"path": path, "mode": "100644", "type": "blob", "sha": blob["sha"]})
        tree = self._request("POST", "/trees", json={"base_tree": base_tree, "tree": entries})
        commit = self._request("POST", "/commits", json={
            "message": f"Publish reviewed datamodel draft {candidate.thread_id}/{candidate.draft_item_id}",
            "tree": tree["sha"], "parents": [candidate.expected_head],
            "author": {**github_io.COMMITTER, "date": commit_time},
            "committer": {**github_io.COMMITTER, "date": commit_time}})
        return str(commit["sha"])

    def advance(self, repository: str, branch: str, commit: str) -> None:
        self._request("PATCH", f"/refs/heads/{quote(branch, safe='/')}",
                      json={"sha": commit, "force": False})
        github_io.invalidate_snapshot_refs(repository.split("/", 1)[1], branch=branch)

    def tag(self, repository: str, tag: str) -> str | None:
        response = requests.get(self.base + f"/ref/tags/{quote(tag, safe='')}",
                                headers=github_io._get_github_headers(), timeout=30)
        if response.status_code == 404:
            return None
        response.raise_for_status()
        obj = response.json()["object"]
        if obj["type"] != "commit":
            raise InvalidRequest("version tag must directly reference a commit")
        return str(obj["sha"])

    def create_tag(self, repository: str, tag: str, commit: str) -> None:
        self._request("POST", "/refs", json={"ref": f"refs/tags/{tag}", "sha": commit})
        github_io.invalidate_snapshot_refs(repository.split("/", 1)[1], tag_name=tag)
