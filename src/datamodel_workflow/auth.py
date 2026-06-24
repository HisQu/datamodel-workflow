import os
import datetime
import hashlib
import secrets
import logging
from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends, Header, Request, Response
from pydantic import BaseModel, EmailStr, Field
from bson import ObjectId
from jose import jwt, JWTError
from argon2 import PasswordHasher
from fastapi.responses import JSONResponse

import time
import resend

from MongoDBAPI.database_connector import get_collection
from .i18n import resolve_locale, t as _t

try:
    from pymongo.errors import (
        AutoReconnect,
        ConnectionFailure,
        NetworkTimeout,
        ServerSelectionTimeoutError,
        InvalidOperation,
    )

    TRANSIENT_AUTH_MONGO_ERRORS = (
        AutoReconnect,
        ConnectionFailure,
        NetworkTimeout,
        ServerSelectionTimeoutError,
        InvalidOperation,
    )
except Exception:  # pragma: no cover
    TRANSIENT_AUTH_MONGO_ERRORS = tuple()

DB_NAME = os.getenv("MONGO_DB", "UserData")

router = APIRouter()
logger = logging.getLogger(__name__)

# --- Collections
USERS_COLLECTION = os.getenv("USERS_COLLECTION") or os.getenv(
    "USER_COLLECTION", "users"
)
REFRESH_TOKENS_COLLECTION = "refresh_tokens"
VERIFICATION_TOKENS_COLLECTION = "verification_tokens"
PASSWORD_RESET_TOKENS_COLLECTION = "password_reset_tokens"

# --- Settings
JWT_SECRET = os.getenv("JWT_SECRET", "please-change-me")
JWT_ALG = "HS256"
ACCESS_TTL_SECONDS = int(os.getenv("ACCESS_TTL_SECONDS", "900"))
REFRESH_TTL_SECONDS = int(os.getenv("REFRESH_TTL_SECONDS", "1209600"))
COOKIE_DOMAIN = os.getenv("COOKIE_DOMAIN", "datamodel.hisqu.de")
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "true").lower() == "true"
COOKIE_SAMESITE = os.getenv("COOKIE_SAMESITE", "lax").lower()  # 'lax'|'strict'|'none'
ISSUER = os.getenv("JWT_ISSUER", "datamodel.hisqu.de")

# --- Email
RESEND_API_KEY = os.getenv("RESEND_API_KEY")
SEND_EMAILS = os.getenv("SEND_EMAILS", "false").lower() == "true"
MAIL_FROM = os.getenv("MAIL_FROM", "noreply@hisqu.de")
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:3000")

ph = PasswordHasher()
if RESEND_API_KEY:
    resend.api_key = RESEND_API_KEY


def _now_utc():
    return datetime.datetime.utcnow().replace(tzinfo=None)


async def _drop_index_if_exists(coll, index_name: str):
    try:
        await coll.drop_index(index_name)
    except Exception as exc:
        message = str(exc).lower()
        if "indexnotfound" in message or "index not found" in message:
            return
        raise


async def _ensure_expires_ttl_index(coll, collection_name: str):
    index_name = "expires_at_1"
    try:
        index_info = await coll.index_information()
    except Exception as exc:
        logger.warning("Could not inspect indexes on %s: %s", collection_name, exc)
        return

    # Existing TTL index with expected shape.
    for existing_name, existing_spec in index_info.items():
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
            except Exception as exc:
                logger.warning(
                    "Could not drop legacy non-TTL index '%s' on %s: %s",
                    existing_name,
                    collection_name,
                    exc,
                )
                return

    try:
        await coll.create_index("expires_at", expireAfterSeconds=0, name=index_name)
    except Exception as exc:
        # In multi-worker startup, another worker may have created the TTL index first.
        try:
            refreshed_info = await coll.index_information()
            refreshed_index = refreshed_info.get(index_name, {})
            if refreshed_index.get("expireAfterSeconds") == 0:
                return
        except Exception:
            pass
        logger.warning(
            "Could not ensure TTL index on %s.expires_at: %s",
            collection_name,
            exc,
        )


#  Index Setup (idempotent)
async def ensure_auth_indexes():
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
        "exp": now + ACCESS_TTL_SECONDS,
        "iss": ISSUER,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALG)


