import datetime
import hashlib
import secrets
import logging
from datetime import timedelta
from typing import Any
from pymongo.asynchronous.collection import AsyncCollection
from pymongo.errors import (
    AutoReconnect,
    ConnectionFailure,
    DuplicateKeyError,
    InvalidOperation,
    NetworkTimeout,
    OperationFailure,
    PyMongoError,
    ServerSelectionTimeoutError,
)

from fastapi import APIRouter, HTTPException, Depends, Header, Request, Response
from pydantic import BaseModel, EmailStr, Field
from bson import ObjectId
from jose import jwt, JWTError  # type: ignore[import-untyped]  # python-jose ships no stubs.
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError
from fastapi.responses import JSONResponse

import time
import resend

from MongoDBAPI.database_connector import get_collection
from .auth_responses import (
    AuthSuccess,
    AuthTokenRequestResult,
    TokenResponse as TokenOut,
)
from datamodel_workflow.runtime.settings.deployment import (
    get_jwt_settings,
    load_auth_policy_settings,
    load_database_settings,
    load_mail_settings,
)
from .i18n import resolve_locale, t as _t
from .profile_portrait import portrait_data_url
from .http_transport.errors import domain_errors

TRANSIENT_AUTH_MONGO_ERRORS: tuple[type[Exception], ...] = (
    AutoReconnect,
    ConnectionFailure,
    NetworkTimeout,
    ServerSelectionTimeoutError,
    InvalidOperation,
)

database_settings = load_database_settings()
auth_policy_settings = load_auth_policy_settings()
mail_settings = load_mail_settings()
DB_NAME = database_settings.name

router = APIRouter()
logger = logging.getLogger(__name__)

# --- Collections
USERS_COLLECTION = database_settings.users_collection
REFRESH_TOKENS_COLLECTION = "refresh_tokens"
VERIFICATION_TOKENS_COLLECTION = "verification_tokens"
PASSWORD_RESET_TOKENS_COLLECTION = "password_reset_tokens"

# --- Settings
JWT_ALG = "HS256"
ACCESS_TTL_SECONDS = auth_policy_settings.access_ttl_seconds
REFRESH_TTL_SECONDS = auth_policy_settings.refresh_ttl_seconds
COOKIE_DOMAIN = auth_policy_settings.cookie_domain
COOKIE_SECURE = auth_policy_settings.cookie_secure
COOKIE_SAMESITE = auth_policy_settings.cookie_samesite
ISSUER = auth_policy_settings.jwt_issuer

# --- Email
ph = PasswordHasher()


def _now_utc() -> datetime.datetime:
    return datetime.datetime.now(datetime.UTC).replace(tzinfo=None)


async def _drop_index_if_exists(
    coll: AsyncCollection[dict[str, Any]], index_name: str
) -> None:
    try:
        await coll.drop_index(index_name)
    except OperationFailure as exc:
        if exc.code == 27:
            return
        raise


async def _ensure_expires_ttl_index(
    coll: AsyncCollection[dict[str, Any]], collection_name: str
) -> None:
    index_name = "expires_at_1"
    try:
        index_info = await coll.index_information()
    except PyMongoError as exc:
        logger.warning(
            "Could not inspect indexes on %s: %s", collection_name, type(exc).__name__
        )
        return

    # Existing TTL index with expected shape.
    for _existing_name, existing_spec in index_info.items():
        if (
            existing_spec.get("key") == [("expires_at", 1)]
            and existing_spec.get("expireAfterSeconds") == 0
        ):
            return

    # Drop non-TTL indexes on expires_at (legacy state).
    for existing_name, existing_spec in index_info.items():
        if (
            existing_spec.get("key") == [("expires_at", 1)]
            and existing_spec.get("expireAfterSeconds") is None
        ):
            try:
                await _drop_index_if_exists(coll, existing_name)
            except PyMongoError as exc:
                logger.warning(
                    "Could not drop legacy non-TTL index '%s' on %s: %s",
                    existing_name,
                    collection_name,
                    type(exc).__name__,
                )
                return

    try:
        await coll.create_index("expires_at", expireAfterSeconds=0, name=index_name)
    except PyMongoError as exc:
        # In multi-worker startup, another worker may have created the TTL index first.
        try:
            refreshed_info = await coll.index_information()
            refreshed_index = refreshed_info.get(index_name, {})
            if refreshed_index.get("expireAfterSeconds") == 0:
                return
        except PyMongoError:
            pass
        logger.warning(
            "Could not ensure TTL index on %s.expires_at: %s",
            collection_name,
            type(exc).__name__,
        )


