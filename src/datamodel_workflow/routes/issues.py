from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, field_validator

from ..http_transport.auth_dependencies import get_authorized_user
from ..runtime.issue_reporting import (
    IssueReportingUnavailable,
    report_issue as file_issue,
)
from ..runtime.io_failures import SOURCE_FAILURES
from ..http_transport.errors import domain_errors
from ..i18n import tr as _tr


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
        with domain_errors():
            try:
                username = str(current_user.get("username") or "unknown-user").strip()
                issue = await file_issue(username, payload.title, payload.body)
            except IssueReportingUnavailable:
                raise HTTPException(
                    status_code=503,
                    detail=_tr(request, "issues.github_token_missing"),
                ) from None
            except SOURCE_FAILURES:
                raise HTTPException(
                    status_code=502,
                    detail=_tr(request, "issues.create_failed"),
                ) from None

        return IssueReportResponse(
            success=True,
            issue_url=issue.get("html_url"),
            issue_number=issue.get("number"),
            message=_tr(request, "issues.create_success"),
        )

    return router
