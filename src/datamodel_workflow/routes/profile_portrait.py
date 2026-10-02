"""Owner-only portrait replacement on the existing user record."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from starlette.datastructures import UploadFile

from ..http_transport.auth_dependencies import get_current_user
from ..http_transport.authentication import UserOut, user_out
from ..core.errors import ResourceNotFound
from ..runtime.profile_portrait import update_portrait
from ..profile_portrait import (
    PortraitInputError,
    PortraitLimitExceeded,
    PortraitPolicy,
)
from datamodel_workflow.http_transport.errors import domain_errors
from .request_body import bounded_request


def create_profile_portrait_router(policy: PortraitPolicy) -> APIRouter:
    router = APIRouter(prefix="/auth/me/portrait", tags=["auth"])

    @router.put("", response_model=UserOut)
    async def replace_portrait(
        request: Request,
        current: dict[str, Any] = Depends(get_current_user),
    ) -> UserOut:
        with domain_errors():
            bounded = bounded_request(
                request,
                max_bytes=policy.max_upload_bytes + policy.max_multipart_overhead_bytes,
                detail="portrait_upload_too_large",
            )
            async with bounded.form(max_files=1, max_fields=0) as form:
                if len(form.multi_items()) != 1 or not isinstance(
                    form.get("file"), UploadFile
                ):
                    raise HTTPException(400, "portrait_file_required")
                file = form["file"]
                assert isinstance(file, UploadFile)
                raw = await file.read(policy.max_upload_bytes + 1)
            try:
                updated, image = await update_portrait(current["_id"], raw, policy)
            except PortraitLimitExceeded as error:
                raise HTTPException(413, str(error)) from None
            except PortraitInputError as error:
                raise HTTPException(400, str(error)) from None
            except ResourceNotFound:
                raise HTTPException(404, "profile_not_found") from None
            return user_out(updated, image)

    @router.delete("", response_model=UserOut)
    async def delete_portrait(
        current: dict[str, Any] = Depends(get_current_user),
    ) -> UserOut:
        with domain_errors():
            try:
                updated, _image = await update_portrait(current["_id"], None, policy)
            except ResourceNotFound:
                raise HTTPException(404, "profile_not_found") from None
            return user_out(updated)

    return router
