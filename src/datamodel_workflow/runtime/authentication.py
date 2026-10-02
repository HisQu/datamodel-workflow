"""Mongo account/session storage, signing, password hashing and mail adapters."""

import datetime
import secrets
import logging
from datetime import timedelta
from typing import Any, Literal
from dataclasses import dataclass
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

from bson import ObjectId
from jose import jwt, JWTError  # type: ignore[import-untyped]  # python-jose ships no stubs.
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError

import time
import resend

from MongoDBAPI.database_connector import get_collection
from ..core.content_hash import utf8_sha256
from datamodel_workflow.runtime.settings.deployment import (
    get_jwt_settings,
    load_auth_policy_settings,
    load_database_settings,
    load_mail_settings,
)
from ..i18n import t as _t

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

logger = logging.getLogger(__name__)

# --- Collections
USERS_COLLECTION = database_settings.users_collection
REFRESH_TOKENS_COLLECTION = "refresh_tokens"
VERIFICATION_TOKENS_COLLECTION = "verification_tokens"
PASSWORD_RESET_TOKENS_COLLECTION = "password_reset_tokens"

# --- Settings
JWT_ALG = "HS256"

# --- Email
ph = PasswordHasher()


def capture_auth_timestamp() -> datetime.datetime:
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


async def ensure_auth_indexes() -> None:
    users = await get_collection(DB_NAME, USERS_COLLECTION)
    await users.create_index("email_lc", unique=True)
    await users.create_index("username_lc", unique=True)

    refresh = await get_collection(DB_NAME, REFRESH_TOKENS_COLLECTION)
    await refresh.create_index("token_hash", unique=True)
    await refresh.create_index("user_id")
    await _ensure_expires_ttl_index(refresh, REFRESH_TOKENS_COLLECTION)

    for name in (VERIFICATION_TOKENS_COLLECTION, PASSWORD_RESET_TOKENS_COLLECTION):
        challenge = await get_collection(DB_NAME, name)
        await challenge.create_index("token", unique=True)
        await _ensure_expires_ttl_index(challenge, name)


def normalize_account_identifier(s: str) -> str:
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


def verify_access_token(token: str) -> dict[str, Any]:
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
        raise InvalidAccessToken from None


def make_refresh_token() -> tuple[str, str]:
    tok = secrets.token_urlsafe(32)
    th = utf8_sha256(tok)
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
        "created_at": capture_auth_timestamp(),
        "expires_at": capture_auth_timestamp()
        + timedelta(seconds=auth_policy_settings.refresh_ttl_seconds),
        "revoked_at": None,
        "parent_id": parent_id,  # backtrace of token chain for revocation
    }
    res = await coll.insert_one(doc)
    return str(res.inserted_id)


async def revoke_refresh_token(token_hash_hex: str) -> None:
    coll = await get_collection(DB_NAME, REFRESH_TOKENS_COLLECTION)
    await coll.update_one(
        {"token_hash": token_hash_hex},
        {"$set": {"revoked_at": capture_auth_timestamp()}},
    )


async def find_refresh(token_hash_hex: str) -> dict[str, Any] | None:
    coll = await get_collection(DB_NAME, REFRESH_TOKENS_COLLECTION)
    result: dict[str, Any] | None = await coll.find_one({"token_hash": token_hash_hex})
    return result


async def revoke_chain_for_user(user_id: str) -> None:
    coll = await get_collection(DB_NAME, REFRESH_TOKENS_COLLECTION)
    await coll.update_many(
        {"user_id": user_id, "revoked_at": None},
        {"$set": {"revoked_at": capture_auth_timestamp()}},
    )


class InvalidAccessToken(RuntimeError):
    """The supplied token is not valid under the configured signing contract."""


class AccountAlreadyExists(RuntimeError):
    """The database rejected a duplicate username or email."""


class AuthenticationUnavailable(RuntimeError):
    """A lookup failed with a known outage; the message names its locale key."""


