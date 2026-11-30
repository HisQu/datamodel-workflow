"""`ExternalProvider`: the port every outside service's adapter implements (ADR-0035 D1).

The service around it decides who may connect, bind and fetch; an adapter only speaks its
provider's protocol. GitHub's App is the first adapter. Another provider, or a broker that
keeps tokens for DMW, is another adapter behind the same operations.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from pydantic import SecretStr

    from dmw.accounts.external_connections.model import (
        AuthorizedAccount,
        ProviderCapabilities,
        RemoteRevocation,
        RepositoryAccess,
        RepositoryFacts,
        RepositoryLocator,
        TokenSet,
    )


class GrantRefusedError(Exception):
    """The provider refused a grant for good (an expired or revoked refresh token, a used
    authorization code). The person has to connect again; retrying cannot help."""


class ExternalProvider(Protocol):
    """Every method that calls the provider raises `DEPENDENCY_UNAVAILABLE` when it does not
    answer usefully; no token, code or response body reaches a log line or an error."""

    @property
    def kind(self) -> str:
        """The adapter, as routes and records name it (`github`)."""
        ...

    @property
    def instance(self) -> str:
        """Which installation of the provider (`github.com`), so two never collide."""
        ...

    @property
    def capabilities(self) -> ProviderCapabilities: ...

    def authorization_url(self, *, state: str, code_verifier: str, redirect_uri: str) -> str:
        """Where to send the person: the authorization code flow with PKCE (S256)."""
        ...

    async def complete_authorization(
        self, *, code: str, code_verifier: str, redirect_uri: str
    ) -> AuthorizedAccount:
        """Exchange the code; the account the tokens belong to. `GrantRefusedError` for a
        code the provider does not accept."""
        ...

    async def refresh(self, tokens: TokenSet) -> TokenSet:
        """New tokens; the old pair is invalid afterwards. `GrantRefusedError` if refused."""
        ...

    async def revoke(self, tokens: TokenSet) -> RemoteRevocation:
        """Withdraw the person's authorization at the provider."""
        ...

    async def installation_url(self) -> str | None:
        """Where a person installs DMW's App on repositories; `None` if there is no such step."""
        ...

    def locate(self, remote: str) -> RepositoryLocator | None:
        """The repository a Git address names on this provider, or `None` for another host."""
        ...

    async def inspect(
        self, repository: RepositoryLocator, access_token: SecretStr | None
    ) -> RepositoryFacts | None:
        """The repository as the token's holder sees it (anonymously without a token);
        `None` if they cannot see it. Anonymously, a renamed repository raises
        `DEPENDENCY_UNAVAILABLE`: whether anyone can read it is not known then."""
        ...

    async def repository_access(
        self, repository: RepositoryLocator, repository_id: str
    ) -> RepositoryAccess:
        """A read-only credential for this one repository and nothing else.
        `PERMISSION_DENIED` if DMW's App is not installed on it."""
        ...

    async def release_access(self, repository_ids: frozenset[str]) -> None:
        """Forget, and revoke where the provider allows, credentials minted for these."""
        ...
