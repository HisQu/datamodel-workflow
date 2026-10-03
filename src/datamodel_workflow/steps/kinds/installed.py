"""The single registration list; implementations own their complete contracts."""

from dataclasses import replace
from datamodel_workflow.steps.registry import ResultCodec, StepRegistry
from datamodel_workflow.extraction.release import (
    ExtractionRelease,
    PublishedCandidate,
    verify_release,
    verify_published_candidate,
)
from datamodel_workflow.steps.kinds import (
    annotate,
    cq,
    plan,
    tbox,
    abox,
    shacl,
    model,
    verify_abox,
    ai_review,
    extract,
    map,
    review,
    edit,
    decide,
    accept,
)

SPECS = tuple(
    replace(module.SPEC, output=replace(module.SPEC.output, check=module.SPEC.check))
    for module in (
        annotate,
        cq,
        plan,
        tbox,
        abox,
        shacl,
        model,
        verify_abox,
        ai_review,
        extract,
        map,
        review,
        edit,
        decide,
        accept,
    )
)
REGISTRY = StepRegistry(
    {spec.kind: spec for spec in SPECS},
    external_codecs={
        "candidate": ResultCodec(
            "candidate",
            PublishedCandidate,
            "urn:dmw:PublishedCandidate",
            verify=lambda value: verify_published_candidate(
                PublishedCandidate.model_validate(value)
            ),
        ),
        "release": ResultCodec(
            "release",
            ExtractionRelease,
            "urn:dmw:ExtractionRelease",
            verify=lambda value: verify_release(
                ExtractionRelease.model_validate(value)
            ),
        ),
    },
)