def verify_access_token(token: str, *, locale: str = "en") -> dict:
    try:
        decoded = jwt.decode(
            token,
            JWT_SECRET,
            algorithms=[JWT_ALG],
            options={"require_exp": True},
            issuer=ISSUER,
        )
        # print(f"DEBUG: Token decoded successfully: {decoded}")
        return decoded
    except JWTError:
        # print(f"DEBUG: JWT decode error: {e}")
        # print(f"DEBUG: Token: {token[:50]}...")
        # print(f"DEBUG: Secret: {JWT_SECRET[:10]}...")
        # print(f"DEBUG: Expected issuer: {ISSUER}")
        raise HTTPException(
            status_code=401,
            detail=_t("auth.invalid_or_expired_access_token", locale),
        )


def make_refresh_token() -> tuple[str, str]:
    tok = secrets.token_urlsafe(32)
    th = hashlib.sha256(tok.encode("utf-8")).hexdigest()
    return tok, th


def make_csrf_token() -> str:
    return secrets.token_urlsafe(16)


async def store_refresh_token(
    user_id: str, token_hash_hex: str, parent_id: Optional[str] = None
):
    coll = await get_collection(DB_NAME, REFRESH_TOKENS_COLLECTION)
    doc = {
        "user_id": user_id,
        "token_hash": token_hash_hex,
        "created_at": _now_utc(),
        "expires_at": _now_utc() + timedelta(seconds=REFRESH_TTL_SECONDS),
        "revoked_at": None,
        "parent_id": parent_id,  # backtrace of token chain for revocation
    }
    res = await coll.insert_one(doc)
    return str(res.inserted_id)


async def revoke_refresh_token(token_hash_hex: str):
    coll = await get_collection(DB_NAME, REFRESH_TOKENS_COLLECTION)
    await coll.update_one(
        {"token_hash": token_hash_hex}, {"$set": {"revoked_at": _now_utc()}}
    )


async def find_refresh(token_hash_hex: str):
    coll = await get_collection(DB_NAME, REFRESH_TOKENS_COLLECTION)
    return await coll.find_one({"token_hash": token_hash_hex})


async def revoke_chain_for_user(user_id: str):
    coll = await get_collection(DB_NAME, REFRESH_TOKENS_COLLECTION)
    await coll.update_many(
        {"user_id": user_id, "revoked_at": None}, {"$set": {"revoked_at": _now_utc()}}
    )


def set_refresh_cookies(response: Response, refresh_token: str, csrf_token: str):
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        domain=COOKIE_DOMAIN,
        path="/",
        max_age=REFRESH_TTL_SECONDS,
    )
    response.set_cookie(
        key="csrf_refresh",
        value=csrf_token,
        httponly=False,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        domain=COOKIE_DOMAIN,
        path="/",
        max_age=REFRESH_TTL_SECONDS,
    )


def clear_refresh_cookies(response: Response):
    for k in ("refresh_token", "csrf_refresh"):
        response.delete_cookie(key=k, domain=COOKIE_DOMAIN, path="/")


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


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    id: str
    username: str
    email: EmailStr
    email_verified: bool
    permission_level: int = 0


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
    request: Request, Authorization: Optional[str] = Header(default=None)
):
    locale = resolve_locale(request.headers.get("accept-language"))
    # print(f"DEBUG: Authorization header: {Authorization}")
    if not Authorization or not Authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=401, detail=_t("auth.missing_bearer_token", locale)
        )
    token = Authorization.split(" ", 1)[1]
    # print(f"DEBUG: Extracted token: {token[:50]}...")
    claims = verify_access_token(token, locale=locale)
    user_id = claims.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=401, detail=_t("auth.invalid_token_no_sub", locale)
        )
    users = await get_collection(DB_NAME, USERS_COLLECTION)
    if users is None:
        raise HTTPException(status_code=503, detail=_t("auth.db_unavailable", locale))

    user = None
    for attempt in range(1, 3):
        try:
            user = await users.find_one({"_id": ObjectId(user_id)})
            break
        except TRANSIENT_AUTH_MONGO_ERRORS as exc:
            if attempt >= 2:
                logger.error("Auth DB lookup failed after retry: %s", exc)
                raise HTTPException(
                    status_code=503,
                    detail=_t("auth.db_temporarily_unavailable", locale),
                )
            logger.warning("Transient auth DB failure, retrying once: %s", exc)
            users = await get_collection(DB_NAME, USERS_COLLECTION)
            if users is None:
                raise HTTPException(
                    status_code=503, detail=_t("auth.db_unavailable", locale)
                )
        except Exception as exc:
            logger.error("Unexpected auth DB failure: %s", exc)
            raise HTTPException(
                status_code=500, detail=_t("auth.backend_error", locale)
            )

    if not user:
        raise HTTPException(status_code=401, detail=_t("auth.user_not_found", locale))
    return user


