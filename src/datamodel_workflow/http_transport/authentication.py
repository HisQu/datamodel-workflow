"""Authentication HTTP payloads and pure public user projection."""

from typing import Any

from pydantic import BaseModel, EmailStr, Field

from datamodel_workflow.profile_portrait import portrait_data_url


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class AuthSuccess(BaseModel):
    success: bool


class AuthTokenRequestResult(AuthSuccess):
    dev_token: str | None = None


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


class PasswordResetRequestIn(VerifyEmailRequestIn):
    pass


class PasswordResetConfirmIn(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=200)
