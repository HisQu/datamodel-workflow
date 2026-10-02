"""Authentication routes, CSRF checks and browser session cookies."""

import datetime
from typing import Any, cast
from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from ..core.content_hash import utf8_sha256
from ..i18n import resolve_locale, t as _t
from ..runtime import authentication as accounts
from . import authentication
from .auth_dependencies import get_current_user
from .errors import domain_errors

router = APIRouter()


def set_refresh_cookies(
    response: Response, refresh_token: str, csrf_token: str
) -> None:
    policy = accounts.auth_policy_settings
    for name, value, http_only in (
        ("refresh_token", refresh_token, True),
        ("csrf_refresh", csrf_token, False),
    ):
        response.set_cookie(
            key=name,
            value=value,
            httponly=http_only,
            secure=policy.cookie_secure,
            samesite=policy.cookie_samesite,
            domain=policy.cookie_domain,
            path="/",
            max_age=policy.refresh_ttl_seconds,
        )


def clear_refresh_cookies(response: Response) -> None:
    for k in ("refresh_token", "csrf_refresh"):
        response.delete_cookie(
            key=k, domain=accounts.auth_policy_settings.cookie_domain, path="/"
        )


def challenge_request_result(
    token: str | None = None,
) -> authentication.AuthTokenRequestResult:
    return authentication.AuthTokenRequestResult.model_validate(
        {
            "success": True,
            **(
                {"dev_token": token}
                if token is not None and not accounts.mail_settings.send_emails
                else {}
            ),
        }
    )


@router.post("/register", response_model=authentication.UserOut)
async def register(
    payload: authentication.RegisterIn, request: Request
) -> authentication.UserOut:
    locale = resolve_locale(request.headers.get("accept-language"))
    users = await accounts.load_user_store()
    doc = accounts.prepare_registration(
        payload.username, payload.email, payload.password
    )
    with domain_errors():
        try:
            user = await users.insert_user(doc)
        except accounts.AccountAlreadyExists:
            raise HTTPException(
                409, detail=_t("auth.username_or_email_exists", locale)
            ) from None

        # send verification email
        user_id = str(user["_id"])
        token = await accounts.create_account_challenge(user_id, "email_verification")
        await accounts.send_verification_email(payload.email, token, locale=locale)

    return authentication.user_out(user)


@router.post("/login", response_model=authentication.TokenResponse)
async def login(
    payload: authentication.LoginIn, response: Response, request: Request
) -> authentication.TokenResponse:
    locale = resolve_locale(request.headers.get("accept-language"))
    users = await accounts.load_user_store()
    user = await users.authenticate_user(payload.login, payload.password)
    if not user:
        raise HTTPException(401, detail=_t("auth.invalid_credentials", locale))

    user_id = str(user["_id"])

    access = accounts.make_access_token(user_id)
    refresh_plain, refresh_hash = accounts.make_refresh_token()
    await accounts.store_refresh_token(user_id, refresh_hash)

    csrf_token = accounts.make_csrf_token()
    set_refresh_cookies(response, refresh_plain, csrf_token)
    return authentication.TokenResponse(access_token=access)


@router.post("/refresh", response_model=authentication.TokenResponse)
async def refresh(
    request: Request,
    response: Response,
    x_csrf_token: str | None = Header(default=None),
) -> authentication.TokenResponse | JSONResponse:
    locale = resolve_locale(request.headers.get("accept-language"))
    csrf_cookie = request.cookies.get("csrf_refresh")
    if not csrf_cookie or not x_csrf_token or csrf_cookie != x_csrf_token:
        raise HTTPException(403, detail=_t("auth.csrf_check_failed", locale))

    refresh_cookie = request.cookies.get("refresh_token")
    if not refresh_cookie:
        raise HTTPException(401, detail=_t("auth.missing_refresh_cookie", locale))

    refresh_hash = utf8_sha256(refresh_cookie)
    doc = await accounts.find_refresh(refresh_hash)
    expires_at = doc.get("expires_at") if doc else None
    if (
        not doc
        or doc.get("revoked_at") is not None
        or not isinstance(expires_at, datetime.datetime)
        or expires_at < accounts.capture_auth_timestamp()
    ):
        raise HTTPException(401, detail=_t("auth.invalid_refresh", locale))

    user_id = doc["user_id"]
    users = await accounts.load_user_store()
    db_user = await users.load_by_id(user_id)

    if not db_user:
        resp = JSONResponse(
            status_code=403,
            content={"detail": _t("auth.account_not_authorized", locale)},
        )
        clear_refresh_cookies(resp)
        return resp

    await accounts.revoke_refresh_token(refresh_hash)  # Rotation
    new_plain, new_hash = accounts.make_refresh_token()
    await accounts.store_refresh_token(user_id, new_hash, parent_id=str(doc.get("_id")))

    access = accounts.make_access_token(user_id)
    csrf_token = accounts.make_csrf_token()
    set_refresh_cookies(response, new_plain, csrf_token)
    return authentication.TokenResponse(access_token=access)


