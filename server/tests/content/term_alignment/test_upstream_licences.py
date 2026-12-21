"""The licence of a pinned upstream file and what it allows:
an import takes each pin's licence from the files' own headers and
renames a module to its file's new release; a pinned item changed in DMW is never made public
under a licence that forbids sharing derivatives, unless the licensor's recorded permission
covers publishing changes (the orchestrator, 9 Dec: a permission has a scope). Pure;
fictional modules, licences as their owners write them."""

from __future__ import annotations

import hashlib
from datetime import date
from typing import Final

import pytest

from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.term_alignment.upstream_imports import RequestedVersion, planned_import
from dmw.content.term_alignment.upstream_items import unversioned
from dmw.content.term_alignment.upstream_licences import (
    declared_licence,
    forbids_derivatives,
    modified_items,
    require_shareable,
)
from dmw.content.term_alignment.upstream_modules import (
    LicencePermission,
    UpstreamModule,
    UpstreamModules,
)
from dmw.kernel.errors import DmwError, ErrorCode

SYNTAX: Final = OxigraphRdfSyntax()
REPOSITORY: Final = "https://github.com/Fictional/Ontology"
STANDARD: Final = "https://github.com/fictional-w3c/time"
OLD: Final = "a" * 40
NEW: Final = "b" * 40
CC: Final = "https://creativecommons.org"
ND_IRI: Final = f"{CC}/licenses/by-nc-nd/4.0/"
PREFIXES: Final = (
    "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
    "@prefix dcterms: <http://purl.org/dc/terms/> .\n"
    "@prefix cc: <http://creativecommons.org/ns#> .\n"
    "@prefix ex: <https://example.invalid/onto#> .\n"
)


def _header(statements: str) -> str:
    return f"{PREFIXES}<https://example.invalid/onto> a owl:Ontology {statements} .\n"


def _licence(text: str) -> str | None:
    return declared_licence(SYNTAX.parse_turtle(text.encode(), maximum_triples=100).triples)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (_header(f"; dcterms:license <{ND_IRI}>"), "CC BY-NC-ND 4.0"),
        (_header(f"; cc:license <{CC}/licenses/by/4.0/legalcode>"), "CC BY 4.0"),
        (_header(f"; dcterms:license <{CC}/publicdomain/zero/1.0/>"), "CC0 1.0"),
        (_header('; dcterms:license "Fictional Licence 2"'), "Fictional Licence 2"),
        (
            _header("; dcterms:license <https://example.invalid/licence>"),
            "https://example.invalid/licence",
        ),
        (_header(""), None),  # a header without a licence
        (f"{PREFIXES}ex:Benefice a owl:Class .\n", None),  # a file without a header
        (  # two licences: none is the file's
            _header(f"; dcterms:license <{ND_IRI}>, <{CC}/licenses/by/4.0/>"),
            None,
        ),
    ],
)
def test_a_files_licence_is_the_one_its_ontology_header_declares(
    text: str, expected: str | None
) -> None:
    """A Creative Commons licence IRI reads as its short name, as people write pins."""
    assert _licence(text) == expected


def _pin(number: int, repository: str, path: str, licence: str | None) -> UpstreamModule:
    return UpstreamModule(
        module=f"019a0000-0000-7000-8000-{number:012d}",
        repository=repository,
        commit=OLD,
        path=path,
        sha256=hashlib.sha256(f"old {path}\n".encode()).hexdigest(),
        item_sha256="c" * 64,
        licence=licence,
        ref="core",
    )


def _imported(pins: UpstreamModules, files: dict[str, str]) -> UpstreamModules:
    return planned_import(
        pins,
        version=RequestedVersion(REPOSITORY, "core"),
        commit=NEW,
        files={path: text.encode() for path, text in files.items()},
        item_sha256=lambda _pin, _text: "d" * 64,
        licence_of=lambda _pin, text: _licence(text),
    ).pins


