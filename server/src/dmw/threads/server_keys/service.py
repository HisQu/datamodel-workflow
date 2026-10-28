"""Server keys and key-use grants, and one server host per active grant (ADR-0023).

Built provisionally, awaiting acceptance of ADR-0023: it decides who may run model turns
on the installation's keys. The API layer checks that the actor is an account
administrator (`Action.MANAGE_SERVER_KEYS`) before calling the writes here.

Without a readable key-encryption key or a GTA command, server keys are off: listing
works, writes raise `DEPENDENCY_UNAVAILABLE`, and the rest of the server runs.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ConnectorId, generate_uuid7
from dmw.threads.protocol.capabilities import ApiKind
from dmw.threads.server_keys.device_keys import DeviceKey
from dmw.threads.server_keys.grants import (
    Budget,
    GrantEvent,
    GrantKind,
    GrantState,
    KeyState,
    budget_period,
)
from dmw.threads.server_keys.gta_client import GtaCallError, GtaRoute
from dmw.threads.server_keys.hosts import ServerKeyHosts
from dmw.threads.server_keys.model import (
    GrantUsage,
    ServerKey,
    ServerKeyGrant,
    device_key_associated_data,
    server_key_associated_data,
)
from dmw.threads.server_keys.report import GTA_PROVIDERS, listed_models_and_facts

if TYPE_CHECKING:
    import uuid
    from datetime import datetime

    from pydantic import SecretStr

    from dmw.kernel.ids import UserId
    from dmw.kernel.secret_vault import SealedSecret

SERVER_HOST_LABEL: Final = "DMW server"


@dataclass(frozen=True, slots=True, kw_only=True)
class GrantTermsRequest:
    """What an administrator sets on a grant; `None` routes: every route."""

    routes: list[str] | None
    budget: Budget
    expires_at: datetime | None


def _not_found(*, kind: str) -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND, f"No {kind} has this ID.", details={"resource_kind": kind}
    )


def _conflict() -> DmwError:
    return DmwError(
        ErrorCode.ILLEGAL_STATE_TRANSITION, "The record changed meanwhile; load it again."
    )


def key_fingerprint(api_key: str) -> str:
    """Names a key for GTA's capability cache without revealing it: one-way, 128 bits."""
    digest = hashlib.sha256(f"dmw-server/gta-key\0{api_key}".encode()).hexdigest()[:32]
    return f"sha256:{digest}"


