"""Bounded lexical discovery over immutable revisions and effective current heads."""

from __future__ import annotations

from datamodel_workflow.core.errors import InvalidRequest, stored_data_errors

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from pymongo.errors import ExecutionTimeout, OperationFailure

from datamodel_workflow.core.text_references import DocumentRef
from .config import CorpusSearchPolicy
from .models import CorpusScope, SourceRevision
from .visibility import CorpusUnavailable

if TYPE_CHECKING:
    from .repository import CorpusRepository

OmissionReason = Literal[
    "candidate_cap",
    "source_limit",
    "segment_limit",
    "total_limit",
    "result_limit",
]


@dataclass(frozen=True)
class CurrentSearchHit:
    source: SourceRevision
    score: float


@dataclass(frozen=True)
class CurrentSearchPage:
    """Count only effective-current matches considered inside the bounded index scan."""

    hits: tuple[CurrentSearchHit, ...]
    visibility_version: int
    candidate_count: int
    candidate_cap: int
    incomplete: bool
    omission_reasons: tuple[OmissionReason, ...]


def _omission(
    source: SourceRevision,
    policy: CorpusSearchPolicy,
    *,
    total_characters: int,
    result_count: int,
    limit: int,
) -> OmissionReason | None:
    characters = len(source.text)
    if characters > policy.max_source_characters:
        return "source_limit"
    if (
        sum(bool(section) for section in source.sections)
        > policy.max_segments_per_result
    ):
        return "segment_limit"
    if total_characters + characters > policy.max_total_discovered_characters:
        return "total_limit"
    if result_count >= limit:
        return "result_limit"
    return None


async def search_current(
    repository: CorpusRepository,
    scope: CorpusScope,
    query: str,
    *,
    limit: int,
    policy: CorpusSearchPolicy,
) -> CurrentSearchPage:
    """Rank indexed candidates, then admit only exact effective current revisions."""
    if type(limit) is not int or not 1 <= limit <= policy.max_results:
        raise InvalidRequest(
            "search result limit exceeds the installed policy",
            code="corpus.search.result_limit",
        )
    normalized = policy.normalized_query(query)
    match = {
        "project_id": scope.project_id,
        "corpus_id": scope.corpus_id,
        "$text": {"$search": normalized},
    }
    projection = {"document_id": 1, "document": 1, "score": {"$meta": "textScore"}}
    for _ in range(3):
        before = await repository.visibility_version(scope)
        cursor = (
            repository.revisions.find(match, projection)
            .sort([("score", {"$meta": "textScore"}), ("_id", 1)])
            .limit(policy.candidate_cap + 1)
            .max_time_ms(policy.query_timeout_ms)
        )
        try:
            found = await cursor.to_list(policy.candidate_cap + 1)
        except ExecutionTimeout as error:
            raise CorpusUnavailable(
                "corpus search timed out; narrow the query and retry"
            ) from error
        except OperationFailure as error:
            if error.code != 50:
                raise
            raise CorpusUnavailable(
                "corpus search timed out; narrow the query and retry"
            ) from error
        capped = len(found) > policy.candidate_cap
        candidates = found[: policy.candidate_cap]
        identifiers = tuple(dict.fromkeys(row["document_id"] for row in candidates))
        with stored_data_errors():
            version, current = await repository.current_many_with_version(
                scope, identifiers
            )
        after = await repository.visibility_version(scope)
        if before == version == after:
            break
    else:
        raise CorpusUnavailable("corpus visibility changed during search; retry")

    reasons: dict[OmissionReason, None] = {}
    if capped:
        reasons["candidate_cap"] = None
    hits: list[CurrentSearchHit] = []
    seen: set[str] = set()
    total_characters = 0
    for row in candidates:
        identifier = row["document_id"]
        source = current.get(identifier)
        with stored_data_errors():
            reference = DocumentRef.model_validate(row["document"])
        if source is None or identifier in seen or source.document != reference:
            continue
        seen.add(identifier)
        omission = _omission(
            source,
            policy,
            total_characters=total_characters,
            result_count=len(hits),
            limit=limit,
        )
        if omission is not None:
            reasons[omission] = None
            continue
        with stored_data_errors():
            score = float(row["score"])
        hits.append(CurrentSearchHit(source=source, score=score))
        total_characters += len(source.text)
    return CurrentSearchPage(
        hits=tuple(hits),
        visibility_version=version,
        candidate_count=len(seen),
        candidate_cap=policy.candidate_cap,
        incomplete=bool(reasons),
        omission_reasons=tuple(reasons),
    )