@dataclass
class UserStore:
    _collection: AsyncCollection[dict[str, Any]]

    @property
    def available(self) -> bool:
        return self._collection is not None

    async def insert_user(self, document: dict[str, Any]) -> dict[str, Any]:
        try:
            result = await self._collection.insert_one(document)
        except DuplicateKeyError:
            raise AccountAlreadyExists from None
        return {**document, "_id": result.inserted_id}

    async def authenticate_user(
        self, login: str, password: str
    ) -> dict[str, Any] | None:
        user = await self._collection.find_one(
            {
                "$or": [
                    {"email_lc": normalize_account_identifier(login)},
                    {"username_lc": normalize_account_identifier(login)},
                ]
            }
        )
        if user:
            try:
                ph.verify(user["password_hash"], password)
            except (VerificationError, InvalidHashError):
                return None
        return user

    async def load_authenticated_user(self, user_id: str) -> dict[str, Any] | None:
        for attempt in range(1, 3):
            try:
                return await self._collection.find_one(
                    {"_id": ObjectId(user_id)}, {"portrait_data": 0}
                )
            except TRANSIENT_AUTH_MONGO_ERRORS as exc:
                if attempt >= 2:
                    logger.error(
                        "Auth DB lookup failed after retry: %s", type(exc).__name__
                    )
                    raise AuthenticationUnavailable(
                        "auth.db_temporarily_unavailable"
                    ) from None
                logger.warning(
                    "Transient auth DB failure, retrying once: %s", type(exc).__name__
                )
                self._collection = await get_collection(DB_NAME, USERS_COLLECTION)
                if not self.available:
                    raise AuthenticationUnavailable("auth.db_unavailable") from None
        return None

    async def load_by_id(self, user_id: str) -> dict[str, Any] | None:
        return await self._collection.find_one({"_id": ObjectId(user_id)})

    async def load_by_email(self, email: str) -> dict[str, Any] | None:
        return await self._collection.find_one(
            {"email_lc": normalize_account_identifier(email)}
        )

    async def load_portrait(self, user_id: object) -> bytes | None:
        portrait = await self._collection.find_one(
            {"_id": user_id}, {"portrait_data": 1}
        )
        return portrait.get("portrait_data") if portrait else None

    async def verify_email(self, user_id: str) -> None:
        await self._collection.update_one(
            {"_id": ObjectId(user_id)}, {"$set": {"email_verified": True}}
        )

    async def reset_password(self, user_id: str, password: str) -> None:
        await self._collection.update_one(
            {"_id": ObjectId(user_id)},
            {
                "$set": {
                    "password_hash": ph.hash(password),
                    "updated_at": capture_auth_timestamp(),
                }
            },
        )


async def load_user_store() -> UserStore:
    return UserStore(await get_collection(DB_NAME, USERS_COLLECTION))


def prepare_registration(username: str, email: str, password: str) -> dict[str, Any]:
    return {
        "username": username,
        "username_lc": normalize_account_identifier(username),
        "email": email,
        "email_lc": normalize_account_identifier(email),
        "password_hash": ph.hash(password),
        "email_verified": False,
        "created_at": capture_auth_timestamp(),
        "updated_at": capture_auth_timestamp(),
    }


type ChallengePurpose = Literal["email_verification", "password_reset"]
CHALLENGE_COLLECTIONS: dict[ChallengePurpose, str] = {
    "email_verification": VERIFICATION_TOKENS_COLLECTION,
    "password_reset": PASSWORD_RESET_TOKENS_COLLECTION,
}


@dataclass
class ChallengeStore:
    _collection: AsyncCollection[dict[str, Any]]
    purpose: ChallengePurpose

    async def load_token(self, token: str) -> dict[str, Any] | None:
        return await self._collection.find_one(
            {"token": token, "purpose": self.purpose}
        )

    async def consume_token(self, token_id: object) -> None:
        await self._collection.update_one(
            {"_id": token_id}, {"$set": {"used_at": capture_auth_timestamp()}}
        )


async def load_challenge_store(purpose: ChallengePurpose) -> ChallengeStore:
    return ChallengeStore(
        await get_collection(DB_NAME, CHALLENGE_COLLECTIONS[purpose]), purpose
    )


async def create_account_challenge(user_id: str, purpose: ChallengePurpose) -> str:
    token = secrets.token_urlsafe(32)
    coll = await get_collection(DB_NAME, CHALLENGE_COLLECTIONS[purpose])
    await coll.insert_one(
        {
            "user_id": user_id,
            "token": token,
            "purpose": purpose,
            "created_at": capture_auth_timestamp(),
            "expires_at": capture_auth_timestamp() + datetime.timedelta(minutes=30),
            "used_at": None,
        }
    )
    return token


async def try_revoke_refresh_token(token_hash_hex: str) -> None:
    try:
        await revoke_refresh_token(token_hash_hex)
    except PyMongoError as error:
        logger.warning("Could not revoke refresh token (%s)", type(error).__name__)


def send_account_email(to_email: str, subject: str, html: str) -> None:
    if mail_settings.api_key is not None:
        resend.api_key = mail_settings.api_key.get_secret_value()
    resend.Emails.send(
        {
            "from": mail_settings.mail_from,
            "to": [to_email],
            "subject": subject,
            "html": html,
        }
    )


async def send_verification_email(to_email: str, token: str, *, locale: str) -> None:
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

    send_account_email(to_email, _t("auth.verify_email.subject", locale), html)


async def send_password_reset_email(to_email: str, token: str, *, locale: str) -> None:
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
    send_account_email(to_email, _t("auth.password_reset.subject", locale), html)