async def get_authorized_user(request: Request, user=Depends(get_current_user)):
    """Like get_current_user but also checks permission_level >= 1"""
    locale = resolve_locale(request.headers.get("accept-language"))
    if user.get("permission_level", 0) < 1:
        raise HTTPException(
            status_code=403, detail=_t("auth.account_not_authorized", locale)
        )
    return user


async def get_authorized_root_user(
    request: Request,
    user=Depends(get_current_user),
):
    """Like get_current_user but checks permission_level >= 2 for root-specific actions."""
    locale = resolve_locale(request.headers.get("accept-language"))
    if int(user.get("permission_level") or 0) < 2:
        raise HTTPException(
            status_code=403,
            detail=_t("auth.root_not_authorized", locale),
        )
    return user


#  Routes


async def _send_verification_email(to_email: str, token: str, *, locale: str):
    link = f"{FRONTEND_ORIGIN}/verify?token={token}"
    html = f"""
    <p>{_t("auth.verify_email.greeting", locale)}</p>
    <p>{_t("auth.verify_email.intro", locale)}</p>
    <p><a href="{link}">{_t("auth.verify_email.cta", locale)}</a></p>
    <p>{_t("auth.verify_email.valid_for", locale)}</p>
    <p>{_t("auth.verify_email.ignore_hint", locale)}</p>
    <p>{_t("auth.verify_email.signature", locale)}</p>
    """
    if not SEND_EMAILS:
        print(f"[DEV] Verify link for {to_email}: {link}")
        return

    resend.Emails.send(
        {
            "from": MAIL_FROM,
            "to": [to_email],
            "subject": _t("auth.verify_email.subject", locale),
            "html": html,
        }
    )


async def _send_password_reset_email(to_email: str, token: str, *, locale: str):
    link = f"{FRONTEND_ORIGIN}/reset?token={token}"
    if not SEND_EMAILS:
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
    resend.Emails.send(
        {
            "from": MAIL_FROM,
            "to": [to_email],
            "subject": _t("auth.password_reset.subject", locale),
            "html": html,
        }
    )


@router.post("/register", response_model=UserOut)
async def register(payload: RegisterIn, request: Request):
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
    try:
        res = await users.insert_one(doc)

        # send verification email
        user_id = str(res.inserted_id)
        token = await _create_verification_token(user_id)
        await _send_verification_email(doc["email"], token, locale=locale)

    except Exception as e:
        if "duplicate key" in str(e).lower():
            raise HTTPException(409, detail=_t("auth.username_or_email_exists", locale))
        raise
    return UserOut(
        id=str(res.inserted_id),
        username=doc["username"],
        email=doc["email"],
        email_verified=doc["email_verified"],
        permission_level=int(doc.get("permission_level", 0)),
    )


@router.post("/login", response_model=TokenOut)
async def login(payload: LoginIn, response: Response, request: Request):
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
    except Exception:
        raise HTTPException(401, detail=_t("auth.invalid_credentials", locale))

    user_id = str(user["_id"])

    if int(user.get("permission_level") or 0) < 1:
        resp = JSONResponse(
            status_code=403,
            content={"detail": _t("auth.account_not_authorized", locale)},
        )
        clear_refresh_cookies(resp)  # clears any stale cookies too
        return resp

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
    x_csrf_token: Optional[str] = Header(default=None),
):
    locale = resolve_locale(request.headers.get("accept-language"))
    csrf_cookie = request.cookies.get("csrf_refresh")
    if not csrf_cookie or not x_csrf_token or csrf_cookie != x_csrf_token:
        raise HTTPException(403, detail=_t("auth.csrf_check_failed", locale))

    refresh_cookie = request.cookies.get("refresh_token")
    if not refresh_cookie:
        raise HTTPException(401, detail=_t("auth.missing_refresh_cookie", locale))

    refresh_hash = hashlib.sha256(refresh_cookie.encode("utf-8")).hexdigest()
    doc = await find_refresh(refresh_hash)
    if (
        not doc
        or doc.get("revoked_at") is not None
        or doc.get("expires_at") < _now_utc()
    ):
        raise HTTPException(401, detail=_t("auth.invalid_refresh", locale))

    user_id = doc["user_id"]
    users = await get_collection(DB_NAME, USERS_COLLECTION)
    db_user = await users.find_one({"_id": ObjectId(user_id)})

    if (not db_user) or int(db_user.get("permission_level") or 0) < 1:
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


