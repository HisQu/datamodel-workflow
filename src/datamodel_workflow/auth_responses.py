"""Public authentication payloads, shared by the server and HTTP client."""

from pydantic import BaseModel


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class AuthSuccess(BaseModel):
    success: bool


class AuthTokenRequestResult(AuthSuccess):
    dev_token: str | None = None
