"""Synthetic accepted-export fixtures; only real loaders confer authority."""

import hashlib
from datetime import UTC, datetime

from datamodel_workflow.corpus.models import CorpusReadAccessDenied
from datamodel_workflow.core.errors import ResourceNotFound
from datamodel_workflow.extraction.release import (
    AcceptedExtraction,
    AcceptedExtractionRef,
    ExtractionRelease,
)
from datamodel_workflow.rdf.graphs import RdfInput
from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.datamodel.validation.models import (
    CompetencyQuestion,
    ExpectedAnswer,
    ValidationInput,
    ValidationPolicy,
)


def rdf(path, text):
    content = text.encode("utf-8")
    return RdfInput(path, content, hashlib.sha256(content).hexdigest())


def accepted():
    source = DocumentRef(
        project_id="engineering",
        corpus_id="manuals",
        document_id="motor-alpha",
        revision="source-r1",
        text_sha256="1" * 64,
    )
    module = rdf(
        "schema.ttl",
        """@prefix ex: <urn:test:> .
        @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
        ex:Motor rdfs:subClassOf ex:Machine .
        ex:ontology_individual ex:label "unrelated" .""",
    )
    abox = rdf(
        "accepted.ttl",
        '<urn:test:motor> <urn:test:label> "motor" ; <urn:test:evidence> [ <urn:test:quote> "exact" ] .',
    )
    cq = CompetencyQuestion(
        "label",
        "Has label",
        "fixture",
        "r1",
        "machines",
        "corpus",
        'ASK { <urn:test:motor> <urn:test:label> "motor" }',
        expected=ExpectedAnswer("review-1", ask=True),
    )
    contract = ValidationInput(
        "2" * 64,
        (module,),
        abox,
        shapes=rdf("shapes.ttl", "<urn:test:shape> <urn:test:path> <urn:test:label> ."),
        cqs=(cq,),
        policy=ValidationPolicy(scope="corpus", max_seconds=20),
    )
    # Loader-contract fixtures intentionally do not create release authority. The
    # owning release/acceptance suite and second-domain scenario test that gate.
    release = ExtractionRelease.model_construct(
        project_id="engineering",
        owner_id="alice",
        branch="main",
        release_sha256="3" * 64,
    )
    return AcceptedExtraction(
        release,
        source,
        1,
        datetime(2026, 9, 30, tzinfo=UTC),
        "accepted-op",
        abox,
        rdf(
            "provenance.nt", "<urn:test:accepted> <urn:test:action> <urn:test:human> ."
        ),
        "4" * 64,
        "5" * 64,
        "dataset-r1",
        contract,
    )


def reference(record):
    return AcceptedExtractionRef(
        project_id="engineering",
        branch="main",
        source=record.source,
        accepted_revision=1,
        release_sha256="3" * 64,
    )


class Loader:
    def __init__(self, record):
        self.record = record
        self.revoked = False

    async def __call__(self, scope, selection):
        if scope.owner_id != "alice" or scope.project_id != "engineering":
            raise ResourceNotFound("accepted record not found")
        if self.revoked:
            raise CorpusReadAccessDenied("grant revoked")
        if selection != reference(self.record):
            raise ResourceNotFound("exact accepted selection not found")
        return self.record
