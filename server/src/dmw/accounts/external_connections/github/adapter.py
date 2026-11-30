"""`GitHubAppProvider`: the `ExternalProvider` adapter for a GitHub App (ADR-0035 D4).

- A person connects through the App's authorization code flow with PKCE. Their user token
  shows what they can see; it lasts 8 hours, its refresh token 6 months, and a refresh
  rotates both.
- A fetch gets an installation token minted for exactly one repository ID with
  `contents: read`, from the installation that covers that repository, in whichever
  account or organisation it is (#227). It is kept in memory only, until 5 minutes
  before it expires, and revoked when the binding that used it stops.

Endpoints follow GitHub's REST API, version 2022-11-28. Nothing here decides who may do
what: the service does, before it calls an adapter.
"""

from __future__ import annotations

import asyncio
import base64
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Final, final
from urllib.parse import quote, urlsplit

from pydantic import BaseModel, ConfigDict, SecretStr

from dmw.accounts.external_connections import oauth
from dmw.accounts.external_connections.credentials import repository_not_granted
from dmw.accounts.external_connections.github.repository_writes import GitHubRepositoryWriter
from dmw.accounts.external_connections.model import (
    AuthorizedAccount,
    ProviderCapabilities,
    RemoteRevocation,
    RepositoryAccess,
    RepositoryFacts,
    RepositoryLocator,
    UpstreamAccount,
)
from dmw.accounts.external_connections.provider_port import GrantRefusedError
from dmw.kernel.errors import DmwError
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.provider_http import provider_unavailable
from dmw.kernel.remote_addresses import github_repository

if TYPE_CHECKING:
    from collections.abc import Callable

    from dmw.accounts.external_connections.github.app_jwt import AppJwtSigner
    from dmw.accounts.external_connections.model import TokenSet
    from dmw.kernel.config import GitHubAppSettings
    from dmw.kernel.provider_http import ProviderHttp, ProviderResponse

PROVIDER_NAME: Final = "GitHub"
_API_VERSION: Final = "2022-11-28"
_RENEW_BEFORE_EXPIRY: Final = timedelta(minutes=5)
_GIT_USERNAME: Final = "x-access-token"
_NAME: Final = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
_GRANT_REFUSALS: Final = frozenset(
    {"bad_verification_code", "bad_refresh_token", "invalid_grant", "unauthorized"}
)
"""Token endpoint errors that no retry can mend: the person connects again."""


class _GitHubModel(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)


class _User(_GitHubModel):
    id: int
    login: str


class _Repository(_GitHubModel):
    id: int
    full_name: str
    private: bool


class _Installation(_GitHubModel):
    id: int


class _InstallationToken(_GitHubModel):
    token: SecretStr
    expires_at: datetime


class _App(_GitHubModel):
    slug: str


@dataclass(frozen=True, slots=True)
class _Minted:
    access: RepositoryAccess
    token: SecretStr