def test_an_import_takes_each_pins_licence_from_the_files_it_reads() -> None:
    """An ontology split over several files declares its licence in one header: the files
    without one take it. Another repository's pin keeps its own."""
    pins = UpstreamModules(
        modules=(
            _pin(1, REPOSITORY, "src/core.ttl", "CC BY 4.0"),
            _pin(2, REPOSITORY, "src/events.ttl", "CC BY 4.0"),
            _pin(3, STANDARD, "rdf/time.ttl", "CC BY 4.0"),
        )
    )

    core, events, time = _imported(
        pins,
        {
            "src/core.ttl": _header(f"; dcterms:license <{ND_IRI}>"),
            "src/events.ttl": f"{PREFIXES}ex:Vacancy a owl:Class .\n",
        },
    ).modules

    assert (core.licence, events.licence, time.licence) == (
        "CC BY-NC-ND 4.0",
        "CC BY-NC-ND 4.0",
        "CC BY 4.0",
    )


def test_files_that_declare_no_one_licence_leave_the_pins_as_they_are() -> None:
    pins = UpstreamModules(
        modules=(
            _pin(1, REPOSITORY, "src/core.ttl", "CC BY 4.0"),
            _pin(2, REPOSITORY, "src/events.ttl", None),
            _pin(3, REPOSITORY, "src/geo.ttl", "CC BY 4.0"),
        )
    )

    core, events, geo = _imported(
        pins,
        {
            "src/core.ttl": f"{PREFIXES}ex:Benefice a owl:Class .\n",
            "src/events.ttl": _header(f"; dcterms:license <{ND_IRI}>"),
            "src/geo.ttl": _header(f"; dcterms:license <{CC}/licenses/by/4.0/>"),
        },
    ).modules

    assert events.licence == "CC BY-NC-ND 4.0", "a file's own licence"
    assert core.licence == "CC BY 4.0", "the import's files disagree, so the pin keeps its own"
    assert geo.licence == "CC BY 4.0"


# Johannes, 16 Dec: "the version is not in the filename but in the file itself": a module's name
# says no version; its file declares it, and the page shows it beside the name.
@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Fictional 0.8.1", "Fictional"),
        ("Fictional 0.11.0: core", "Fictional: core"),
        ("Fictional v0.8: core", "Fictional: core"),
        ("Fictional core (1.2.0)", "Fictional core"),
        ("Fictional process 2.2.0-dev", "Fictional process"),  # a pre-release goes with it
        ("Fictional 1.0.0-rc.1", "Fictional"),
        ("Fictional 2.1.0+179d14eb", "Fictional"),  # build metadata goes with it too
        ("Fictional (v2.1.0+build.5)", "Fictional"),
        ("Fictional 1.0 - extended", "Fictional - extended"),
        # A number glued to a word is part of that word, not a release
        ("Fictional 2.0-compatible profile", "Fictional 2.0-compatible profile"),
        ("Fictional 0.11.0-core", "Fictional 0.11.0-core"),
        ("fictional-0.5.0-py3-none-any.whl", "fictional-0.5.0-py3-none-any.whl"),
        ("Fictional core", "Fictional core"),
        ("Fictional vocabulary:", "Fictional vocabulary:"),  # no number: nothing stripped
        ("OWL-Time (W3C)", "OWL-Time (W3C)"),
        ("Fictional10.8.1", "Fictional10.8.1"),  # only a number of its own
        ("0.8.1", "0.8.1"),  # never an empty name
        # The pins' description says no release either; a link keeps its path.
        (
            "Fictional stack: FCO 0.8.1 and RGO 0.11.0, at the RGO 0.11.0 release commit; "
            "see https://example.invalid/ns/1.0/core",
            "Fictional stack: FCO and RGO, at the RGO release commit; "
            "see https://example.invalid/ns/1.0/core",
        ),
    ],
)
def test_an_imported_modules_name_and_the_pins_description_say_no_version(
    name: str, expected: str
) -> None:
    assert unversioned(name) == expected


