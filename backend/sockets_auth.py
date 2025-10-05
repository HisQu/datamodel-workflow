from typing import Optional, Any
from .auth import verify_access_token


async def authenticate(environ: dict[str, Any], auth: Optional[dict[str, Any]]):
    """
    Checks jwt from client auth.token or HTTP_AUTHORIZATION header.
    """
    token = None
    if auth and isinstance(auth, dict):
        token = auth.get("token")
    if not token and "HTTP_AUTHORIZATION" in environ:
        h = environ["HTTP_AUTHORIZATION"]
        if h.lower().startswith("bearer "):
            token = h.split(" ", 1)[1]

    if not token:
        return None  # reject connection

    try:
        claims = verify_access_token(token)  # throws httpexception on failure
        return claims  # {"sub": user_id, ...}
    except Exception:
        return None
