"""Secrets never enter the log (threads.md T-16, NFR-6).

What a person sends is checked against the configured RE2 patterns before it is stored; a
match is rejected with `secret_detected`, naming the pattern, never the text. Agent output is
checked too; a match there is replaced by `[redacted: <pattern>]` and the entry notes it.
RE2 runs in linear time, so no pattern can make screening hang.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

import re2

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.problem_causes import AGENT_MESSAGE_MAXIMUM

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from pydantic import JsonValue

    from dmw.kernel.config import SecretPatternSetting


@dataclass(frozen=True, slots=True)
class Redacted:
    text: str
    pattern_names: tuple[str, ...]


@final
class SecretScreening:
    __slots__ = ("_markers", "_patterns")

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
        # Only a marker this screening writes is kept whole: words may hold a look-alike
        # (`[redacted: <a token>]`), which is screened like any other text.
        written = "|".join(re.escape(f"[redacted: {name}]") for name, _pattern in compiled)
        self._markers = re.compile(f"({written})" if written else "(?!)")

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

    def reject_secrets_in(self, body: dict[str, JsonValue]) -> None:
        """`reject_secrets` for every text a JSON object holds, at any depth, its names included.
        The error's field is the path of names to the text; for a name, to the object it is in."""
        waiting: list[tuple[str, JsonValue]] = [("", body)]
        while waiting:
            path, value = waiting.pop()
            if isinstance(value, str):
                self.reject_secrets(value, field=path)
            elif isinstance(value, list):
                waiting.extend((path, item) for item in value)
            elif isinstance(value, dict):
                for name, inner in value.items():
                    self.reject_secrets(name, field=path or "body")
                    waiting.append((f"{path}.{name}" if path else name, inner))

    def redact(self, text: str) -> Redacted:
        """`text` with each match replaced by its pattern's marker. A marker of this screening
        is never screened again, even by a pattern that matches it, so screening screened text
        changes nothing."""
        names: list[str] = []
        for name, pattern in self._patterns:
            pieces = self._markers.split(text)  # markers at the odd places, kept whole
            replaced = "".join(
                piece if place % 2 else pattern.sub(f"[redacted: {name}]", piece)
                for place, piece in enumerate(pieces)
            )
            if replaced != text:
                names.append(name)
                text = replaced
        return Redacted(text=text, pattern_names=tuple(names))

    def screen_agent_words(self, details: Mapping[str, JsonValue]) -> dict[str, JsonValue]:
        """A problem's details with the agent's own words (`agent_message`) redacted and
        bounded (D-4). Screening words already screened changes nothing, so a stored
        problem is screened again on every read: connectors of 21 Oct to 15 Nov sent the
        words unchecked, and log entries are never rewritten."""
        words = details.get("agent_message")
        if not isinstance(words, str):
            return dict(details)
        screened = self.bounded(words, AGENT_MESSAGE_MAXIMUM)
        if not screened:
            return {key: value for key, value in details.items() if key != "agent_message"}
        return {**details, "agent_message": screened}

    def bounded(self, text: str, maximum: int) -> str:
        """`text` redacted and cut to `maximum` characters, in a form screening again keeps.
        The cut never splits a marker, but it can leave a match a pattern anchors at the end,
        so redact and cut until nothing changes; text that does not settle within a few passes
        is dropped whole (empty), never kept half screened."""
        for _ in range(_SETTLING_PASSES):
            screened = self._cut(self.redact(text).text, maximum)
            if screened == text:
                return text
            text = screened
        return ""

    def _cut(self, text: str, maximum: int) -> str:
        """`text` cut to at most `maximum` characters, before a marker the cut would split."""
        for marker in self._markers.finditer(text):
            if marker.start() >= maximum:
                break
            if maximum < marker.end():
                return text[: marker.start()]
        return text[:maximum]


_SETTLING_PASSES: Final = 4
