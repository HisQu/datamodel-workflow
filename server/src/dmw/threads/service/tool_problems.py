"""Safe failure summaries for the durable tool-call log (LRG-4)."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Final

from dmw.kernel.errors import ErrorCode

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.kernel.errors import DmwError
    from dmw.threads.screening import SecretScreening

_QUOTED: Final = re.compile(r"'[^'\r\n]*'|\"[^\"\r\n]*\"|`[^`\r\n]*`|<[^>\r\n]*>")
_PATH: Final = re.compile(r"(?:\bfile:/+|[A-Za-z]:[\\/]|\\\\|/)[^\s\"'<>]*")
_MAXIMUM_DETAIL: Final = 2000


def tool_problem_summary(error: DmwError, screening: SecretScreening) -> dict[str, JsonValue]:
    """Keep the code and RDF parser diagnostic, never raw arguments or exception causes.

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
    return {"problem": {"code": error.code.identifier, "detail": detail}}