#  Index Setup (idempotent)
async def ensure_auth_indexes() -> None:
    users = await get_collection(DB_NAME, USERS_COLLECTION)
    await users.create_index("email_lc", unique=True)
    await users.create_index("username_lc", unique=True)

    refresh = await get_collection(DB_NAME, REFRESH_TOKENS_COLLECTION)
    await refresh.create_index("token_hash", unique=True)
    await refresh.create_index("user_id")
    await _ensure_expires_ttl_index(refresh, REFRESH_TOKENS_COLLECTION)

    verify = await get_collection(DB_NAME, VERIFICATION_TOKENS_COLLECTION)
    await verify.create_index("token", unique=True)
    await _ensure_expires_ttl_index(verify, VERIFICATION_TOKENS_COLLECTION)

    reset = await get_collection(DB_NAME, PASSWORD_RESET_TOKENS_COLLECTION)
    await reset.create_index("token", unique=True)
    await _ensure_expires_ttl_index(reset, PASSWORD_RESET_TOKENS_COLLECTION)


#  Utils
def norm(s: str) -> str:
    return s.strip().lower()


def make_access_token(user_id: str) -> str:
    now = int(time.time())
    payload = {
        "sub": user_id,
        "iat": now,
        "exp": now + auth_policy_settings.access_ttl_seconds,
        "iss": auth_policy_settings.jwt_issuer,
    }
    encoded: str = jwt.encode(
        payload, get_jwt_settings().secret.get_secret_value(), algorithm=JWT_ALG
    )
    return encoded


def verify_access_token(token: str, *, locale: str = "en") -> dict[str, Any]:
    try:
        decoded: dict[str, Any] = jwt.decode(
            token,
            get_jwt_settings().secret.get_secret_value(),
            algorithms=[JWT_ALG],
            options={"require_exp": True},
            issuer=auth_policy_settings.jwt_issuer,
        )
        return decoded
    except JWTError:
        raise HTTPException(
            status_code=401,
            detail=_t("auth.invalid_or_expired_access_token", locale),
        ) from None


def make_refresh_token() -> tuple[str, str]:
    tok = secrets.token_urlsafe(32)
    th = hashlib.sha256(tok.encode("utf-8")).hexdigest()
    return tok, th


def make_csrf_token() -> str:
    return secrets.token_urlsafe(16)


async def store_refresh_token(
    user_id: str, token_hash_hex: str, parent_id: str | None = None
) -> str:
    coll = await get_collection(DB_NAME, REFRESH_TOKENS_COLLECTION)
    doc = {
        "user_id": user_id,
        "token_hash": token_hash_hex,
        "created_at": _now_utc(),
        "expires_at": _now_utc()
        + timedelta(seconds=auth_policy_settings.refresh_ttl_seconds),
        "revoked_at": None,
        "parent_id": parent_id,  # backtrace of token chain for revocation
    }
    res = await coll.insert_one(doc)
    return str(res.inserted_id)


async def revoke_refresh_token(token_hash_hex: str) -> None:
    coll = await get_collection(DB_NAME, REFRESH_TOKENS_COLLECTION)
    await coll.update_one(
        {"token_hash": token_hash_hex}, {"$set": {"revoked_at": _now_utc()}}
    )


