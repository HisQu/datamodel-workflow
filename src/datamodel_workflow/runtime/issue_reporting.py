"""File an authorized user's report in the configured GitHub issue repository."""

from __future__ import annotations

import asyncio
from typing import Any

import requests

from datamodel_workflow.runtime.settings.deployment import load_github_settings
from .github_auth import (
    GITHUB_API_URL,
    get_github_write_headers,
    is_github_auth_configured,
)


class IssueReportingUnavailable(RuntimeError):
    """The installation has no GitHub write credentials."""


async def report_issue(username: str, title: str, body: str) -> dict[str, Any]:
    if not is_github_auth_configured():
        raise IssueReportingUnavailable()
    settings = load_github_settings()
    response = await asyncio.to_thread(
        requests.post,
        f"{GITHUB_API_URL}/repos/{settings.issue_repo_owner}/{settings.issue_repo_name}/issues",
        headers=get_github_write_headers(),
        json={"title": title, "body": f"Reported by: {username}\n\n{body}"},
        timeout=20,
    )
    response.raise_for_status()
    issue: dict[str, Any] = response.json()
    return issue
