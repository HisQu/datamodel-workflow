"""The providers' own spend on the server keys' accounts, for the admin console: monitoring
only (Johannes, 2026-10-28: "I would just want the ability to monitor that information not
needing to set that in our app"; provider-routes.md PR-10).

With an administrator's admin key, each a file like the other secrets, the server reads:
- **OpenAI**: this month's costs (`GET /v1/organization/costs`) and the hard spend limit
  (`GET /v1/organization/spend_limit`, or the project's when `openai_project_id` is set);
- **Anthropic**: this month's cost report (`GET /v1/organizations/cost_report`). A Claude
  Console organization can't read its spend limit through the API, so the one set in the
  Console is typed into the configuration and shown as stated.

DMW decides nothing by these figures: its own budgets are the keys' (PR-5). A reading that
fails is shown as not read, with why, never as zero; a key never reaches a log or a reply.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING, Final, final
from urllib.parse import urlencode

from pydantic import BaseModel, ConfigDict

from dmw.kernel.errors import DmwError
from dmw.kernel.provider_http import ProviderHttp

if TYPE_CHECKING:
    from collections.abc import Callable, Coroutine, Mapping

    from dmw.kernel.config import ProviderSpendSettings

ANTHROPIC_VERSION: Final = "2023-06-01"
_MONTH_BUCKETS: Final = 31
"""Daily buckets in the longest month: one page holds a whole month."""
_MAXIMUM_PAGES: Final = 3
"""A month fits one page; a provider that pages further is not read rather than followed."""
_CENTS: Final = Decimal(100)


class SpendProvider(StrEnum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"


class LimitSource(StrEnum):
    PROVIDER = "provider"
    """Read from the provider."""
    STATED = "stated"
    """Typed into DMW's configuration by an administrator, as set at the provider."""


@dataclass(frozen=True, slots=True, kw_only=True)
class ProviderSpend:
    """One provider's spend this month, as far as it was read."""

    provider: SpendProvider
    scope: str
    """`organization`, or the OpenAI project read."""
    month: str
    """`YYYY-MM`, UTC."""
    spent_usd: Decimal | None
    """`None`: not read; `spend_problem` says why."""
    spend_problem: str | None
    limit_usd: Decimal | None
    """`None`: none known; `limit_problem` says why if it was not read."""
    limit_source: LimitSource | None
    limit_problem: str | None
    read_at: datetime


class _Wire(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)


class _OpenAiAmount(_Wire):
    value: Decimal
    currency: str


class _OpenAiCost(_Wire):
    amount: _OpenAiAmount


class _OpenAiBucket(_Wire):
    results: list[_OpenAiCost]


class _OpenAiCosts(_Wire):
    data: list[_OpenAiBucket]
    has_more: bool
    next_page: str | None = None


class _OpenAiSpendLimit(_Wire):
    threshold_amount: int
    """Cents."""
    currency: str


class _AnthropicCost(_Wire):
    amount: str
    """Cents, as a decimal string."""
    currency: str


class _AnthropicBucket(_Wire):
    results: list[_AnthropicCost]


class _AnthropicCosts(_Wire):
    data: list[_AnthropicBucket]
    has_more: bool
    next_page: str | None = None


class _NotRead(Exception):  # noqa: N818 - a reading that failed, with its plain reason
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def month_start(now: datetime) -> datetime:
    return datetime(now.year, now.month, 1, tzinfo=UTC)