async def find_refresh(token_hash_hex: str) -> dict[str, Any] | None:
    coll = await get_collection(DB_NAME, REFRESH_TOKENS_COLLECTION)
    result: dict[str, Any] | None = await coll.find_one({"token_hash": token_hash_hex})
    return result


async def revoke_chain_for_user(user_id: str) -> None:
    coll = await get_collection(DB_NAME, REFRESH_TOKENS_COLLECTION)
    await coll.update_many(
        {"user_id": user_id, "revoked_at": None}, {"$set": {"revoked_at": _now_utc()}}
    )


def set_refresh_cookies(
    response: Response, refresh_token: str, csrf_token: str
) -> None:
    same_site = auth_policy_settings.cookie_samesite
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=auth_policy_settings.cookie_secure,
        samesite=same_site,
        domain=auth_policy_settings.cookie_domain,
        path="/",
        max_age=auth_policy_settings.refresh_ttl_seconds,
    )
    response.set_cookie(
        key="csrf_refresh",
        value=csrf_token,
        httponly=False,
        secure=auth_policy_settings.cookie_secure,
        samesite=same_site,
        domain=auth_policy_settings.cookie_domain,
        path="/",
        max_age=auth_policy_settings.refresh_ttl_seconds,
    )


def clear_refresh_cookies(response: Response) -> None:
    for k in ("refresh_token", "csrf_refresh"):
        response.delete_cookie(
            key=k, domain=auth_policy_settings.cookie_domain, path="/"
        )


async def _create_verification_token(user_id: str) -> str:
    token = secrets.token_urlsafe(32)
    coll = await get_collection(DB_NAME, VERIFICATION_TOKENS_COLLECTION)
    await coll.insert_one(
        {
            "user_id": user_id,
            "token": token,
            "purpose": "email_verification",
            "created_at": _now_utc(),
            "expires_at": _now_utc() + datetime.timedelta(minutes=30),
            "used_at": None,
        }
    )
    return token


async def _create_password_reset_token(user_id: str) -> str:
    token = secrets.token_urlsafe(32)
    coll = await get_collection(DB_NAME, PASSWORD_RESET_TOKENS_COLLECTION)
    await coll.insert_one(
        {
            "user_id": user_id,
            "token": token,
            "purpose": "password_reset",
            "created_at": _now_utc(),
            "expires_at": _now_utc() + datetime.timedelta(minutes=30),
            "used_at": None,
        }
    )
    return token


#  Schemas
class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=30)
    email: EmailStr
    password: str = Field(min_length=8, max_length=200)


class LoginIn(BaseModel):
    login: str  # username or email
    password: str


class UserOut(BaseModel):
    id: str
    username: str
    email: EmailStr
    email_verified: bool
    permission_level: int = 0
    portrait_data_url: str | None = None


def user_out(user: dict[str, Any], portrait: bytes | None = None) -> UserOut:
    return UserOut(
        id=str(user["_id"]),
        username=user["username"],
        email=user["email"],
        email_verified=bool(user.get("email_verified", False)),
        permission_level=int(user.get("permission_level") or 0),
        portrait_data_url=portrait_data_url(portrait),
    )


class VerifyEmailRequestIn(BaseModel):
    email: EmailStr


class VerifyEmailConfirmIn(BaseModel):
    token: str


class PasswordResetRequestIn(BaseModel):
    email: EmailStr


class PasswordResetConfirmIn(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=200)


#  Dependency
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
    users = await get_collection(DB_NAME, USERS_COLLECTION)
    if users is None:
        raise HTTPException(status_code=503, detail=_t("auth.db_unavailable", locale))

    user: dict[str, Any] | None = None
    for attempt in range(1, 3):
        with domain_errors():
            try:
                user = await users.find_one(
                    {"_id": ObjectId(user_id)}, {"portrait_data": 0}
                )
                break
            except TRANSIENT_AUTH_MONGO_ERRORS as exc:
                if attempt >= 2:
                    logger.error(
                        "Auth DB lookup failed after retry: %s", type(exc).__name__
                    )
                    raise HTTPException(
                        status_code=503,
                        detail=_t("auth.db_temporarily_unavailable", locale),
                    ) from None
                logger.warning(
                    "Transient auth DB failure, retrying once: %s", type(exc).__name__
                )
                users = await get_collection(DB_NAME, USERS_COLLECTION)
                if users is None:
                    raise HTTPException(
                        status_code=503, detail=_t("auth.db_unavailable", locale)
                    ) from None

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


