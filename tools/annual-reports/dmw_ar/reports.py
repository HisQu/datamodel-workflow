"""The committed source list `reports.toml`: which reports, from where, pinned how, and the
settings for converting them (ingestion IN-7).

    format = "dmw-annual-reports/1"
    [defaults]                      # conversion settings, each overridable per report
    document_outline_level = 2
    …
    [[reports]]
    id = "bayer-2025-de"            # <company>-<fiscal year>-<language>
    company = "Bayer AG"
    fiscal_year = 2025
    language = "de"
    title = "Geschäftsbericht 2025"
    url = "https://…"               # where `fetch` downloads it
    official_url = "https://…"      # optional: the company's own address, if `url` mirrors it
    sha256 = "…"                    # written by `fetch --pin`; empty until then
    part_types = [["(?i)anhang", "notes"], …]   # optional: replaces the defaults' rules
    exclude_sections_extra = […]    # optional: titles to exclude besides the defaults

Patterns are Python regular expressions on outline titles, both compared in Unicode NFC:
a PDF may write "ü" as "u" and a combining diaeresis, which a pattern with "ü" would
otherwise miss (Bayer 2025's note 34). The same list, as a JSON value,
is what DMW's "Ingest a report" Workflow reads as a reviewed artifact (`reports_from_value`).
"""

from __future__ import annotations

import re
import tomllib
import unicodedata
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

REPORTS_FORMAT: Final = "dmw-annual-reports/1"
PART_TYPES: Final = frozenset(
    {
        "management_report",
        "primary_statements",
        "notes",
        "sustainability_statement",
        "auditor_report",
        "other",
    }
)
_REPORT_ID: Final = re.compile(r"^[a-z0-9][a-z0-9-]{0,60}-\d{4}-[a-z]{2}$")
_LANGUAGE: Final = re.compile(r"^[a-z]{2}$")
_SHA256: Final = re.compile(r"^(?:[0-9a-f]{64})?$")
_SETTING_NAMES: Final = (
    "document_outline_level",
    "maximum_document_characters",
    "header_footer_band",
    "repeat_minimum_pages",
    "hyphenation_keep_before",
    "exclude_sections",
)


class ReportsFileError(Exception):
    """reports.toml is missing or not as described above."""


@dataclass(frozen=True, slots=True)
class ConversionSettings:
    document_outline_level: int
    """Outline level whose nodes become documents (2: the chapters of each part)."""
    maximum_document_characters: int
    """A chapter longer than this is split at its next outline level."""
    header_footer_band: float
    """Fraction of the page height at top and bottom where page furniture is looked for."""
    repeat_minimum_pages: int
    """A line in the band is furniture if it repeats on at least this many pages."""
    hyphenation_keep_before: frozenset[str]
    exclude_sections: tuple[re.Pattern[str], ...]


@dataclass(frozen=True, slots=True)
class ReportSource:
    id: str
    company: str
    fiscal_year: int
    language: str
    title: str
    url: str
    official_url: str | None
    sha256: str
    """Empty until pinned."""
    part_types: tuple[tuple[re.Pattern[str], str], ...]
    settings: ConversionSettings

    @property
    def file_name(self) -> str:
        return f"{self.id}.pdf"

    def part_type_of(self, titles_nearest_first: list[str]) -> str:
        for title in titles_nearest_first:
            for pattern, part_type in self.part_types:
                if pattern.search(_composed(title)):
                    return part_type
        return "other"

    def is_excluded(self, title: str) -> bool:
        composed = _composed(title)
        return any(pattern.search(composed) for pattern in self.settings.exclude_sections)


