"""One versioned JSON contract for pinned competency-question catalogues."""

from __future__ import annotations

import json
from dataclasses import asdict

from pydantic import TypeAdapter

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.content_hash import json_sha256
from .identity import digest
from .models import CompetencyQuestion, ContentInput, ValidationInput

_QUESTIONS = TypeAdapter(tuple[CompetencyQuestion, ...])


def decode_cq_rows(raw: object) -> tuple[CompetencyQuestion, ...]:
    """Use the same strict CQ row contract for pinned files and local jobs."""
    return _QUESTIONS.validate_json(json.dumps(raw), strict=True, extra="forbid")


def _payload(
    module_id: str, questions: tuple[CompetencyQuestion, ...]
) -> dict[str, object]:
    return {
        "schema_version": 1,
        "module_id": module_id,
        "cqs": [
            asdict(question)
            for question in questions
            if question.module_id == module_id
        ],
    }


def _unique_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate CQ catalogue key: {key}")
        result[key] = value
    return result


def _read(content: bytes, module_id: str) -> dict[str, object]:
    raw = json.loads(content.decode("utf-8"), object_pairs_hook=_unique_pairs)
    if (
        not isinstance(raw, dict)
        or set(raw) != {"schema_version", "module_id", "cqs"}
        or type(raw["schema_version"]) is not int
        or raw["schema_version"] != 1
        or raw["module_id"] != module_id
    ):
        raise ValueError("invalid CQ catalogue envelope")
    return raw


def parse_cq_catalogue(
    content: bytes, module_id: str
) -> tuple[CompetencyQuestion, ...]:
    """Decode a pinned catalogue with exact envelope and module ownership."""
    try:
        raw = _read(content, module_id)
        questions = decode_cq_rows(raw["cqs"])
        if any(question.module_id != module_id for question in questions):
            raise ValueError("CQ catalogue contains another module's question")
        return questions
    except (UnicodeError, ValueError, TypeError) as error:
        raise ValueError(f"invalid pinned CQ catalogue for {module_id}") from error


def encode_cq_catalogue(
    module_id: str,
    questions: tuple[CompetencyQuestion, ...],
    path: str,
) -> ContentInput:
    """Serialize the reviewed module records as one exact Git source."""
    content = json.dumps(
        _payload(module_id, questions),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return ContentInput(path, content, digest(content))


def candidate_cq_catalogue(
    base: ValidationInput,
    module_id: str,
    target_path: str | None,
    proposals: tuple[CompetencyQuestion, ...],
) -> ContentInput:
    """Materialize proposed CQs at the pinned or explicit new owned source path."""
    pinned = base.cq_catalogues.get(module_id)
    if pinned is not None and target_path is not None and target_path != pinned.path:
        raise InvalidRequest(
            "target CQ path differs from pinned catalogue",
            code="validation.catalogue.target_path_mismatch",
        )
    path = pinned.path if pinned is not None else target_path
    if path is None:
        raise InvalidRequest(
            "new target CQ catalogue needs an explicit owned path",
            code="validation.catalogue.target_path_required",
        )
    return encode_cq_catalogue(module_id, (*base.cqs, *proposals), path)


def pinned_cq_catalogue_issue(
    module_id: str,
    source: ContentInput,
    questions: tuple[CompetencyQuestion, ...],
) -> str | None:
    """Check the full submitted records against a pinned module file."""
    try:
        raw = _read(source.content, module_id)
    except (UnicodeError, ValueError, TypeError):
        return f"{module_id}: pinned CQ catalogue has invalid JSON or envelope"
    if json_sha256(raw) != json_sha256(_payload(module_id, questions)):
        return f"{module_id}: submitted CQs differ from pinned catalogue"
    return None