@final
class ProviderSpendReader:
    __slots__ = ("_cached", "_http", "_lock", "_now", "_settings")

    def __init__(self, settings: ProviderSpendSettings, *, now: Callable[[], datetime]) -> None:
        self._settings = settings
        self._now = now
        self._http = {
            provider: ProviderHttp(
                provider=provider.value, timeout_seconds=settings.request_timeout_seconds
            )
            for provider in SpendProvider
        }
        self._lock = asyncio.Lock()
        self._cached: tuple[datetime, list[ProviderSpend]] | None = None

    @property
    def configured(self) -> frozenset[SpendProvider]:
        """The providers whose admin key is set up."""
        files = {
            SpendProvider.OPENAI: self._settings.openai_admin_key_file,
            SpendProvider.ANTHROPIC: self._settings.anthropic_admin_key_file,
        }
        return frozenset(provider for provider, file in files.items() if file)

    async def read(self) -> list[ProviderSpend]:
        """Each set-up provider's spend this month; the last reading while it is younger than
        `cache_seconds`."""
        async with self._lock:
            now = self._now()
            if self._cached is not None and now - self._cached[0] < timedelta(
                seconds=self._settings.cache_seconds
            ):
                return self._cached[1]
            readings: list[ProviderSpend] = []
            if SpendProvider.OPENAI in self.configured:
                readings.append(await self._openai(now))
            if SpendProvider.ANTHROPIC in self.configured:
                readings.append(await self._anthropic(now))
            self._cached = (now, readings)
            return readings

    async def _openai(self, now: datetime) -> ProviderSpend:
        settings = self._settings
        project = settings.openai_project_id or None
        spent, spend_problem = await _reading(self._openai_costs(now, project))
        limit, limit_problem = await _reading(self._openai_limit(project))
        return ProviderSpend(
            provider=SpendProvider.OPENAI,
            scope=project or "organization",
            month=f"{now.year:04d}-{now.month:02d}",
            spent_usd=spent,
            spend_problem=spend_problem,
            limit_usd=limit,
            limit_source=LimitSource.PROVIDER if limit is not None else None,
            limit_problem=limit_problem,
            read_at=now,
        )

    async def _openai_costs(self, now: datetime, project: str | None) -> Decimal:
        query: dict[str, str] = {
            "start_time": str(int(month_start(now).timestamp())),
            "bucket_width": "1d",
            "limit": str(_MONTH_BUCKETS),
        }
        if project is not None:
            query["project_ids"] = project
        total = Decimal(0)
        for _ in range(_MAXIMUM_PAGES):
            costs = await self._get(
                SpendProvider.OPENAI, "/v1/organization/costs", query, _OpenAiCosts
            )
            for bucket in costs.data:
                for cost in bucket.results:
                    if cost.amount.currency.lower() != "usd":
                        message = f"costs in {cost.amount.currency}, not USD"
                        raise _NotRead(message)
                    total += cost.amount.value
            if not costs.has_more or costs.next_page is None:
                return total
            query["page"] = costs.next_page
        message = "more pages than a month holds"
        raise _NotRead(message)

    async def _openai_limit(self, project: str | None) -> Decimal:
        path = (
            f"/v1/organization/projects/{project}/spend_limit"
            if project is not None
            else "/v1/organization/spend_limit"
        )
        limit = await self._get(SpendProvider.OPENAI, path, {}, _OpenAiSpendLimit)
        if limit.currency.lower() != "usd":
            message = f"a limit in {limit.currency}, not USD"
            raise _NotRead(message)
        return Decimal(limit.threshold_amount) / _CENTS

    async def _anthropic(self, now: datetime) -> ProviderSpend:
        spent, spend_problem = await _reading(self._anthropic_costs(now))
        stated = self._settings.anthropic_spend_limit_usd
        return ProviderSpend(
            provider=SpendProvider.ANTHROPIC,
            scope="organization",
            month=f"{now.year:04d}-{now.month:02d}",
            spent_usd=spent,
            spend_problem=spend_problem,
            limit_usd=Decimal(stated) if stated else None,
            limit_source=LimitSource.STATED if stated else None,
            limit_problem=None,
            read_at=now,
        )

    async def _anthropic_costs(self, now: datetime) -> Decimal:
        query = {
            "starting_at": month_start(now).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "bucket_width": "1d",
            "limit": str(_MONTH_BUCKETS),
        }
        total = Decimal(0)
        for _ in range(_MAXIMUM_PAGES):
            costs = await self._get(
                SpendProvider.ANTHROPIC, "/v1/organizations/cost_report", query, _AnthropicCosts
            )
            for bucket in costs.data:
                for cost in bucket.results:
                    if cost.currency.upper() != "USD":
                        message = f"costs in {cost.currency}, not USD"
                        raise _NotRead(message)
                    try:
                        total += Decimal(cost.amount) / _CENTS
                    except InvalidOperation:
                        message = "a cost that is not a number"
                        raise _NotRead(message) from None
            if not costs.has_more or costs.next_page is None:
                return total
            query["page"] = costs.next_page
        message = "more pages than a month holds"
        raise _NotRead(message)

    async def _get[WireT: _Wire](
        self, provider: SpendProvider, path: str, query: Mapping[str, str], model: type[WireT]
    ) -> WireT:
        key = await asyncio.to_thread(self._admin_key, provider)
        if provider is SpendProvider.OPENAI:
            base, headers = self._settings.openai_api_url, {"Authorization": f"Bearer {key}"}
        else:
            base = self._settings.anthropic_api_url
            headers = {"x-api-key": key, "anthropic-version": ANTHROPIC_VERSION}
        url = f"{base}{path}" + (f"?{urlencode(query)}" if query else "")
        try:
            response = await self._http[provider].send(
                "GET", url, headers={**headers, "Accept": "application/json"}
            )
        except DmwError:
            message = "the provider did not answer"
            raise _NotRead(message) from None
        del key, headers
        if response.status in {401, 403}:
            message = f"the admin key was refused (HTTP {response.status})"
            raise _NotRead(message)
        if response.status != 200:
            message = f"HTTP {response.status}"
            raise _NotRead(message)
        try:
            return response.parsed(model, provider=provider.value)
        except DmwError:
            message = "an answer DMW does not understand"
            raise _NotRead(message) from None

    def _admin_key(self, provider: SpendProvider) -> str:
        file = (
            self._settings.openai_admin_key_file
            if provider is SpendProvider.OPENAI
            else self._settings.anthropic_admin_key_file
        )
        try:
            key = Path(file).read_text(encoding="utf-8").strip()
        except OSError:
            message = "its admin key file can't be read"
            raise _NotRead(message) from None
        if not key:
            message = "its admin key file is empty"
            raise _NotRead(message)
        return key


async def _reading(
    reading: Coroutine[object, object, Decimal],
) -> tuple[Decimal | None, str | None]:
    """The amount a reading came to, or why it was not read."""
    try:
        return await reading, None
    except _NotRead as failure:
        return None, failure.reason
