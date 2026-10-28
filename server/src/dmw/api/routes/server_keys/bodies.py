"""Request and response bodies of the server keys page (ADR-0023, MA-C4, built
provisionally).

No body carries an API key back: a key goes in once, write-only, as `SecretStr`, and
comes back only as its four-character hint.
"""

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, SecretStr

from dmw.threads import (
    ApiKind,
    KeyBudget,
    KeyState,
    KeyUsage,
    LimitSource,
    ProviderSpend,
    ServerKey,
    SpendProvider,
)

RouteName = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")]


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class KeyBudgetBody(_Body):
    budget_calls: Annotated[int, Field(ge=1)] | None = Field(
        description="Provider calls per calendar month (UTC); `null`: no limit."
    )
    budget_tokens: Annotated[int, Field(ge=1)] | None = Field(
        description="Tokens per calendar month; `null`: no limit."
    )

    def budget(self) -> KeyBudget:
        return KeyBudget(calls=self.budget_calls, tokens=self.budget_tokens)


class ServerKeyRequestBody(KeyBudgetBody):
    route_id: RouteName = Field(description="The route's name, as hosts pick it.")
    api: ApiKind
    base_url: str | None = Field(
        default=None, pattern=r"^https?://\S+$", description="Only for `openai_compatible`."
    )
    api_key: SecretStr = Field(min_length=8, max_length=500, description="Write-only.")


class KeyUsageBody(_Body):
    """DMW's own count of the key's use this month, as its turns reported it."""

    period: str = Field(description="`YYYY-MM`; empty before the key's first turn.")
    used_calls: int
    used_tokens: int
    reserved_calls: int = Field(description="Held by turns running now.")
    unknown_calls: int = Field(
        description="Of the used calls, those charged at a turn's reservation because the "
        "provider reported none (Q-50)."
    )

    @classmethod
    def of(cls, usage: KeyUsage) -> Self:
        return cls(
            period=usage.period,
            used_calls=usage.used_calls,
            used_tokens=usage.used_tokens,
            reserved_calls=usage.reserved_calls,
            unknown_calls=usage.unknown_calls,
        )


class ServerKeyBody(_Body):
    key_id: str
    route_id: str
    api: str
    base_url: str | None
    models: list[str]
    hint: str = Field(description="The key's last four characters, to find it at the provider.")
    state: KeyState
    budget_calls: int | None
    budget_tokens: int | None
    usage: KeyUsageBody
    added_at: datetime
    revoked_at: datetime | None

    @classmethod
    def of(cls, key: ServerKey) -> Self:
        return cls(
            key_id=str(key.key_id),
            route_id=key.route_id,
            api=key.api,
            base_url=key.base_url,
            models=[str(model["model_id"]) for model in key.models],
            hint=key.hint,
            state=key.state,
            budget_calls=key.budget_calls,
            budget_tokens=key.budget_tokens,
            usage=KeyUsageBody.of(key.usage),
            added_at=key.added_at,
            revoked_at=key.revoked_at,
        )


class ServerHostBody(_Body):
    """A person's "DMW server": a connector of theirs that runs their turns on the keys."""

    user_id: str
    user_name: str | None
    connector_id: str
    online: bool = Field(
        description="Connected now: some project lets the person use the keys, and server "
        "keys are on."
    )
    paired_at: datetime


class ServerKeysOverviewBody(_Body):
    available: bool
    off_reason: str | None = Field(description="Why server keys are off; never a value.")
    keys: list[ServerKeyBody]
    hosts: list[ServerHostBody]


class ProviderSpendBody(_Body):
    """One provider's own spend this month, read with an administrator's admin key:
    monitoring only; DMW decides nothing by it (PR-10)."""

    provider: SpendProvider
    scope: str = Field(description="`organization`, or the OpenAI project read.")
    month: str = Field(description="`YYYY-MM`, UTC.")
    spent_usd: Decimal | None = Field(description="`null`: not read; see `spend_problem`.")
    spend_problem: str | None
    limit_usd: Decimal | None = Field(description="The monthly spend limit, if one is known.")
    limit_source: LimitSource | None = Field(
        description="`provider`: read from the provider; `stated`: as set at the provider, "
        "typed into DMW's configuration."
    )
    limit_problem: str | None
    read_at: datetime

    @classmethod
    def of(cls, spend: ProviderSpend) -> Self:
        return cls(
            provider=spend.provider,
            scope=spend.scope,
            month=spend.month,
            spent_usd=spend.spent_usd,
            spend_problem=spend.spend_problem,
            limit_usd=spend.limit_usd,
            limit_source=spend.limit_source,
            limit_problem=spend.limit_problem,
            read_at=spend.read_at,
        )


class ProviderSpendOverviewBody(_Body):
    configured: list[SpendProvider] = Field(
        description="The providers whose admin key is set up; the others are not read."
    )
    providers: list[ProviderSpendBody]