@final
class ServerKeys(ServerKeyHosts):
    __slots__ = ()

    # ------------------------------------------------------------ keys

    async def list_keys(self) -> list[ServerKey]:
        return await self._keys.list_all()

    async def serves_participants(self, connector_id: ConnectorId) -> bool:
        """Whether `connector_id` is a server host: it runs any participant's turns on
        administrator-held keys, each charged to its causer (ADR-0023; R2's declared shared
        route). A PC's connector is not one."""
        return self.available and await self._grants.of_connector(connector_id.value) is not None

    async def host_pays_routes(self, connector_id: ConnectorId) -> frozenset[str]:
        """The routes of the server host `connector_id` on which a Thread's host may pay for
        other participants: the active keys an administrator allowed it for (ADR-0023).
        Empty for any other connector."""
        if not await self.serves_participants(connector_id):
            return frozenset()
        return frozenset(
            key.route_id
            for key in await self._keys.list_all()
            if key.state is KeyState.ACTIVE and key.host_pays_allowed
        )

    async def add_key(  # noqa: PLR0913 - the fields of one key
        self,
        *,
        added_by: UserId,
        route_id: str,
        api: ApiKind,
        base_url: str | None,
        trial_allowed: bool,
        host_pays_allowed: bool,
        api_key: SecretStr,
    ) -> ServerKey:
        """Store a key once GTA's model listing with it succeeded (PR-2)."""
        vault, _ = self._require()
        if await self._keys.active_by_route(route_id) is not None:
            raise DmwError(
                ErrorCode.RESOURCE_ALREADY_EXISTS,
                "An active server key has this route name; revoke it first.",
                details={"route_id": route_id},
            )
        if (api is ApiKind.OPENAI_COMPATIBLE) != (base_url is not None):
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "An OpenAI-compatible key needs a base URL; the others take none.",
                details={"field": "base_url"},
            )
        secret = api_key.get_secret_value()
        fingerprint = key_fingerprint(secret)
        self._candidates[route_id] = GtaRoute(
            route_id=route_id,
            provider=GTA_PROVIDERS[api],
            base_url=base_url,
            key_fingerprint=fingerprint,
        )
        try:
            discovered = await self._gateway.call(
                "capabilities.discover",
                {"route_id": route_id, "force": True, "credentials": {"api_key": secret}},
                timeout_seconds=self._settings.request_timeout_seconds,
            )
        except GtaCallError as error:
            raise DmwError(
                ErrorCode.PROVIDER_AUTHENTICATION_FAILED
                if error.gta_code == "authentication"
                else ErrorCode.PROVIDER_REQUEST_FAILED,
                f"The provider did not list models with this key ({error.gta_code}).",
                details={"gta_code": error.gta_code},
            ) from None
        finally:
            self._candidates.pop(route_id, None)
        key_id, now = generate_uuid7(), self._now()
        models, facts = listed_models_and_facts(route_id, discovered, now)
        stored = ServerKey(
            key_id=key_id,
            route_id=route_id,
            api=api.value,
            base_url=base_url,
            trial_allowed=trial_allowed,
            host_pays_allowed=host_pays_allowed,
            models=models,
            facts=facts,
            hint=secret[-4:],
            key_fingerprint=fingerprint,
            sealed=vault.seal(secret, server_key_associated_data(str(key_id))),
            state=KeyState.ACTIVE,
            added_by=added_by.value,
            added_at=now,
            revoked_at=None,
        )
        del secret
        if not await self._keys.insert(stored):
            raise DmwError(
                ErrorCode.RESOURCE_ALREADY_EXISTS,
                "An active server key has this route name.",
                details={"route_id": route_id},
            )
        await self.sync_hosts()
        return stored

    async def change_key(
        self, key_id: uuid.UUID, *, trial_allowed: bool, host_pays_allowed: bool
    ) -> ServerKey:
        """Whether trials may use the key, and whether its provider lets a host pay for
        others' turns (an administrator's reading of the terms; off by default)."""
        key = await self._keys.find(key_id)
        if key is None:
            raise _not_found(kind="server_key")
        if not await self._keys.change_flags(
            key, trial_allowed=trial_allowed, host_pays_allowed=host_pays_allowed
        ):
            raise _conflict()
        await self.sync_hosts()
        changed = await self._keys.find(key_id)
        if changed is None:
            raise _not_found(kind="server_key")
        return changed

    async def revoke_key(self, key_id: uuid.UUID) -> ServerKey:
        key = await self._keys.find(key_id)
        if key is None:
            raise _not_found(kind="server_key")
        if not await self._keys.revoke(key, self._now()):
            raise _conflict()
        await self.sync_hosts()
        revoked = await self._keys.find(key_id)
        if revoked is None:
            raise _not_found(kind="server_key")
        return revoked

    # ------------------------------------------------------------ grants

    async def list_grants(self) -> list[ServerKeyGrant]:
        return await self._grants.list_all()

    async def issue_grant(
        self,
        *,
        issued_by: UserId,
        user_id: UserId | None,
        kind: GrantKind,
        terms: GrantTermsRequest,
    ) -> ServerKeyGrant:
        """Grant a user key use and pair their server host; or open the pool, which names
        no user and pairs nothing."""
        vault, _ = self._require()
        if (kind is GrantKind.POOL) != (user_id is None):
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "A pool names no user; every other grant names one.",
                details={"field": "user_id"},
            )
        terms = self._with_trial_defaults(kind, terms)
        connector_id: ConnectorId | None = None
        sealed_device: SealedSecret | None = None
        public_key: str | None = None
        if user_id is not None:
            device_key = DeviceKey.generate()
            connector_id = await self._accounts.pair_server_host(
                user_id,
                public_key=device_key.public,
                label=SERVER_HOST_LABEL,
                version=self._version,
            )
            sealed_device = vault.seal(
                device_key.private, device_key_associated_data(str(connector_id))
            )
            public_key = device_key.public
        now = self._now()
        grant = ServerKeyGrant(
            grant_id=generate_uuid7(),
            user_id=user_id.value if user_id is not None else None,
            kind=kind,
            state=GrantState.ACTIVE,
            routes=terms.routes,
            budget_calls=terms.budget.calls,
            budget_tokens=terms.budget.tokens,
            expires_at=terms.expires_at,
            connector_id=connector_id.value if connector_id is not None else None,
            device_key=sealed_device,
            device_public_key=public_key,
            usage=GrantUsage(
                period=budget_period(kind, now), used_calls=0, used_tokens=0, reserved_calls=0
            ),
            issued_by=issued_by.value,
            issued_at=now,
            updated_at=now,
            revision=1,
        )
        if not await self._grants.insert(grant):
            if connector_id is not None:
                await self._accounts.revoke_server_host(connector_id, revoked_by=issued_by)
            raise DmwError(
                ErrorCode.RESOURCE_ALREADY_EXISTS,
                "This user, or the pool, has a grant already; change it instead.",
                details={"user_id": str(user_id) if user_id is not None else None},
            )
        await self.sync_hosts()
        return grant

    async def change_grant(self, grant_id: uuid.UUID, terms: GrantTermsRequest) -> ServerKeyGrant:
        grant = await self._open_grant(grant_id)
        terms = self._with_trial_defaults(grant.kind, terms)
        changed = await self._grants.change_terms(
            grant,
            routes=terms.routes,
            budget=terms.budget,
            expires_at=terms.expires_at,
            now=self._now(),
        )
        if changed is None:
            raise _conflict()
        await self.sync_hosts()
        return changed

    async def move_grant(
        self, grant_id: uuid.UUID, event: GrantEvent, *, actor: UserId
    ) -> ServerKeyGrant:
        """Suspend, resume or revoke; revoking also revokes the user's server host."""
        grant = await self._open_grant(grant_id)
        moved = await self._grants.transition(grant, event, self._now())
        if moved is None:
            raise _conflict()
        if moved.state is GrantState.REVOKED and moved.connector_id is not None:
            await self._accounts.revoke_server_host(
                ConnectorId(moved.connector_id), revoked_by=actor
            )
        await self.sync_hosts()
        return moved

    async def _open_grant(self, grant_id: uuid.UUID) -> ServerKeyGrant:
        grant = await self._grants.find(grant_id)
        if grant is None:
            raise _not_found(kind="server_key_grant")
        return grant

    def _with_trial_defaults(self, kind: GrantKind, terms: GrantTermsRequest) -> GrantTermsRequest:
        """A trial needs an expiry and a budget: the configured ones where none is given."""
        if kind is not GrantKind.TRIAL:
            return terms
        trial = self._settings.trial
        return GrantTermsRequest(
            routes=terms.routes,
            budget=Budget(
                calls=terms.budget.calls if terms.budget.calls is not None else trial.calls,
                tokens=terms.budget.tokens if terms.budget.tokens is not None else trial.tokens,
            ),
            expires_at=terms.expires_at or self._now() + timedelta(days=trial.days),
        )
