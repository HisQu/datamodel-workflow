"""Bearer authentication and localized HTTP access dependencies."""

from typing import Any
from fastapi import Depends, Header, HTTPException, Request
from ..runtime import authentication as accounts
from ..i18n import resolve_locale, t as _t
from .errors import domain_errors


def verify_access_token(token: str, *, locale: str = "en") -> dict[str, Any]:
    try:
        return accounts.verify_access_token(token)
    except accounts.InvalidAccessToken:
        raise HTTPException(
            401, detail=_t("auth.invalid_or_expired_access_token", locale)
        ) from None


async def get_current_user(
    request: Request, Authorization: str | None = Header(default=None)
) -> dict[str, Any]:
    locale = resolve_locale(request.headers.get("accept-language"))
    if not Authorization or not Authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=401, detail=_t("auth.missing_bearer_token", locale)
        )
    token = Authorization.split(" ", 1)[1]
    claims = verify_access_token(token, locale=locale)
    user_id = claims.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=401, detail=_t("auth.invalid_token_no_sub", locale)
        )
    users = await accounts.load_user_store()
    if not users.available:
        raise HTTPException(status_code=503, detail=_t("auth.db_unavailable", locale))
    with domain_errors():
        try:
            user = await users.load_authenticated_user(user_id)
        except accounts.AuthenticationUnavailable as error:
            raise HTTPException(503, detail=_t(str(error), locale)) from None

    if not user:
        raise HTTPException(status_code=401, detail=_t("auth.user_not_found", locale))
    return user


async def get_authorized_user(
    request: Request, user: dict[str, Any] = Depends(get_current_user)
) -> dict[str, Any]:
    """Like get_current_user but also checks permission_level >= 1"""
    locale = resolve_locale(request.headers.get("accept-language"))
    if user.get("permission_level", 0) < 1:
        raise HTTPException(
            status_code=403, detail=_t("auth.account_not_authorized", locale)
        )
    return user


async def get_authorized_root_user(
    request: Request,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Like get_current_user but checks permission_level >= 2 for root-specific actions."""
    locale = resolve_locale(request.headers.get("accept-language"))
    if int(user.get("permission_level") or 0) < 2:
        raise HTTPException(
            status_code=403,
            detail=_t("auth.root_not_authorized", locale),
        )
    return user
