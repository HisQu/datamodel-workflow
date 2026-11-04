"""The ontology terms listing's body: the namespaces the modules declare (b89, the orchestrator's
notice of 4 Nov: an additive `namespaces: [{prefix, namespace}]`, sorted by prefix)."""

from __future__ import annotations

from dmw.api.routes.content.project_content.ontology_bodies import OntologyTermListingBody
from dmw.content.public.services import OntologyTermListing
from dmw.kernel.ids import CollectionId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId


def test_the_listing_names_its_declared_namespaces_by_prefix() -> None:
    listing = OntologyTermListing(
        content_version=CollectionVersionRef(
            collection_id=CollectionId.generate(), commit=GitObjectId("c" * 40)
        ),
        modules=(),
        terms=(),
        namespaces={
            "ext": "http://example.invalid/fictional-extension#",
            "ex": "http://example.invalid/fictional#",
        },
    )

    body = OntologyTermListingBody.of(listing).model_dump()

    assert body["namespaces"] == [
        {"prefix": "ex", "namespace": "http://example.invalid/fictional#"},
        {"prefix": "ext", "namespace": "http://example.invalid/fictional-extension#"},
    ]
