"""Safe failure summaries for the durable tool-call log (LRG-4)."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Final

from dmw.kernel.error_codes import ErrorCode

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.kernel.errors import DmwError
    from dmw.threads.screening import SecretScreening

_QUOTED: Final = re.compile(r"'[^'\r\n]*'|\"[^\"\r\n]*\"|`[^`\r\n]*`|<[^>\r\n]*>")
_PATH: Final = re.compile(r"(?:\bfile:/+|[A-Za-z]:[\\/]|\\\\|/)[^\s\"'<>]*")
_MAXIMUM_DETAIL: Final = 2000
_MAXIMUM_FIELDS: Final = 20
_MAXIMUM_FIELD_PATH: Final = 200


def tool_problem_summary(error: DmwError, screening: SecretScreening) -> dict[str, JsonValue]:
    """Keep the code, the RDF parser diagnostic and the paths of arguments that failed the
    input schema, never raw arguments or exception causes.

    Parser messages can echo source tokens. Screen configured secrets, then remove
    quoted source fragments and paths before bounding the text. Other failures retain
    their public title only; their details are not a diagnostic allowlist.
    """
    detail = error.code.title
    if error.code is ErrorCode.RDF_SYNTAX_INVALID:
        detail = screening.redact(error.message).text
        detail = _QUOTED.sub("[source omitted]", detail)
        detail = _PATH.sub("[path omitted]", detail)
        detail = detail[:_MAXIMUM_DETAIL]
    problem: dict[str, JsonValue] = {"code": error.code.identifier, "detail": detail}
    if error.code is ErrorCode.REQUEST_VALIDATION_FAILED:
        problem["fields"] = _failed_fields(error, screening)
    return {"problem": problem}


def _failed_fields(error: DmwError, screening: SecretScreening) -> list[JsonValue]:
    """Each wrong argument's path, such as `edits.0.replace.based_on`. A path names fields,
    list positions and union tags; an extra field's name is the agent's, so it is screened
    and bounded like a diagnostic."""
    problems = error.details.get("problems")
    if not isinstance(problems, list):
        return []
    fields: list[JsonValue] = []
    for problem in problems[:_MAXIMUM_FIELDS]:
        location = problem.get("location") if isinstance(problem, dict) else None
        if isinstance(location, str):
            fields.append(screening.redact(location).text[:_MAXIMUM_FIELD_PATH])
    return fields
