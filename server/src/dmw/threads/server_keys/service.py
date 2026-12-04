"""Server keys with their budgets, and the server hosts of the people who may use them
(ADR-0023, MA-C4).

Built provisionally, awaiting acceptance of ADR-0023: it decides who may run LLM turns
on the installation's keys. The API layer checks that the actor is an account
administrator (`Action.MANAGE_SERVER_KEYS`) before calling the writes here; who may use the
keys is each project's rule, which module A keeps.

Without a readable key-encryption key or a GTA command, server keys are off: listing
works, writes raise `DEPENDENCY_UNAVAILABLE`, and the rest of the server runs.
"""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING, final

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ConnectorId, generate_uuid7
from dmw.threads.protocol.capabilities import ApiKind
from dmw.threads.server_keys.budgets import KeyState
from dmw.threads.server_keys.gta_client import GtaCallError, GtaRoute
from dmw.threads.server_keys.hosts import ServerKeyHosts
from dmw.threads.server_keys.model import ServerHostRecord, ServerKey, server_key_associated_data
from dmw.threads.server_keys.report import GTA_PROVIDERS, listed_models_and_facts

if TYPE_CHECKING:
    import uuid

    from pydantic import SecretStr

    from dmw.kernel.ids import UserId
    from dmw.threads.server_keys.budgets import Budget


def _not_found() -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        "No server key has this ID.",
        details={"resource_kind": "server_key"},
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
        """Whether `connector_id` is a server host: it runs any participant's turns on the
        installation's keys, each admitted and counted as its causer's (ADR-0023; R2's
        declared shared route). A PC's connector is not one."""
        return (
            self.available and await self._host_records.of_connector(connector_id.value) is not None
        )

    async def add_key(  # noqa: PLR0913 - the fields of one key
        self,
        *,
        added_by: UserId,
        route_id: str,
        api: ApiKind,
        base_url: str | None,
        budget: Budget,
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
            models=models,
            facts=facts,
            hint=secret[-4:],
            key_fingerprint=fingerprint,
            sealed=vault.seal(secret, server_key_associated_data(str(key_id))),
            state=KeyState.ACTIVE,
            added_by=added_by.value,
            added_at=now,
            revoked_at=None,
            budget_calls=budget.calls,
            budget_tokens=budget.tokens,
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

    async def change_budget(self, key_id: uuid.UUID, budget: Budget) -> ServerKey:
        """The key's calls and tokens per month; turns already running keep their
        reservation."""
        key = await self._keys.find(key_id)
        if key is None:
            raise _not_found()
        changed = await self._keys.change_budget(key, budget)
        if changed is None:
            raise _conflict()
        return changed

    async def revoke_key(self, key_id: uuid.UUID) -> ServerKey:
        key = await self._keys.find(key_id)
        if key is None:
            raise _not_found()
        if not await self._keys.revoke(key, self._now()):
            raise _conflict()
        await self.sync_hosts()
        revoked = await self._keys.find(key_id)
        if revoked is None:
            raise _not_found()
        return revoked

    # ------------------------------------------------------------ hosts

    async def list_hosts(self) -> list[ServerHostRecord]:
        """Everyone's server host, oldest first; `host_online` says which run now."""
        return await self._host_records.list_all()
