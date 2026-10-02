"""The single registration list; implementations own their complete contracts."""

from dataclasses import replace
from datamodel_workflow.steps.registry import ResultCodec, StepRegistry
from datamodel_workflow.extraction.release import ExtractionRelease, verify_release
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
        "release": ResultCodec(
            "release",
            ExtractionRelease,
            "urn:dmw:ExtractionRelease",
            verify=lambda value: verify_release(
                ExtractionRelease.model_validate(value)
            ),
        )
    },
)
