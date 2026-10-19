"""Secrets never enter the log (threads.md T-16, NFR-6).

Participants' text is checked on append against the configured RE2 patterns; a match is
rejected with `secret_detected`, naming the pattern, never the text. Agent output is
checked too; a match there is replaced by `[redacted: <pattern>]` and the entry notes it.
RE2 runs in linear time, so no pattern can make screening hang.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

import re2

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.config import SecretPatternSetting


@dataclass(frozen=True, slots=True)
class Redacted:
    text: str
    pattern_names: tuple[str, ...]


@final
class SecretScreening:
    __slots__ = ("_patterns",)

    def __init__(self, patterns: Sequence[SecretPatternSetting]) -> None:
        compiled: list[tuple[str, re2._Regexp]] = []
        for setting in patterns:
            try:
                compiled.append((setting.name, re2.compile(setting.pattern)))
            except re2.error as error:
                raise DmwError(
                    ErrorCode.CONFIGURATION_INVALID,
                    f"The secret pattern '{setting.name}' is no valid RE2 expression.",
                    details={"setting": "threads.secret_patterns", "pattern": setting.name},
                    cause=error,
                ) from error
        self._patterns = tuple(compiled)

    def reject_secrets(self, text: str, *, field: str) -> None:
        """Raise `secret_detected` if `text` matches a pattern."""
        for name, pattern in self._patterns:
            if pattern.search(text) is not None:
                raise DmwError(
                    ErrorCode.SECRET_DETECTED,
                    f"The {field} looks like it contains a secret ({name}). Remove it and "
                    "send it again.",
                    details={"field": field, "pattern": name},
                )

    def redact(self, text: str) -> Redacted:
        names: list[str] = []
        for name, pattern in self._patterns:
            replaced = pattern.sub(f"[redacted: {name}]", text)
            if replaced != text:
                names.append(name)
                text = replaced
        return Redacted(text=text, pattern_names=tuple(names))
