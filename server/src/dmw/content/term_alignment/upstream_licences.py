"""The licence of a pinned upstream file, and what it allows DMW to do with its item (built
provisionally 2026-12-09, awaiting acceptance; the pins are `upstream_modules.py`'s).

- An import takes each pin's licence from the files it reads (`planned_import`): the one
  licence the file's ontology header declares (`dcterms:license` or `cc:license`), else the
  one licence the other files of that import declare, as an ontology split over several files
  declares it in one header; else the pin keeps its own. A Creative Commons licence IRI is
  kept by its short name (`CC BY-NC-ND 4.0`), as people write pins; any other value as the
  file gives it.
- A pinned item may be edited in DMW; it is then modified from its upstream file
  (`modified_items`), which the item and a review show. A licence that forbids derivatives
  (a Creative Commons `ND` licence) forbids sharing adapted material, not making it (the
  ND 4.0 legal code, §2(a)(1)(B); the orchestrator's reading of 9 Dec): so DMW refuses to
  make a modified item under such a licence public (`require_shareable`), and shares an
  unmodified one with its licence. A licence binds licensees, not its licensor: a project's
  own modules are never refused, and a pin whose recorded licensor's permission
  (`LicencePermission`) allows publishing changes lifts the refusal for its item; use within
  the project needs no permission. A non-commercial licence needs no
  mechanism; the item shows it.

Pure.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.ontology.model_graph import header_value
from dmw.content.rdf.terms import Iri
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping

    from dmw.content.rdf.terms import RdfTriple
    from dmw.content.term_alignment.upstream_modules import UpstreamModule, UpstreamModules

LICENCE_PREDICATES: Final = frozenset(
    {Iri("http://purl.org/dc/terms/license"), Iri("http://creativecommons.org/ns#license")}
)
_CREATIVE_COMMONS: Final = re.compile(
    r"^https?://creativecommons\.org/(?:licenses/(?P<code>[a-z-]+)|publicdomain/(?P<domain>zero))"
    r"/(?P<version>[0-9.]+)/?(?:legalcode(?:\.[a-z-]+)?)?$"
)


def declared_licence(triples: Iterable[RdfTriple]) -> str | None:
    """The licence a file's one ontology header declares, by `licence_name`; `None` where it
    declares none, several, or no single licence."""
    declared = header_value(triples, LICENCE_PREDICATES)
    return None if declared is None else licence_name(declared)


def licence_name(declared: str) -> str:
    """A Creative Commons licence IRI by its short name (`https://creativecommons.org/
    licenses/by-nc-nd/4.0/` is `CC BY-NC-ND 4.0`, CC0 is `CC0 1.0`); any other text as it
    is."""
    found = _CREATIVE_COMMONS.fullmatch(declared.strip())
    if found is None:
        return declared
    if found["domain"] is not None:
        return f"CC0 {found['version']}"
    return f"CC {found['code'].upper()} {found['version']}"


def forbids_derivatives(licence: str | None) -> bool:
    """Whether a pin's licence forbids derivatives: a Creative Commons licence with `ND`,
    however it is written (short name, SPDX ID or licence IRI)."""
    if licence is None:
        return False
    words = re.split(r"[^a-z0-9]+", licence.lower())
    return ("cc" in words or "creativecommons" in words) and "nd" in words


def may_share_changed(pin: UpstreamModule) -> bool:
    """Whether a version of the pinned file changed in DMW may be made public: its licence
    allows derivatives, or the licensor's permission on the pin covers publishing changes."""
    permitted = pin.permission is not None and pin.permission.allows_publishing_changes
    return permitted or not forbids_derivatives(pin.licence)


@dataclass(frozen=True, slots=True)
class ChangedUpstreamItem:
    """A pinned item a change set changes away from its upstream file, as its review shows
    it."""

    pin: UpstreamModule
    name: str
    shareable: bool
    """`may_share_changed`: whether a publication may carry it as changed."""


def modified_items(pins: UpstreamModules, stored_sha256: Mapping[str, str]) -> frozenset[str]:
    """The pinned items, by item ID, whose stored file (`stored_sha256`, of the items the
    version holds) is not the one derived from their upstream file (the pin's
    `item_sha256`): edited in DMW since. A pin without `item_sha256` can't show its item is
    unchanged, so its item counts as modified, as `lost_local_edits` counts it as edited."""
    return frozenset(
        pin.module
        for pin in pins.modules
        if (stored := stored_sha256.get(pin.module)) is not None and stored != pin.item_sha256
    )


def require_shareable(
    pins: UpstreamModules, modified: Collection[str], shared: Collection[str] | None = None
) -> None:
    """Refuse to make public a modified item (`modified_items`) whose licence forbids sharing
    derivatives (`forbids_derivatives`) unless the licensor's permission covers publishing
    changes (`may_share_changed`):
    `INVALID_VALUE` with the rule `no_derivatives`, naming each such item and its licence.
    `shared` names the items a publication carries; `None` for all. An unmodified item is
    shared as its owners published it. Only pins are read: a licence binds the licensees, so
    a project's own modules, which it authors, are never refused."""
    refused = [
        pin
        for pin in pins.modules
        if pin.module in modified
        and not may_share_changed(pin)
        and (shared is None or pin.module in shared)
    ]
    if not refused:
        return
    licences = ", ".join(sorted({str(pin.licence) for pin in refused}))
    raise DmwError(
        ErrorCode.INVALID_VALUE,
        f"This would publish {len(refused)} item{'s' if len(refused) != 1 else ''} pinned to "
        f"upstream files under {licences}, changed in DMW since they were imported. That "
        "licence allows no modified version to be shared: import the owners' file again, "
        "propose the change to them, or record on the pin their permission to publish changes.",
        details={
            "rule": "no_derivatives",
            "items": [pin.module for pin in refused],
            "licences": [str(pin.licence) for pin in refused],
        },
    )
