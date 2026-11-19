"""People's pictures (F14): each person sets and removes their own; anyone signed in reads
anyone's, as they read display names.

The browser crops and scales before it uploads, and sends the image as the body. A
picture's URL names its version, so the browser keeps it until the person changes it.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from http import HTTPStatus
from typing import Final

from fastapi import APIRouter, Request, Response

from dmw.accounts import AvatarPicture
from dmw.api.pictures import (
    KEPT_FOR_GOOD,
    PICTURE_REQUEST_BODY,
    PICTURE_RESPONSE,
    PICTURE_UPLOAD_RESPONSES,
    picture_body,
)
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentPrincipal,
)
from dmw.api.routes.accounts.responses import ResponseBody
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import UserId
from dmw.kernel.images import PICTURE_LIMIT_TEXT

avatars_router = APIRouter(prefix="/accounts/users", tags=["accounts"])

_UPLOAD_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    **AUTHENTICATED_ROUTE_RESPONSES,
    **PICTURE_UPLOAD_RESPONSES,
}


class AvatarBody(ResponseBody):
    version: str | None
    """Changes with every new picture; `null` while the person has none."""

    @classmethod
    def of(cls, picture: AvatarPicture | None) -> "AvatarBody":
        return cls(version=picture.version if picture is not None else None)


@avatars_router.put(
    "/me/avatar",
    summary=f"Set your picture: PNG, JPEG or WebP, at most {PICTURE_LIMIT_TEXT}",
    responses=_UPLOAD_RESPONSES,
    openapi_extra={"requestBody": PICTURE_REQUEST_BODY},
)
async def replace_avatar(
    request: Request, principal: CurrentPrincipal, accounts: Accounts
) -> AvatarBody:
    return AvatarBody.of(await accounts.avatars.replace(principal, await picture_body(request)))


@avatars_router.delete(
    "/me/avatar",
    summary="Remove your picture",
    status_code=HTTPStatus.NO_CONTENT,
    responses=AUTHENTICATED_ROUTE_RESPONSES,
)
async def remove_avatar(principal: CurrentPrincipal, accounts: Accounts) -> None:
    await accounts.avatars.remove(principal)


@avatars_router.get(
    "/{user_id}/avatar",
    summary="Which picture a person has, if any",
    responses=AUTHENTICATED_ROUTE_RESPONSES,
)
async def read_avatar(
    user_id: str,
    principal: CurrentPrincipal,  # noqa: ARG001 - anyone signed in may read it
    accounts: Accounts,
) -> AvatarBody:
    return AvatarBody.of(await accounts.avatars.picture_of(UserId.parse(user_id)))


@avatars_router.get(
    "/{user_id}/avatar/picture",
    summary="A person's picture; kept for good when `version` names the current one",
    response_class=Response,
    responses={
        **AUTHENTICATED_ROUTE_RESPONSES,
        200: PICTURE_RESPONSE,
        404: problem_response_documentation("`resource_not_found`: the person has none."),
    },
)
async def read_avatar_picture(
    user_id: str,
    principal: CurrentPrincipal,  # noqa: ARG001 - anyone signed in may read it
    accounts: Accounts,
    version: str | None = None,
) -> Response:
    picture = await accounts.avatars.picture_of(UserId.parse(user_id))
    if picture is None:
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "This person has no picture.",
            details={"resource": "avatar"},
        )
    # An older version's URL must not keep the newer picture for good.
    cache_control = KEPT_FOR_GOOD if version == picture.version else "private, no-cache"
    return Response(
        content=picture.content,
        media_type=picture.media_type.value,
        headers={"Cache-Control": cache_control, "ETag": f'"{picture.version}"'},
    )