@router.post("/logout")
async def logout(request: Request, response: Response):
    refresh_cookie = request.cookies.get("refresh_token")
    if refresh_cookie:
        rh = hashlib.sha256(refresh_cookie.encode("utf-8")).hexdigest()
        try:
            await revoke_refresh_token(rh)
        except Exception:
            pass
    clear_refresh_cookies(response)
    return {"success": True}


@router.get("/me", response_model=UserOut)
async def me(current=Depends(get_current_user)):
    return UserOut(
        id=str(current["_id"]),
        username=current["username"],
        email=current["email"],
        email_verified=bool(current.get("email_verified", False)),
        permission_level=int(current.get("permission_level") or 0),
    )


@router.post("/verify-email/request")
async def verify_email_request(payload: VerifyEmailRequestIn, request: Request):
    locale = resolve_locale(request.headers.get("accept-language"))
    users = await get_collection(DB_NAME, USERS_COLLECTION)
    user = await users.find_one({"email_lc": norm(payload.email)})
    # Return success even if user not found or already verified (to avoid info leak)
    if not user:
        return {"success": True}
    if user.get("email_verified"):
        return {"success": True}

    token = await _create_verification_token(str(user["_id"]))
    await _send_verification_email(user["email"], token, locale=locale)
    # In dev mode, return token for easy testing
    if not SEND_EMAILS:
        return {"success": True, "dev_token": token}
    return {"success": True}


@router.post("/verify-email/confirm")
async def verify_email_confirm(payload: VerifyEmailConfirmIn, request: Request):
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
    return {"success": True}


@router.post("/password-reset/request")
async def password_reset_request(payload: PasswordResetRequestIn, request: Request):
    locale = resolve_locale(request.headers.get("accept-language"))
    users = await get_collection(DB_NAME, USERS_COLLECTION)
    user = await users.find_one({"email_lc": norm(payload.email)})
    # Return success even if user not found (avoid info leak)
    if not user:
        return {"success": True}
    token = await _create_password_reset_token(str(user["_id"]))
    await _send_password_reset_email(user["email"], token, locale=locale)
    # In dev mode, return token for testing
    if not SEND_EMAILS:
        return {"success": True, "dev_token": token}
    return {"success": True}


@router.post("/password-reset/confirm")
async def password_reset_confirm(
    payload: PasswordResetConfirmIn, response: Response, request: Request
):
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

    return {"success": True}


# Dummy cookie
# export JAR=cookiejar.txt
# rm -f "$JAR"

# Register
# curl -i -X POST "http://localhost:8000/auth/register" \
#   -H "Content-Type: application/json" \
#   -d '{"username":"alice","email":"alice@example.com","password":"testpass123"}'

# Login
# curl -i -c "$JAR" -X POST "http://localhost:8000/auth/login" \
#   -H "Content-Type: application/json" \
#   -d '{"login":"alice","password":"testpass123"}'

# Use proteted endpoint
# curl -i -b "$JAR" -X GET "http://localhost:8000/api/regest/10300057" \
#   -H "Authorization: Bearer <token>"

# curl -i -b "$JAR" -X GET "http://localhost:8000/auth/me" \
#   -H "Authorization: Bearer <token>"

# Refresh
# CSRF=$(awk '$6=="csrf_refresh" {print $7}' "$JAR")
# echo "CSRF: $CSRF"
# NEW_ACCESS=$(curl -s -i -b "$JAR" -c "$JAR" -X POST "http://localhost:8000/auth/refresh" \
#   -H "x-csrf-token: $CSRF" \
#   | tail -n1 | jq -r .access_token)
# echo "NEW_ACCESS: ${NEW_ACCESS:0:40}..."

# Verify Email Request
# curl -s -X POST "$BASE_URL/auth/verify-email/request" \
#   -H "Content-Type: application/json" \
#   -d '{"email":"alice@example.com"}' | tee /tmp/verify_req.json

# VTOK=$(jq -r '.dev_token // empty' /tmp/verify_req.json)

# Confirm (in production, user clicks link in email)
# curl -i -X POST "$BASE_URL/auth/verify-email/confirm" \
#   -H "Content-Type: application/json" \
#   -d "{\"token\":\"$VTOK\"}"

# Logout
# curl -i -b "$JAR" -c "$JAR" -X POST "http://localhost:8000/auth/logout"
