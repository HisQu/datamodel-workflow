"""No check calls other servers: SPARQL that names `SERVICE` is refused before it runs.

Oxigraph and rdflib would both follow `SERVICE` to other servers over HTTP. That holds
for a competency question and for a SHACL-SPARQL constraint alike, so both are read here
first. A keyword hidden in a `\\u` escape is refused too.
"""

from __future__ import annotations

import re
from typing import Final

_QUOTED_PARTS: Final = re.compile(
    r'"""(?:[^"\\]|\\.|"(?!""))*"""|\'\'\'(?:[^\'\\]|\\.|\'(?!\'\'))*\'\'\''
    r'|"(?:[^"\\\n]|\\.)*"|\'(?:[^\'\\\n]|\\.)*\'|<[^<>"{}|^`\\\s]*>|#[^\n]*'
)
_SERVICE_KEYWORD: Final = re.compile(r"(?<![\w:?$])service(?![\w:-])", re.IGNORECASE)
_CODEPOINT_ESCAPE: Final = re.compile(r"\\[uU]")


def federation_problem(query: str, subject: str) -> str | None:
    """Why `query` may not run, as a sentence about `subject` ("The query"), or `None`.
    Strings, IRIs and comments are not read."""
    unquoted = _QUOTED_PARTS.sub(" ", query)
    if _CODEPOINT_ESCAPE.search(unquoted) is not None:
        return f"{subject} uses \\u escapes outside strings and IRIs; write the characters instead."
    if _SERVICE_KEYWORD.search(unquoted) is not None:
        return "Federated queries (SERVICE) are not allowed: checks never call other servers."
    return None