#  Routes


async def _send_verification_email(to_email: str, token: str, *, locale: str) -> None:
    link = f"{mail_settings.frontend_origin}/verify?token={token}"
    html = f"""
    <p>{_t("auth.verify_email.greeting", locale)}</p>
    <p>{_t("auth.verify_email.intro", locale)}</p>
    <p><a href="{link}">{_t("auth.verify_email.cta", locale)}</a></p>
    <p>{_t("auth.verify_email.valid_for", locale)}</p>
    <p>{_t("auth.verify_email.ignore_hint", locale)}</p>
    <p>{_t("auth.verify_email.signature", locale)}</p>
    """
    if not mail_settings.send_emails:
        print(f"[DEV] Verify link for {to_email}: {link}")
        return

    if mail_settings.api_key is not None:
        resend.api_key = mail_settings.api_key.get_secret_value()
    resend.Emails.send(
        {
            "from": mail_settings.mail_from,
            "to": [to_email],
            "subject": _t("auth.verify_email.subject", locale),
            "html": html,
        }
    )


async def _send_password_reset_email(to_email: str, token: str, *, locale: str) -> None:
    link = f"{mail_settings.frontend_origin}/reset?token={token}"
    if not mail_settings.send_emails:
        print(f"[DEV] Password reset link for {to_email}: {link}")
        return
    html = f"""
    <p>{_t("auth.verify_email.greeting", locale)}</p>
    <p>{_t("auth.password_reset.intro", locale)}</p>
    <p><a href="{link}">{_t("auth.password_reset.cta", locale)}</a></p>
    <p>{_t("auth.verify_email.valid_for", locale)}</p>
    <p>{_t("auth.verify_email.ignore_hint", locale)}</p>
    <p>{_t("auth.verify_email.signature", locale)}</p>
    """
    if mail_settings.api_key is not None:
        resend.api_key = mail_settings.api_key.get_secret_value()
    resend.Emails.send(
        {
            "from": mail_settings.mail_from,
            "to": [to_email],
            "subject": _t("auth.password_reset.subject", locale),
            "html": html,
        }
    )


@router.post("/register", response_model=UserOut)
async def register(payload: RegisterIn, request: Request) -> UserOut:
    locale = resolve_locale(request.headers.get("accept-language"))
    users = await get_collection(DB_NAME, USERS_COLLECTION)
    doc = {
        "username": payload.username,
        "username_lc": norm(payload.username),
        "email": payload.email,
        "email_lc": norm(payload.email),
        "password_hash": ph.hash(payload.password),
        "email_verified": False,
        "created_at": _now_utc(),
        "updated_at": _now_utc(),
    }
    with domain_errors():
        try:
            res = await users.insert_one(doc)
        except DuplicateKeyError:
            raise HTTPException(
                409, detail=_t("auth.username_or_email_exists", locale)
            ) from None

        # send verification email
        user_id = str(res.inserted_id)
        token = await _create_verification_token(user_id)
        await _send_verification_email(payload.email, token, locale=locale)

    return user_out({**doc, "_id": res.inserted_id})


