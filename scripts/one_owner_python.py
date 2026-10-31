"""Python source as the one-owner check (`scripts/check_one_owner.py`) reads it: the calls whose
first argument is a regular expression, and the `version-reference` rule's sites.

`version-reference`: only `dmw.kernel.refs` and `dmw.kernel.reference_texts` read a version
reference, `<id>@<object id>` (C1-01). A site is a regular expression or a field's `pattern=`
(Pydantic's `Field`, `StringConstraints`) that names `@` with a 40- or 64-character hash, or a
`split`, `rsplit`, `partition` or `rpartition` on `"@"` that is not an e-mail address's. Building a
reference by pasting text is not checked here. Standard library only.
"""

from __future__ import annotations

import ast
import re
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

PYTHON_REGEX_CALLS: Final = frozenset(
    {"compile", "match", "fullmatch", "search", "sub", "subn", "findall", "finditer", "split"}
)
# A version reference's object ID: a Git hash of 40 (SHA-1) or 64 (SHA-256) hex characters.
_OBJECT_ID_LENGTH: Final = re.compile(r"\{(?:40|64)\}")
_AT_SPLITS: Final = frozenset({"split", "rsplit", "partition", "rpartition"})


def _literal_text(node: ast.expr) -> str:
    """A string's literal text; an f-string's literal parts, joined."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(
            part.value
            for part in node.values
            if isinstance(part, ast.Constant) and isinstance(part.value, str)
        )
    return ""


def _names_version_reference(pattern: str) -> bool:
    return "@" in pattern and _OBJECT_ID_LENGTH.search(pattern) is not None


def version_reference_sites(path: Path) -> Iterator[int]:
    if path.suffix != ".py":
        return
    try:
        # Bytes, so Python applies its own source encoding rules (a BOM, a coding declaration).
        tree = ast.parse(path.read_bytes(), filename=str(path))
    except SyntaxError:
        return  # no Python calls to read; the server's lint owns the syntax
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        method = node.func.attr if isinstance(node.func, ast.Attribute) else ""
        first = _literal_text(node.args[0]) if node.args else ""
        # A regular expression, or a field's `pattern=` (Pydantic's Field, StringConstraints).
        patterns = [first] if method in PYTHON_REGEX_CALLS else []
        patterns += [
            _literal_text(keyword.value) for keyword in node.keywords if keyword.arg == "pattern"
        ]
        if any(_names_version_reference(pattern) for pattern in patterns) or (
            # A split at "@"; an e-mail address splits there too, into local part and domain.
            method in _AT_SPLITS
            and first == "@"
            and isinstance(node.func, ast.Attribute)
            and "email" not in ast.unparse(node.func.value).lower()
        ):
            yield node.lineno
