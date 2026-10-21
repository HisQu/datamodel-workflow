"""Request and response bodies of the server keys page (ADR-0023, built provisionally).

No body carries an API key back: a key goes in once, write-only, as `SecretStr`, and
comes back only as its four-character hint.
"""

from datetime import datetime
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, SecretStr

from dmw.threads import (
    ApiKind,
    GrantBudget,
    GrantKind,
    GrantState,
    GrantTermsRequest,
    KeyState,
    StoredGrant,
    StoredServerKey,
)

RouteName = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")]


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ServerKeyRequestBody(_Body):
    route_id: RouteName = Field(description="The route's name, as hosts pick it.")
    api: ApiKind
    base_url: str | None = Field(
        default=None, pattern=r"^https?://\S+$", description="Only for `openai_compatible`."
    )
    trial_allowed: bool = Field(description="Trial grants may use this key. Never for KISSKI.")
    host_pays_allowed: bool = Field(
        default=False,
        description="The provider's terms let one user's key use pay for another's turns, so "
        "a Thread may let its host pay for its participants. Off unless you have checked.",
    )
    api_key: SecretStr = Field(min_length=8, max_length=500, description="Write-only.")


class ServerKeyFlagsBody(_Body):
    trial_allowed: bool
    host_pays_allowed: bool


class ServerKeyBody(_Body):
    key_id: str
    route_id: str
    api: str
    base_url: str | None
    trial_allowed: bool
    host_pays_allowed: bool
    models: list[str]
    hint: str = Field(description="The key's last four characters, to find it at the provider.")
    state: KeyState
    added_at: datetime
    revoked_at: datetime | None

    @classmethod
    def of(cls, key: StoredServerKey) -> Self:
        return cls(
            key_id=str(key.key_id),
            route_id=key.route_id,
            api=key.api,
            base_url=key.base_url,
            trial_allowed=key.trial_allowed,
            host_pays_allowed=key.host_pays_allowed,
            models=[str(model["model_id"]) for model in key.models],
            hint=key.hint,
            state=key.state,
            added_at=key.added_at,
            revoked_at=key.revoked_at,
        )


class GrantTermsBody(_Body):
    routes: list[RouteName] | None = Field(description="`null`: every route.")
    budget_calls: Annotated[int, Field(ge=1)] | None = Field(
        description="Provider calls per month (in total for a trial); `null`: no limit."
    )
    budget_tokens: Annotated[int, Field(ge=1)] | None = Field(
        description="Tokens per month (in total for a trial); `null`: no limit."
    )
    expires_at: datetime | None = Field(description="Required for trials; set by default.")

    def terms(self) -> GrantTermsRequest:
        return GrantTermsRequest(
            routes=self.routes,
            budget=GrantBudget(calls=self.budget_calls, tokens=self.budget_tokens),
            expires_at=self.expires_at,
        )


class GrantRequestBody(GrantTermsBody):
    user_id: str | None = Field(description="`null` exactly for the pool.")
    kind: GrantKind


class GrantUsageBody(_Body):
    period: str = Field(description="`YYYY-MM`, or `total` for a trial.")
    used_calls: int
    used_tokens: int
    reserved_calls: int


class GrantBody(_Body):
    grant_id: str
    user_id: str | None = Field(description="`null` for the pool.")
    user_name: str | None
    kind: GrantKind
    state: GrantState
    routes: list[str] | None
    budget_calls: int | None
    budget_tokens: int | None
    expires_at: datetime | None
    usage: GrantUsageBody
    connector_id: str | None = Field(description="The user's 'DMW server'; `null` for the pool.")
    online: bool = Field(description="Whether the user's 'DMW server' host is connected.")
    issued_at: datetime

    @classmethod
    def of(cls, grant: StoredGrant, *, user_name: str | None, online: bool) -> Self:
        return cls(
            grant_id=str(grant.grant_id),
            user_id=str(grant.user_id) if grant.user_id is not None else None,
            user_name=user_name,
            kind=grant.kind,
            state=grant.state,
            routes=grant.routes,
            budget_calls=grant.budget_calls,
            budget_tokens=grant.budget_tokens,
            expires_at=grant.expires_at,
            usage=GrantUsageBody(
                period=grant.usage.period,
                used_calls=grant.usage.used_calls,
                used_tokens=grant.usage.used_tokens,
                reserved_calls=grant.usage.reserved_calls,
            ),
            connector_id=str(grant.connector_id) if grant.connector_id is not None else None,
            online=online,
            issued_at=grant.issued_at,
        )


class ServerKeysOverviewBody(_Body):
    available: bool
    off_reason: str | None = Field(description="Why server keys are off; never a value.")
    keys: list[ServerKeyBody]
    grants: list[GrantBody]