@router.post("/login", response_model=TokenOut)
async def login(payload: LoginIn, response: Response, request: Request) -> TokenOut:
    locale = resolve_locale(request.headers.get("accept-language"))
    users = await get_collection(DB_NAME, USERS_COLLECTION)
    q = {
        "$or": [{"email_lc": norm(payload.login)}, {"username_lc": norm(payload.login)}]
    }
    user = await users.find_one(q)
    if not user:
        raise HTTPException(401, detail=_t("auth.invalid_credentials", locale))
    try:
        ph.verify(user["password_hash"], payload.password)
    except (VerificationError, InvalidHashError):
        raise HTTPException(
            401, detail=_t("auth.invalid_credentials", locale)
        ) from None

    user_id = str(user["_id"])

    access = make_access_token(user_id)
    refresh_plain, refresh_hash = make_refresh_token()
    await store_refresh_token(user_id, refresh_hash)

    csrf_token = make_csrf_token()
    set_refresh_cookies(response, refresh_plain, csrf_token)
    return TokenOut(access_token=access)


@router.post("/refresh", response_model=TokenOut)
async def refresh(
    request: Request,
    response: Response,
    x_csrf_token: str | None = Header(default=None),
) -> TokenOut | JSONResponse:
    locale = resolve_locale(request.headers.get("accept-language"))
    csrf_cookie = request.cookies.get("csrf_refresh")
    if not csrf_cookie or not x_csrf_token or csrf_cookie != x_csrf_token:
        raise HTTPException(403, detail=_t("auth.csrf_check_failed", locale))

    refresh_cookie = request.cookies.get("refresh_token")
    if not refresh_cookie:
        raise HTTPException(401, detail=_t("auth.missing_refresh_cookie", locale))

    refresh_hash = hashlib.sha256(refresh_cookie.encode("utf-8")).hexdigest()
    doc = await find_refresh(refresh_hash)
    expires_at = doc.get("expires_at") if doc else None
    if (
        not doc
        or doc.get("revoked_at") is not None
        or not isinstance(expires_at, datetime.datetime)
        or expires_at < _now_utc()
    ):
        raise HTTPException(401, detail=_t("auth.invalid_refresh", locale))

    user_id = doc["user_id"]
    users = await get_collection(DB_NAME, USERS_COLLECTION)
    db_user = await users.find_one({"_id": ObjectId(user_id)})

    if not db_user:
        resp = JSONResponse(
            status_code=403,
            content={"detail": _t("auth.account_not_authorized", locale)},
        )
        clear_refresh_cookies(resp)
        return resp

    await revoke_refresh_token(refresh_hash)  # Rotation
    new_plain, new_hash = make_refresh_token()
    await store_refresh_token(user_id, new_hash, parent_id=str(doc.get("_id")))

    access = make_access_token(user_id)
    csrf_token = make_csrf_token()
    set_refresh_cookies(response, new_plain, csrf_token)
    return TokenOut(access_token=access)


@router.post("/logout", response_model=AuthSuccess, response_model_exclude_unset=True)
async def logout(request: Request, response: Response) -> AuthSuccess:
    refresh_cookie = request.cookies.get("refresh_token")
    if refresh_cookie:
        rh = hashlib.sha256(refresh_cookie.encode("utf-8")).hexdigest()
        try:
            await revoke_refresh_token(rh)
        except PyMongoError as error:
            logger.warning("Could not revoke refresh token (%s)", type(error).__name__)
    clear_refresh_cookies(response)
    return AuthSuccess.model_validate({"success": True})


@router.get("/me", response_model=UserOut)
async def me(current: dict[str, Any] = Depends(get_current_user)) -> UserOut:
    users = await get_collection(DB_NAME, USERS_COLLECTION)
    portrait = await users.find_one({"_id": current["_id"]}, {"portrait_data": 1})
    return user_out(current, portrait.get("portrait_data") if portrait else None)


