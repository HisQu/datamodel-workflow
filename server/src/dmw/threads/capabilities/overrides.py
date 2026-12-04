"""Overrides as resolution rules (capabilities.md CAP-1, CAP-4): a project's reviewed
`capability_overrides` items and, for every Thread of the installation, an operator file of
the same shape (`threads.capability_overrides_file`).
"""

from __future__ import annotations

import fnmatch
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict, ValidationError

from dmw.content.public.process import CapabilityOverrideEntry
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads.domain.capability_basis import CapabilitySource

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.public.process import CapabilityOverridesContent
    from dmw.kernel.capability_vocabulary import CapabilityVocabulary

WILDCARDS = frozenset("*?[")


@dataclass(frozen=True, slots=True)
class OverrideRule:
    source: CapabilitySource
    route_kind: str
    route_match: str
    model_match: str
    key: str
    value: bool | int | str
    note: str
    reference: str | None
    """The item version (`<item id>@<blob>`) of a project override; `None` for the file."""

    def matches(self, route_kind: str, route_identity: str, model_id: str | None) -> bool:
        """`model_id` `None` is an agent's default model, which only `*` matches."""
        if route_kind != self.route_kind or not fnmatch.fnmatchcase(
            route_identity, self.route_match
        ):
            return False
        if model_id is None:
            return self.model_match == "*"
        return fnmatch.fnmatchcase(model_id, self.model_match)

    @property
    def specificity(self) -> int:
        """Literal characters in both globs: the more an entry names, the more it decides."""
        return sum(
            1 for character in self.route_match + self.model_match if character not in WILDCARDS
        )


def project_rules(reference: str, content: CapabilityOverridesContent) -> tuple[OverrideRule, ...]:
    return tuple(
        OverrideRule(
            source=CapabilitySource.OVERRIDE_PROJECT,
            route_kind=entry.route_kind.value,
            route_match=entry.route_match,
            model_match=entry.model_match,
            key=entry.key,
            value=entry.value,
            note=entry.note,
            reference=reference,
        )
        for entry in content.entries
    )


class _InstallationFile(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    overrides: tuple[CapabilityOverrideEntry, ...] = ()


def load_installation_rules(
    configured_file: str, vocabulary: CapabilityVocabulary
) -> tuple[OverrideRule, ...]:
    """The operator's file, or none when the setting is empty."""
    if not configured_file:
        return ()
    try:
        parsed = _InstallationFile.model_validate(
            tomllib.loads(Path(configured_file).read_text(encoding="utf-8"))
        )
    except (OSError, tomllib.TOMLDecodeError, ValidationError) as error:
        message = "The capability overrides file cannot be read or is invalid."
        raise _invalid_file(message) from error
    for entry in parsed.overrides:
        definition = vocabulary.definition(entry.key)
        if definition is None or not definition.value_type.accepts(entry.value):
            message = (
                f"The capability overrides file names '{entry.key}' with a value the "
                "vocabulary does not take."
            )
            raise _invalid_file(message)
    return tuple(
        OverrideRule(
            source=CapabilitySource.OVERRIDE_INSTALLATION,
            route_kind=entry.route_kind.value,
            route_match=entry.route_match,
            model_match=entry.model_match,
            key=entry.key,
            value=entry.value,
            note=entry.note,
            reference=None,
        )
        for entry in parsed.overrides
    )


def decisive_rules(
    rules: Sequence[OverrideRule], route_kind: str, route_identity: str, model_id: str | None
) -> dict[str, tuple[OverrideRule, ...]]:
    """Per key, the most specific matching rules of one source. More than one rule left
    with different values is a conflict the caller reports."""
    by_key: dict[str, list[OverrideRule]] = {}
    for rule in rules:
        if rule.matches(route_kind, route_identity, model_id):
            by_key.setdefault(rule.key, []).append(rule)
    decisive: dict[str, tuple[OverrideRule, ...]] = {}
    for key, matching in by_key.items():
        best = max(rule.specificity for rule in matching)
        decisive[key] = tuple(rule for rule in matching if rule.specificity == best)
    return decisive


def _invalid_file(message: str) -> DmwError:
    return DmwError(
        ErrorCode.CONFIGURATION_INVALID,
        message,
        details={"setting": "threads.capability_overrides_file"},
    )
