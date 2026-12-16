"""The ontology terms listing's body: the namespaces the modules declare (b89, the orchestrator's
notice of 4 Nov: an additive `namespaces: [{prefix, namespace}]`, sorted by prefix), and each
module's own release and upstream pin (issue #247, Daniel's D-4)."""

from __future__ import annotations

from dmw.api.routes.content.project_content.ontology_bodies import OntologyTermListingBody
from dmw.content.public.project import CheckedGraph
from dmw.content.public.reviews import UpstreamModule, UpstreamModules
from dmw.content.public.services import ModuleOrigin, OntologyModuleSummary, OntologyTermListing
from dmw.kernel.ids import CollectionId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef

VERSION = CollectionVersionRef(collection_id=CollectionId.generate(), commit=GitObjectId("c" * 40))
PINNED = "01a15806-d722-75c5-a78e-28ba8305c95a"
OWN = "01a15806-d722-75c5-a78e-28ba8305c95b"


def test_the_listing_names_its_declared_namespaces_by_prefix() -> None:
    listing = OntologyTermListing(
        content_version=VERSION,
        modules=(),
        terms=(),
        namespaces={
            "ext": "http://example.invalid/fictional-extension#",
            "ex": "http://example.invalid/fictional#",
        },
    )

    body = OntologyTermListingBody.of(listing, None).model_dump()

    assert body["namespaces"] == [
        {"prefix": "ex", "namespace": "http://example.invalid/fictional#"},
        {"prefix": "ext", "namespace": "http://example.invalid/fictional-extension#"},
    ]


def _module(item_id: str, release: str | None) -> OntologyModuleSummary:
    return OntologyModuleSummary(
        reference=VersionRef.parse(f"{item_id}@{'a' * 40}"),
        name="Fictional harbour",
        origin=ModuleOrigin(graph=CheckedGraph.MODEL, library=None, core=False),
        release=release,
    )


def test_each_module_names_its_own_release_and_the_upstream_file_it_is_pinned_to() -> None:
    listing = OntologyTermListing(
        content_version=VERSION,
        modules=(_module(PINNED, "0.8.1"), _module(OWN, None)),
        terms=(),
        namespaces={},
    )
    pins = UpstreamModules(
        modules=(
            UpstreamModule(
                module=PINNED,
                repository="https://example.invalid/harbour/ontology",
                commit="1" * 40,
                path="src/harbour.ttl",
                sha256="2" * 64,
                licence="CC0 1.0",
            ),
        )
    )

    pinned, own = OntologyTermListingBody.of(listing, pins).model_dump()["modules"]

    assert (pinned["release"], pinned["upstream"]) == (
        "0.8.1",
        {
            "repository": "https://example.invalid/harbour/ontology",
            "commit": "1" * 40,
            "path": "src/harbour.ttl",
            "licence": "CC0 1.0",
            "modified": False,
            "shareable": True,
            "permission": None,
            "file_link": None,  # a host whose file pages DMW doesn't know
        },
    )
    assert (own["release"], own["upstream"]) == (None, None)


def test_a_pin_stored_with_a_credential_still_lists_and_shows_only_host_and_path() -> None:
    # Spec (the orchestrator, 30 Nov): admission refuses such a pin; one already stored must
    # not break the listing, and its readers see the safe projection.
    marker = "fictional-marker"
    listing = OntologyTermListing(
        content_version=VERSION, modules=(_module(PINNED, None),), terms=(), namespaces={}
    )
    pins = UpstreamModules(
        modules=(
            UpstreamModule(
                module=PINNED,
                repository=f"https://fictional-user:{marker}@example.invalid/harbour.git?t={marker}",
                commit="1" * 40,
                path="src/harbour.ttl",
                sha256="2" * 64,
            ),
        )
    )

    (pinned,) = OntologyTermListingBody.of(listing, pins).model_dump()["modules"]

    assert pinned["upstream"]["repository"] == "https://example.invalid/harbour.git"
    assert marker not in str(pinned)
