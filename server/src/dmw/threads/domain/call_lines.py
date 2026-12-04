"""Tool-owned bilingual call templates, shared by MCP calls and built-in steps."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, override

from dmw.kernel.checks import CheckStatus
from dmw.threads.domain.turn_entries import ToolCallLine

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue


@dataclass(frozen=True, slots=True)
class CallLine:
    """How a tool says in one line what a call did and what came back, in each UI language.
    `{field}` names recorded metadata; `{count:singular|plural}` selects a noun.
    `{state:status}` translates a status in German without changing recorded codes."""

    en: str
    de: str


_MAXIMUM_VALUE: Final = 80
_MAXIMUM_LINE: Final = 300


def _shown(value: JsonValue) -> str:
    """A recorded value as the line shows it: lists joined, long text cut."""
    if isinstance(value, list):
        text = ", ".join(_shown(part) for part in value)
    elif value is None:
        text = "\N{EN DASH}"
    else:
        text = str(value)
    return text if len(text) <= _MAXIMUM_VALUE else f"{text[: _MAXIMUM_VALUE - 1]}…"


_GERMAN_STATUSES: Final = {
    "pass": "bestanden",
    "passed": "bestanden",
    "fail": "fehlgeschlagen",
    "failed": "fehlgeschlagen",
    "cannot_run": "nicht ausführbar",
    "pending": "ausstehend",
    "running": "läuft",
    "completed": "abgeschlossen",
    "incomplete": "unvollständig",
    "active": "aktiv",
    "proposed": "vorgeschlagen",
    "stale": "veraltet",
    "retired": "stillgelegt",
    "discarded": "verworfen",
    "open": "offen",
    "sent_back": "zurückgegeben",
    "merged": "zusammengeführt",
    "scrapped": "verworfen",
    "published": "veröffentlicht",
    "skipped": "übersprungen",
    "dry run": "Probelauf",
    "draft opened": "Entwurf eröffnet",
    "already open": "bereits offen",
    "base rewritten": "Basis neu geschrieben",
    "moved since import": "seit dem Import geändert",
    "nothing upstream": "nichts vorzuschlagen",
}


@dataclass(frozen=True, slots=True)
class _LineValue:
    value: JsonValue
    language: str

    @override
    def __format__(self, spec: str) -> str:
        if spec == "status":
            text = _shown(self.value)
            return _GERMAN_STATUSES.get(text, text) if self.language == "de" else text
        if "|" in spec:
            singular, plural = spec.split("|", 1)
            return f"{_shown(self.value)} {singular if self.value == 1 else plural}"
        return _shown(self.value)


def fill_call_line(
    line: CallLine, arguments: dict[str, JsonValue], result_summary: dict[str, JsonValue]
) -> ToolCallLine | None:
    """The line with the call's values, or `None` when it names a field the call lacks."""
    values = {**arguments, **result_summary}
    en_values = {name: _LineValue(value, "en") for name, value in values.items()}
    de_values = {name: _LineValue(value, "de") for name, value in values.items()}
    try:
        en, de = line.en.format_map(en_values), line.de.format_map(de_values)
    except (KeyError, IndexError, ValueError):
        return None
    return ToolCallLine(en=en[:_MAXIMUM_LINE], de=de[:_MAXIMUM_LINE])


def found_call_line(
    line: CallLine, arguments: dict[str, JsonValue], result_summary: dict[str, JsonValue]
) -> ToolCallLine | None:
    """A lookup's line, where `{outcome}` says whether the result summary's `found` holds."""
    found = result_summary.get("found")
    if not isinstance(found, bool):
        return None
    outcome = CallLine(
        en="found" if found else "not found", de="gefunden" if found else "nicht gefunden"
    )
    return fill_call_line(
        CallLine(
            en=line.en.replace("{outcome}", outcome.en),
            de=line.de.replace("{outcome}", outcome.de),
        ),
        arguments,
        result_summary,
    )


def check_call_line(
    status: CheckStatus | None, counts: Mapping[CheckStatus, int]
) -> ToolCallLine | None:
    """The shared result phrase, from adapter-normalized counts of every check."""
    passed = counts.get(CheckStatus.PASSED, 0)
    failed = counts.get(CheckStatus.FAILED, 0)
    not_run = sum(counts.values()) - passed - failed
    if passed and not failed and not not_run and status == CheckStatus.PASSED:
        return fill_call_line(CallLine(en="Passed", de="Bestanden"), {}, {})
    parts = [
        line
        for count, line in (
            (failed, CallLine(en="{failed} failed", de="{failed} fehlgeschlagen")),
            (passed, CallLine(en="{passed} passed", de="{passed} bestanden")),
            (not_run, CallLine(en="{not_run} not run", de="{not_run} nicht ausgeführt")),
        )
        if count
    ] or [CallLine(en="{passed} passed", de="{passed} bestanden")]
    return fill_call_line(
        CallLine(
            en=" · ".join(line.en for line in parts), de=" · ".join(line.de for line in parts)
        ),
        {},
        {"failed": failed, "passed": passed, "not_run": not_run},
    )
