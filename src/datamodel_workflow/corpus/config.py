"""Installation-owned corpus access and resource limits; no credential storage."""

from __future__ import annotations

from datamodel_workflow.core.errors import InvalidRequest

import re
from typing import Self, cast

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    ValidatorFunctionWrapHandler,
    model_validator,
)
from pydantic_core import PydanticCustomError

from datamodel_workflow.core.text_references import ReferenceId


class CorpusPolicy(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    # None follows the installation's authenticated-reader/approved-editor roles.
    # An explicit empty list denies access. These grants are not caller supplied.
    read_user_ids: tuple[ReferenceId, ...] | None = None
    edit_user_ids: tuple[ReferenceId, ...] | None = None
    max_characters: int = Field(default=200_000, ge=1, le=200_000)
    max_sections: int = Field(default=1000, ge=1, le=1000)

    @model_validator(mode="wrap")
    @classmethod
    def valid_grants(cls, value: object, handler: ValidatorFunctionWrapHandler) -> Self:
        try:
            policy = cast(Self, handler(value))
        except ValidationError as error:
            if any(
                item["loc"] and item["loc"][0] in {"read_user_ids", "edit_user_ids"}
                for item in error.errors()
            ):
                raise PydanticCustomError(
                    "project.config.grant_invalid", "grants require nonempty user IDs"
                ) from None
            raise
        for grants in (policy.read_user_ids, policy.edit_user_ids):
            if grants is not None and len(set(grants)) != len(grants):
                raise PydanticCustomError(
                    "project.config.grant_invalid", "granted user IDs must be unique"
                )
        if (
            policy.read_user_ids is not None
            and policy.edit_user_ids is not None
            and not set(policy.edit_user_ids).issubset(policy.read_user_ids)
        ):
            raise PydanticCustomError(
                "project.config.grant_invalid", "edit grants require a read grant"
            )
        return policy

    def allows_read(self, user_id: str) -> bool:
        return bool(user_id) and (
            self.read_user_ids is None or user_id in self.read_user_ids
        )

    def allows_edit(self, user_id: str) -> bool:
        return self.allows_read(user_id) and (
            self.edit_user_ids is None or user_id in self.edit_user_ids
        )


class CorpusSearchPolicy(BaseModel):
    """Installed bounds for lexical discovery over effective current revisions."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    candidate_cap: int = Field(default=200, ge=1, le=1000)
    default_results: int = Field(default=5, ge=1, le=20)
    max_results: int = Field(default=10, ge=1, le=20)
    max_query_characters: int = Field(default=200, ge=1, le=500)
    max_query_terms: int = Field(default=8, ge=1, le=20)
    max_source_characters: int = Field(default=6000, ge=1, le=200_000)
    max_segments_per_result: int = Field(default=20, ge=1, le=1000)
    max_total_discovered_characters: int = Field(default=30_000, ge=1, le=200_000)
    query_timeout_ms: int = Field(default=1500, ge=100, le=10_000)

    @model_validator(mode="after")
    def compatible_bounds(self) -> Self:
        if self.default_results > self.max_results:
            raise ValueError("default search results exceed the installed maximum")
        if self.max_source_characters > self.max_total_discovered_characters:
            raise ValueError("one search source exceeds the total discovery budget")
        return self

    def search_terms(self, query: str) -> tuple[str, ...]:
        """Treat model text as literal Unicode words, never Mongo query syntax."""
        if (
            not isinstance(query, str)
            or not query.strip()
            or len(query) > self.max_query_characters
        ):
            raise InvalidRequest(
                "search query is empty or exceeds the installed character limit",
                code="corpus.search.query_length",
            )
        terms = tuple(re.findall(r"[^\W_]+", query, flags=re.UNICODE))
        if not 1 <= len(terms) <= self.max_query_terms:
            raise InvalidRequest(
                "search query exceeds the installed term limit",
                code="corpus.search.term_limit",
            )
        return terms

    def normalized_query(self, query: str) -> str:
        """Mongo `$text` treats these words as OR terms with no operator syntax."""
        return " ".join(self.search_terms(query))