@router.post(
    "/logout",
    response_model=authentication.AuthSuccess,
    response_model_exclude_unset=True,
)
async def logout(request: Request, response: Response) -> authentication.AuthSuccess:
    refresh_cookie = request.cookies.get("refresh_token")
    if refresh_cookie:
        rh = utf8_sha256(refresh_cookie)
        await accounts.try_revoke_refresh_token(rh)
    clear_refresh_cookies(response)
    return authentication.AuthSuccess.model_validate({"success": True})


@router.get("/me", response_model=authentication.UserOut)
async def me(
    current: dict[str, Any] = Depends(get_current_user),
) -> authentication.UserOut:
    users = await accounts.load_user_store()
    return authentication.user_out(current, await users.load_portrait(current["_id"]))


@router.post(
    "/verify-email/request",
    response_model=authentication.AuthTokenRequestResult,
    response_model_exclude_unset=True,
)
async def verify_email_request(
    payload: authentication.VerifyEmailRequestIn, request: Request
) -> authentication.AuthTokenRequestResult:
    locale = resolve_locale(request.headers.get("accept-language"))
    users = await accounts.load_user_store()
    user = await users.load_by_email(payload.email)
    # Return success even if user not found or already verified (to avoid info leak)
    if not user:
        return challenge_request_result()
    if user.get("email_verified"):
        return challenge_request_result()

    token = await accounts.create_account_challenge(
        str(user["_id"]), "email_verification"
    )
    await accounts.send_verification_email(user["email"], token, locale=locale)
    return challenge_request_result(token)


@router.post(
    "/verify-email/confirm",
    response_model=authentication.AuthSuccess,
    response_model_exclude_unset=True,
)
async def verify_email_confirm(
    payload: authentication.VerifyEmailConfirmIn, request: Request
) -> authentication.AuthSuccess:
    locale = resolve_locale(request.headers.get("accept-language"))
    coll = await accounts.load_challenge_store("email_verification")
    tok = await coll.load_token(payload.token)
    if (
        (not tok)
        or tok.get("used_at") is not None
        or cast(datetime.datetime, tok.get("expires_at"))
        < accounts.capture_auth_timestamp()
    ):
        raise HTTPException(400, detail=_t("auth.invalid_or_expired_token", locale))

    users = await accounts.load_user_store()
    await users.verify_email(tok["user_id"])
    await coll.consume_token(tok["_id"])
    return authentication.AuthSuccess.model_validate({"success": True})


@router.post(
    "/password-reset/request",
    response_model=authentication.AuthTokenRequestResult,
    response_model_exclude_unset=True,
)
async def password_reset_request(
    payload: authentication.PasswordResetRequestIn, request: Request
) -> authentication.AuthTokenRequestResult:
    locale = resolve_locale(request.headers.get("accept-language"))
    users = await accounts.load_user_store()
    user = await users.load_by_email(payload.email)
    # Return success even if user not found (avoid info leak)
    if not user:
        return challenge_request_result()
    token = await accounts.create_account_challenge(str(user["_id"]), "password_reset")
    await accounts.send_password_reset_email(user["email"], token, locale=locale)
    return challenge_request_result(token)


@router.post(
    "/password-reset/confirm",
    response_model=authentication.AuthSuccess,
    response_model_exclude_unset=True,
)
async def password_reset_confirm(
    payload: authentication.PasswordResetConfirmIn, response: Response, request: Request
) -> authentication.AuthSuccess:
    locale = resolve_locale(request.headers.get("accept-language"))
    coll = await accounts.load_challenge_store("password_reset")
    token = await coll.load_token(payload.token)
    if (
        (not token)
        or token.get("used_at") is not None
        or cast(datetime.datetime, token.get("expires_at"))
        < accounts.capture_auth_timestamp()
    ):
        raise HTTPException(400, detail=_t("auth.invalid_or_expired_token", locale))

    users = await accounts.load_user_store()
    user_id = token["user_id"]
    await users.reset_password(user_id, payload.new_password)
    await coll.consume_token(token["_id"])
    # Revoke all existing refresh tokens for this user
    await accounts.revoke_chain_for_user(user_id)
    clear_refresh_cookies(response)

    return authentication.AuthSuccess.model_validate({"success": True})