@pytest.mark.parametrize(
    ("licence", "forbids"),
    [
        ("CC BY-NC-ND 4.0", True),
        ("CC BY-ND 4.0", True),
        ("CC-BY-NC-ND-4.0", True),  # SPDX
        (ND_IRI, True),
        ("CC BY 4.0", False),
        ("CC BY-NC-SA 4.0", False),
        ("Fictional Licence 2", False),
        (None, False),
    ],
)
def test_a_creative_commons_nd_licence_forbids_derivatives_however_written(
    licence: str | None, *, forbids: bool
) -> None:
    assert forbids_derivatives(licence) is forbids


IMPORTED: Final = "1" * 64
EDITED: Final = "2" * 64


def _shared(*pins: UpstreamModule, stored: dict[str, str], shared: set[str] | None = None) -> None:
    held = UpstreamModules(modules=pins)
    require_shareable(held, modified_items(held, stored), shared)


def _pinned(
    number: int, licence: str, permission: LicencePermission | None = None
) -> UpstreamModule:
    return _pin(number, REPOSITORY, f"src/{number}.ttl", licence).model_copy(
        update={"item_sha256": IMPORTED, "permission": permission}
    )


def test_a_pinned_item_changed_in_dmw_is_never_published_under_a_no_derivatives_licence() -> None:
    nd = _pinned(1, "CC BY-NC-ND 4.0")

    with pytest.raises(DmwError) as refused:
        _shared(nd, stored={nd.module: EDITED})

    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert (refused.value.details or {}).get("rule") == "no_derivatives"
    assert (refused.value.details or {}).get("items") == [nd.module]
    assert "CC BY-NC-ND 4.0" in refused.value.message


def test_what_a_licence_allows_is_published() -> None:
    """Unchanged, an item is shared as its owners published it; a licence that allows
    derivatives allows a changed one; a permission that covers publishing changes lifts the
    refusal; a
    publication that doesn't carry the item is not refused for it; and a module the project
    writes itself has no pin, so no licensee's duty."""
    nd = _pinned(1, "CC BY-NC-ND 4.0")
    by = _pinned(2, "CC BY 4.0")
    permitted = _pinned(
        3,
        "CC BY-ND 4.0",
        _permission(allows_publishing_changes=True),
    )
    own = "019a0000-0000-7000-8000-000000000099"

    _shared(nd, by, permitted, stored={nd.module: IMPORTED, by.module: EDITED, own: EDITED})
    _shared(permitted, stored={permitted.module: EDITED})
    _shared(nd, by, stored={nd.module: EDITED}, shared={by.module})


def _permission(*, allows_publishing_changes: bool) -> LicencePermission:
    return LicencePermission(
        granted_by="Fictional Ontology Team",
        granted_on=date(2026, 12, 9),
        scope="Use for the fictional projects' purposes; recorded at https://example.invalid/p",
        allows_publishing_changes=allows_publishing_changes,
    )


def test_a_permission_lifts_the_refusal_only_when_it_covers_publishing_changes() -> None:
    """The licensor's concern: no one publishes a changed version they have never seen. A
    permission for use within the projects says nothing about publishing changes."""
    in_scope = _pinned(1, "CC BY-NC-ND 4.0", _permission(allows_publishing_changes=False))

    with pytest.raises(DmwError) as refused:
        _shared(in_scope, stored={in_scope.module: EDITED})

    assert (refused.value.details or {}).get("rule") == "no_derivatives"
    assert (
        LicencePermission.model_validate(
            {"granted_by": "Fictional", "granted_on": "2026-12-09", "scope": "Fictional use"}
        ).allows_publishing_changes
        is False
    ), "a permission covers publishing changes only if it says so"


def test_a_pin_that_cannot_show_its_item_is_unchanged_counts_it_as_changed() -> None:
    """Pins written before item hashes: nothing is published on a guess."""
    unknown = _pinned(1, "CC BY-NC-ND 4.0").model_copy(update={"item_sha256": None})

    assert modified_items(UpstreamModules(modules=(unknown,)), {unknown.module: IMPORTED}) == {
        unknown.module
    }
