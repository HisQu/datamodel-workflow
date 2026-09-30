from __future__ import annotations

import os
from typing import Any

import requests
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, field_validator

from ..auth import get_authorized_user
from ..github_io import GITHUB_API_URL, _get_github_headers, is_github_auth_configured
from ..i18n import tr as _tr

ISSUE_REPO_OWNER = os.getenv("GITHUB_ISSUE_REPO_OWNER", "HisQu")
ISSUE_REPO_NAME = os.getenv("GITHUB_ISSUE_REPO_NAME", "datamodel-workflow")


class IssueReportRequest(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    body: str = Field(min_length=1, max_length=10_000)

    @field_validator("title", "body")
    @classmethod
    def strip_non_empty_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("must not be empty")
        return stripped


class IssueReportResponse(BaseModel):
    success: bool
    issue_url: str | None
    issue_number: int | None
    message: str


def create_issue_router() -> APIRouter:
    router = APIRouter()

    @router.post("/api/issues/report", response_model=IssueReportResponse)
    async def report_issue(
        payload: IssueReportRequest,
        request: Request,
        current_user: dict[str, Any] = Depends(get_authorized_user),
    ) -> IssueReportResponse:
        if not is_github_auth_configured():
            raise HTTPException(
                status_code=503,
                detail=_tr(request, "issues.github_token_missing"),
            )

        username = str(current_user.get("username") or "unknown-user").strip()
        issue_body = f"Reported by: {username}\n\n{payload.body}"
        response = requests.post(
            f"{GITHUB_API_URL}/repos/{ISSUE_REPO_OWNER}/{ISSUE_REPO_NAME}/issues",
            headers=_get_github_headers(),
            json={
                "title": payload.title,
                "body": issue_body,
            },
            timeout=20,
        )

        if response.status_code >= 400:
            raise HTTPException(
                status_code=502,
                detail=_tr(request, "issues.create_failed"),
            )

        issue = response.json()
        return IssueReportResponse(success=True, issue_url=issue.get("html_url"),
                                   issue_number=issue.get("number"),
                                   message=_tr(request, "issues.create_success"))

    return router