@final
class GitHubAppProvider:
    __slots__ = (
        "_client_secret",
        "_http",
        "_install_url",
        "_mint_lock",
        "_minted",
        "_now",
        "_settings",
        "_signer",
    )

    def __init__(
        self,
        settings: GitHubAppSettings,
        *,
        client_secret: SecretStr,
        signer: AppJwtSigner,
        http: ProviderHttp,
        now: Callable[[], datetime],
    ) -> None:
        self._settings = settings
        self._client_secret = client_secret
        self._signer = signer
        self._http = http
        self._now = now
        self._minted: dict[str, _Minted] = {}
        self._mint_lock = asyncio.Lock()
        self._install_url: str | None = None

    @property
    def kind(self) -> str:
        return "github"

    @property
    def instance(self) -> str:
        return urlsplit(self._settings.web_url).netloc.lower()

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(refresh=True, revoke=True, repository_access=True)

    def repository_writer(self) -> GitHubRepositoryWriter:
        """Writes as the App's installation, for a release DMW authorised (ADR-0037 D8)."""
        return GitHubRepositoryWriter(
            api_url=self._settings.api_url, http=self._http, app_jwt=self._app_jwt
        )

    # ------------------------------------------------------------ the person's grant

    def authorization_url(self, *, state: str, code_verifier: str, redirect_uri: str) -> str:
        return oauth.authorization_url(
            f"{self._settings.web_url}/login/oauth/authorize",
            client_id=self._settings.client_id,
            redirect_uri=redirect_uri,
            state=state,
            code_verifier=code_verifier,
        )

    async def complete_authorization(
        self, *, code: str, code_verifier: str, redirect_uri: str
    ) -> AuthorizedAccount:
        tokens = await self._token_request(
            oauth.code_exchange_body(
                code=code,
                redirect_uri=redirect_uri,
                client_id=self._settings.client_id,
                client_secret=self._client_secret.get_secret_value(),
                code_verifier=code_verifier,
            )
        )
        response = await self._api("GET", "/user", bearer=tokens.access_token)
        if response.status != 200:
            raise provider_unavailable(PROVIDER_NAME)
        user = response.parsed(_User, provider=PROVIDER_NAME)
        return AuthorizedAccount(UpstreamAccount(str(user.id), user.login), tokens)

    async def refresh(self, tokens: TokenSet) -> TokenSet:
        if tokens.refresh_token is None:
            raise GrantRefusedError
        return await self._token_request(
            oauth.refresh_body(
                refresh_token=tokens.refresh_token.get_secret_value(),
                client_id=self._settings.client_id,
                client_secret=self._client_secret.get_secret_value(),
            )
        )

    async def revoke(self, tokens: TokenSet) -> RemoteRevocation:
        """Withdraws the person's whole authorization of the App, every token of it."""
        basic = base64.b64encode(
            f"{self._settings.client_id}:{self._client_secret.get_secret_value()}".encode()
        ).decode()
        try:
            response = await self._http.send(
                "DELETE",
                f"{self._settings.api_url}/applications/{quote(self._settings.client_id)}/grant",
                headers={
                    **self._headers(),
                    "Authorization": f"Basic {basic}",
                    "Content-Type": "application/json",
                },
                body=compact_json_text(
                    {"access_token": tokens.access_token.get_secret_value()}
                ).encode(),
            )
        except DmwError:
            return RemoteRevocation.FAILED
        # 404: GitHub no longer knows the current token, so the person withdrew the grant
        # there already, which is what was asked for.
        if response.status in {204, 404}:
            return RemoteRevocation.REVOKED
        return RemoteRevocation.FAILED

    async def installation_url(self) -> str | None:
        if self._install_url is None:
            try:
                response = await self._api("GET", "/app", bearer=self._app_jwt())
            except DmwError:
                return None
            if response.status != 200:
                return None
            slug = response.parsed(_App, provider=PROVIDER_NAME).slug
            self._install_url = f"{self._settings.web_url}/apps/{quote(slug)}/installations/new"
        return self._install_url

    # ------------------------------------------------------------ repositories

    def locate(self, remote: str) -> RepositoryLocator | None:
        return locate_repository(self._settings.web_url, remote)

    async def inspect(
        self, repository: RepositoryLocator, access_token: SecretStr | None
    ) -> RepositoryFacts | None:
        response = await self._api("GET", _repository_path(repository), bearer=access_token)
        if response.status == 401 and access_token is not None:
            raise GrantRefusedError
        moved = response.status in {301, 302, 307}
        if moved and access_token is None:
            # Renamed: anyone may still read it through Git, which follows the redirect, so an
            # anonymous caller cannot tell whether it is hidden (#227, Sol r1 1).
            raise provider_unavailable(PROVIDER_NAME)
        if moved or response.status == 404:
            # Not visible, or renamed: GitHub redirects a renamed repository, and DMW only
            # binds the address the person entered.
            return None
        if response.status != 200:
            raise provider_unavailable(PROVIDER_NAME)
        found = response.parsed(_Repository, provider=PROVIDER_NAME)
        named = github_repository(found.full_name)
        if named is None or RepositoryLocator(repository.host_url, *named).key != repository.key:
            if access_token is None:
                raise provider_unavailable(PROVIDER_NAME)  # renamed, as above
            return None
        return RepositoryFacts(str(found.id), found.full_name, private=found.private)

    async def repository_access(
        self, repository: RepositoryLocator, repository_id: str
    ) -> RepositoryAccess:
        async with self._mint_lock:
            cached = self._minted.get(repository_id)
            if cached is not None and cached.access.expires_at - _RENEW_BEFORE_EXPIRY > self._now():
                return cached.access
            minted = await self._mint(repository, repository_id)
            self._minted[repository_id] = minted
            return minted.access

    async def release_access(self, repository_ids: frozenset[str]) -> None:
        async with self._mint_lock:
            released = [self._minted.pop(key) for key in repository_ids if key in self._minted]
        for minted in released:
            # Best effort: an installation token may revoke itself; it expires within the
            # hour anyway, and the service already refuses every new lease.
            try:
                await self._api("DELETE", "/installation/token", bearer=minted.token)
            except DmwError:
                continue

    async def _mint(self, repository: RepositoryLocator, repository_id: str) -> _Minted:
        found = await self._api(
            "GET", f"{_repository_path(repository)}/installation", bearer=self._app_jwt()
        )
        if found.status == 404:
            # No installation of DMW's App, in whichever account, covers this repository.
            raise repository_not_granted(self.kind, repository.full_name)
        if found.status != 200:
            raise provider_unavailable(PROVIDER_NAME)
        installation = found.parsed(_Installation, provider=PROVIDER_NAME)
        response = await self._api(
            "POST",
            f"/app/installations/{installation.id}/access_tokens",
            bearer=self._app_jwt(),
            json_body=compact_json_text(
                {"repository_ids": [int(repository_id)], "permissions": {"contents": "read"}}
            ),
        )
        if response.status in {403, 404, 422}:
            raise repository_not_granted(self.kind, repository.full_name)
        if response.status != 201:
            raise provider_unavailable(PROVIDER_NAME)
        token = response.parsed(_InstallationToken, provider=PROVIDER_NAME)
        return _Minted(RepositoryAccess(_GIT_USERNAME, token.token, token.expires_at), token.token)

    # ------------------------------------------------------------ HTTP

    def _app_jwt(self) -> SecretStr:
        return SecretStr(self._signer.token(self._now()))

    def _headers(self) -> dict[str, str]:
        return {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": _API_VERSION,
            "User-Agent": "DMW",
        }

    async def _api(
        self,
        method: str,
        path: str,
        *,
        bearer: SecretStr | None,
        json_body: str | None = None,
    ) -> ProviderResponse:
        headers = self._headers()
        if bearer is not None:
            headers["Authorization"] = f"Bearer {bearer.get_secret_value()}"
        if json_body is not None:
            headers["Content-Type"] = "application/json"
        return await self._http.send(
            method,
            f"{self._settings.api_url}{path}",
            headers=headers,
            body=None if json_body is None else json_body.encode(),
        )

    async def _token_request(self, body: bytes) -> TokenSet:
        response = await self._http.send(
            "POST",
            f"{self._settings.web_url}/login/oauth/access_token",
            headers={
                "Accept": "application/json",
                "Content-Type": "application/x-www-form-urlencoded",
                "User-Agent": "DMW",
            },
            body=body,
        )
        if response.status != 200:
            raise provider_unavailable(PROVIDER_NAME)
        answer = response.parsed(oauth.TokenResponse, provider=PROVIDER_NAME)
        if answer.error in _GRANT_REFUSALS:
            raise GrantRefusedError
        tokens = answer.token_set(self._now())
        if tokens is None:
            raise provider_unavailable(PROVIDER_NAME)
        return tokens


def locate_repository(web_url: str, remote: str) -> RepositoryLocator | None:
    """The repository `https://github.com/<owner>/<name>[.git]` names on the host at
    `web_url`; `None` for another host or any other shape (a user, a query, more segments)."""
    parts = urlsplit(remote)
    own = urlsplit(web_url)
    if (
        parts.scheme != own.scheme
        or parts.netloc.lower() != own.netloc.lower()
        or parts.query
        or parts.fragment
    ):
        return None
    named = github_repository(parts.path)
    if named is None or not all(_NAME.fullmatch(segment) for segment in named):
        return None
    if any(segment in {".", ".."} for segment in named):
        return None
    return RepositoryLocator(web_url, named[0], named[1])


def _repository_path(repository: RepositoryLocator) -> str:
    return f"/repos/{quote(repository.owner)}/{quote(repository.name)}"
