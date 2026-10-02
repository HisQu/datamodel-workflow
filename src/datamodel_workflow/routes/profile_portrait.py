"""Owner-only portrait replacement on the existing user record."""

from __future__ import annotations

from datetime import datetime, UTC
from typing import Any

from bson import Binary
from fastapi import APIRouter, Depends, HTTPException, Request
from pymongo import ReturnDocument
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from MongoDBAPI.database_connector import get_collection

from ..auth import DB_NAME, USERS_COLLECTION, UserOut, get_current_user, user_out
from ..profile_portrait import (
    PortraitInputError,
    PortraitLimitExceeded,
    PortraitPolicy,
    normalize_portrait,
)
from datamodel_workflow.http_errors import domain_errors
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
            with domain_errors():
                try:
                    image = await run_in_threadpool(normalize_portrait, raw, policy)
                except PortraitLimitExceeded as error:
                    raise HTTPException(413, str(error)) from None
                except PortraitInputError as error:
                    raise HTTPException(400, str(error)) from None
            users = await get_collection(DB_NAME, USERS_COLLECTION)
            updated = await users.find_one_and_update(
                {"_id": current["_id"]},
                {
                    "$set": {
                        "portrait_data": Binary(image),
                        "updated_at": datetime.now(UTC),
                    }
                },
                return_document=ReturnDocument.AFTER,
            )
            if updated is None:
                raise HTTPException(404, "profile_not_found")
            return user_out(updated, image)

    @router.delete("", response_model=UserOut)
    async def delete_portrait(
        current: dict[str, Any] = Depends(get_current_user),
    ) -> UserOut:
        with domain_errors():
            users = await get_collection(DB_NAME, USERS_COLLECTION)
            updated = await users.find_one_and_update(
                {"_id": current["_id"]},
                {
                    "$unset": {"portrait_data": ""},
                    "$set": {"updated_at": datetime.now(UTC)},
                },
                return_document=ReturnDocument.AFTER,
            )
            if updated is None:
                raise HTTPException(404, "profile_not_found")
            return user_out(updated)

    return router
