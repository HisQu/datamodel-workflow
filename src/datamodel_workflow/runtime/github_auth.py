"""GitHub installation authentication and explicit read credential policy."""

from __future__ import annotations

import time
from datetime import datetime, UTC
from pathlib import Path
from threading import Lock

from jose import jwt  # type: ignore[import-untyped]  # python-jose ships no stubs.
from pydantic import SecretStr
import requests

from datamodel_workflow.runtime.settings.deployment import load_github_settings
from datamodel_workflow.runtime.settings.deployment import GitHubSettings

GITHUB_API_URL = "https://api.github.com"
github_settings = load_github_settings()


class GitHubAppAuth:
    def __init__(
        self,
        *,
        app_id: str | None,
        installation_id: str | None,
        private_key: str | SecretStr | None,
        private_key_path: str | None,
        api_url: str = GITHUB_API_URL,
    ) -> None:
        self.app_id = app_id
        self.installation_id = installation_id
        self.private_key = (
            SecretStr(private_key) if isinstance(private_key, str) else private_key
        )
        self.private_key_path = private_key_path
        self.api_url = api_url
        self._installation_token: str | None = None
        self._installation_token_expires_at = 0.0
        self._lock = Lock()

    @classmethod
    def from_settings(cls, settings: GitHubSettings) -> GitHubAppAuth:
        return cls(
            app_id=settings.app_id,
            installation_id=settings.installation_id,
            private_key=settings.private_key,
            private_key_path=settings.private_key_path,
        )

    def is_configured(self) -> bool:
        return bool(
            self.app_id
            and self.installation_id
            and (self.private_key or self.private_key_path)
        )

    def headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.installation_token()}",
            "Accept": "application/vnd.github+json",
        }

    def installation_token(self) -> str:
        """
        Return a valid installation token for the GitHub App, fetching a new one if necessary.
        """
        now = time.time()
        cached_token = self._get_cached_installation_token(now)
        if cached_token:
            return cached_token

        # no valid token available, fetch a new one with a lock to avoid race
        with self._lock:
            now = time.time()
            cached_token = self._get_cached_installation_token(now)
            if cached_token:
                return cached_token

            if not self.installation_id:
                raise RuntimeError("GITHUB_APP_INSTALLATION_ID is not configured.")

            response = requests.post(
                f"{self.api_url}/app/installations/{self.installation_id}/access_tokens",
                headers={
                    "Authorization": f"Bearer {self._create_app_jwt()}",
                    "Accept": "application/vnd.github+json",
                },
                timeout=20,
            )
            response.raise_for_status()
            payload = response.json()
            self._installation_token = payload["token"]
            self._installation_token_expires_at = (
                datetime.strptime(payload["expires_at"], "%Y-%m-%dT%H:%M:%SZ")
                .replace(tzinfo=UTC)
                .timestamp()
                if payload.get("expires_at")
                else now + 3600
            )
            return self._installation_token

    def _get_cached_installation_token(self, now: float) -> str | None:
        # return the cached token if it is still valid and none else
        if self._installation_token and self._installation_token_expires_at - now > 60:
            return self._installation_token
        return None

    def _private_key_value(self) -> str:
        if self.private_key:
            return self.private_key.get_secret_value().replace("\\n", "\n")
        if self.private_key_path:
            return Path(self.private_key_path).read_text(encoding="utf-8")
        raise RuntimeError("GitHub App private key is not configured.")

    def _create_app_jwt(self) -> str:
        if not self.app_id:
            raise RuntimeError("GITHUB_APP_ID is not configured.")

        now = int(time.time())
        payload = {
            "iat": now - 60,
            "exp": now + 540,
            "iss": self.app_id,
        }
        encoded: str = jwt.encode(payload, self._private_key_value(), algorithm="RS256")
        return encoded


_github_auth = GitHubAppAuth.from_settings(github_settings)


def is_github_auth_configured() -> bool:
    return _github_auth.is_configured()


def get_github_write_headers() -> dict[str, str]:
    return _github_auth.headers()


def get_github_read_headers() -> dict[str, str]:
    """Use App auth first, then explicit read credentials or opt-in public access.

    Read credentials are never used by mutation helpers, even if the supplied
    token itself has broader permissions at GitHub.
    """
    if (
        github_settings.read_token or github_settings.public_reads
    ) and not is_github_auth_configured():
        headers = {"Accept": "application/vnd.github+json"}
        if github_settings.read_token:
            headers["Authorization"] = (
                f"Bearer {github_settings.read_token.get_secret_value()}"
            )
        return headers
    return get_github_write_headers()