@router.post(
    "/verify-email/request",
    response_model=AuthTokenRequestResult,
    response_model_exclude_unset=True,
)
async def verify_email_request(
    payload: VerifyEmailRequestIn, request: Request
) -> AuthTokenRequestResult:
    locale = resolve_locale(request.headers.get("accept-language"))
    users = await get_collection(DB_NAME, USERS_COLLECTION)
    user = await users.find_one({"email_lc": norm(payload.email)})
    # Return success even if user not found or already verified (to avoid info leak)
    if not user:
        return AuthTokenRequestResult.model_validate({"success": True})
    if user.get("email_verified"):
        return AuthTokenRequestResult.model_validate({"success": True})

    token = await _create_verification_token(str(user["_id"]))
    await _send_verification_email(user["email"], token, locale=locale)
    # In dev mode, return token for easy testing
    if not mail_settings.send_emails:
        return AuthTokenRequestResult.model_validate(
            {"success": True, "dev_token": token}
        )
    return AuthTokenRequestResult.model_validate({"success": True})


@router.post(
    "/verify-email/confirm",
    response_model=AuthSuccess,
    response_model_exclude_unset=True,
)
async def verify_email_confirm(
    payload: VerifyEmailConfirmIn, request: Request
) -> AuthSuccess:
    locale = resolve_locale(request.headers.get("accept-language"))
    coll = await get_collection(DB_NAME, VERIFICATION_TOKENS_COLLECTION)
    tok = await coll.find_one({"token": payload.token, "purpose": "email_verification"})
    if (
        (not tok)
        or tok.get("used_at") is not None
        or tok.get("expires_at") < _now_utc()
    ):
        raise HTTPException(400, detail=_t("auth.invalid_or_expired_token", locale))

    users = await get_collection(DB_NAME, USERS_COLLECTION)
    await users.update_one(
        {"_id": ObjectId(tok["user_id"])}, {"$set": {"email_verified": True}}
    )

    await coll.update_one({"_id": tok["_id"]}, {"$set": {"used_at": _now_utc()}})
    return AuthSuccess.model_validate({"success": True})


@router.post(
    "/password-reset/request",
    response_model=AuthTokenRequestResult,
    response_model_exclude_unset=True,
)
async def password_reset_request(
    payload: PasswordResetRequestIn, request: Request
) -> AuthTokenRequestResult:
    locale = resolve_locale(request.headers.get("accept-language"))
    users = await get_collection(DB_NAME, USERS_COLLECTION)
    user = await users.find_one({"email_lc": norm(payload.email)})
    # Return success even if user not found (avoid info leak)
    if not user:
        return AuthTokenRequestResult.model_validate({"success": True})
    token = await _create_password_reset_token(str(user["_id"]))
    await _send_password_reset_email(user["email"], token, locale=locale)
    # In dev mode, return token for testing
    if not mail_settings.send_emails:
        return AuthTokenRequestResult.model_validate(
            {"success": True, "dev_token": token}
        )
    return AuthTokenRequestResult.model_validate({"success": True})


@router.post(
    "/password-reset/confirm",
    response_model=AuthSuccess,
    response_model_exclude_unset=True,
)
async def password_reset_confirm(
    payload: PasswordResetConfirmIn, response: Response, request: Request
) -> AuthSuccess:
    locale = resolve_locale(request.headers.get("accept-language"))
    coll = await get_collection(DB_NAME, PASSWORD_RESET_TOKENS_COLLECTION)
    token = await coll.find_one({"token": payload.token, "purpose": "password_reset"})
    if (
        (not token)
        or token.get("used_at") is not None
        or token.get("expires_at") < _now_utc()
    ):
        raise HTTPException(400, detail=_t("auth.invalid_or_expired_token", locale))

    users = await get_collection(DB_NAME, USERS_COLLECTION)
    user_id = token["user_id"]
    await users.update_one(
        {"_id": ObjectId(user_id)},
        {
            "$set": {
                "password_hash": ph.hash(payload.new_password),
                "updated_at": _now_utc(),
            }
        },
    )

    # Consume reset token
    await coll.update_one({"_id": token["_id"]}, {"$set": {"used_at": _now_utc()}})
    # Revoke all existing refresh tokens for this user
    await revoke_chain_for_user(user_id)
    clear_refresh_cookies(response)

    return AuthSuccess.model_validate({"success": True})