def _composed(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def read_reports(path: Path) -> tuple[ReportSource, ...]:
    """The listed reports, in file order."""
    try:
        value = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as error:
        message = f"{path} cannot be read: {error}"
        raise ReportsFileError(message) from error
    return reports_from_value(value, origin=str(path))


def reports_from_value(
    value: Mapping[str, object], *, origin: str = "The source list"
) -> tuple[ReportSource, ...]:
    """The listed reports of a source list already parsed (TOML or its JSON form)."""
    if value.get("format") != REPORTS_FORMAT:
        message = f"{origin} is not a {REPORTS_FORMAT} file."
        raise ReportsFileError(message)
    defaults = _table(value.get("defaults", {}), "defaults")
    reports = value.get("reports")
    if not isinstance(reports, list) or not reports:
        message = f"{origin} lists no reports."
        raise ReportsFileError(message)
    sources = [_report(_table(entry, "reports"), defaults) for entry in reports]
    ids = [source.id for source in sources]
    duplicates = sorted({report_id for report_id in ids if ids.count(report_id) > 1})
    if duplicates:
        message = f"{origin} lists these reports more than once: {', '.join(duplicates)}"
        raise ReportsFileError(message)
    return tuple(sources)


def _report(entry: dict[str, object], defaults: dict[str, object]) -> ReportSource:
    report_id = _text(entry, "id", _REPORT_ID)
    overrides: dict[str, object] = {name: entry[name] for name in _SETTING_NAMES if name in entry}
    merged = {**defaults, **overrides}
    extra = _texts(entry.get("exclude_sections_extra", []), f"{report_id}: exclude_sections_extra")
    exclusions = [*_texts(merged.get("exclude_sections", []), "exclude_sections"), *extra]
    settings = ConversionSettings(
        document_outline_level=_integer(merged, "document_outline_level", 1, 6),
        maximum_document_characters=_integer(merged, "maximum_document_characters", 100, 10**7),
        header_footer_band=_fraction(merged, "header_footer_band"),
        repeat_minimum_pages=_integer(merged, "repeat_minimum_pages", 2, 10**4),
        hyphenation_keep_before=frozenset(
            _texts(merged.get("hyphenation_keep_before", []), "hyphenation_keep_before")
        ),
        exclude_sections=tuple(_pattern(text, report_id) for text in exclusions),
    )
    part_types: list[tuple[re.Pattern[str], str]] = []
    rules = entry.get("part_types", defaults.get("part_types", []))
    for rule in _list(rules, f"{report_id}: part_types"):
        pair = _list(rule, f"{report_id}: part_types")
        if len(pair) != 2 or not isinstance(pair[0], str) or pair[1] not in PART_TYPES:
            message = (
                f"{report_id}: each part_types rule is [pattern, one of {sorted(PART_TYPES)}]."
            )
            raise ReportsFileError(message)
        part_types.append((_pattern(pair[0], report_id), str(pair[1])))
    official_url = entry.get("official_url")
    return ReportSource(
        id=report_id,
        company=_text(entry, "company"),
        fiscal_year=_integer(entry, "fiscal_year", 1900, 2100),
        language=_text(entry, "language", _LANGUAGE),
        title=_text(entry, "title"),
        url=_https(_text(entry, "url"), report_id),
        official_url=None if official_url is None else _https(str(official_url), report_id),
        sha256=_text(entry, "sha256", _SHA256, allow_empty=True),
        part_types=tuple(part_types),
        settings=settings,
    )


def _table(value: object, what: str) -> dict[str, object]:
    if not isinstance(value, dict):
        message = f"reports.toml: '{what}' is not a table."
        raise ReportsFileError(message)
    return {str(name): member for name, member in value.items()}


def _list(value: object, what: str) -> list[object]:
    if not isinstance(value, list):
        message = f"reports.toml: '{what}' is not a list."
        raise ReportsFileError(message)
    return list(value)


def _texts(value: object, what: str) -> list[str]:
    items = _list(value, what)
    if not all(isinstance(item, str) for item in items):
        message = f"reports.toml: '{what}' must list texts."
        raise ReportsFileError(message)
    return [str(item) for item in items]


def _text(
    entry: dict[str, object],
    name: str,
    pattern: re.Pattern[str] | None = None,
    *,
    allow_empty: bool = False,
) -> str:
    value = entry.get(name)
    valid = isinstance(value, str) and (allow_empty or value.strip())
    if not valid or (pattern is not None and not pattern.match(str(value))):
        message = f"reports.toml: '{name}' is missing or not valid ({entry.get('id', '?')})."
        raise ReportsFileError(message)
    return str(value)


def _integer(entry: dict[str, object], name: str, minimum: int, maximum: int) -> int:
    value = entry.get(name)
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        message = f"reports.toml: '{name}' must be a whole number from {minimum} to {maximum}."
        raise ReportsFileError(message)
    return value


def _fraction(entry: dict[str, object], name: str) -> float:
    value = entry.get(name)
    if isinstance(value, bool) or not isinstance(value, int | float) or not 0 < value < 0.5:
        message = f"reports.toml: '{name}' must be a fraction between 0 and 0.5."
        raise ReportsFileError(message)
    return float(value)


def _pattern(text: str, report_id: str) -> re.Pattern[str]:
    try:
        return re.compile(_composed(text))
    except re.error as error:
        message = f"reports.toml ({report_id}): the pattern {text!r} is not valid: {error}"
        raise ReportsFileError(message) from error


def _https(url: str, report_id: str) -> str:
    if not url.startswith("https://"):
        message = f"reports.toml ({report_id}): URLs must be https."
        raise ReportsFileError(message)
    return url
