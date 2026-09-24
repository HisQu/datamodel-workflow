"""Synthetic draft contract checks; no ontology or historical approval implied."""

from __future__ import annotations

import json
from dataclasses import asdict, replace

import pytest

from src.datamodel_workflow.datamodel_snapshots.models import (
    SnapshotManifest,
    git_blob_sha,
)
from src.datamodel_workflow.extraction.candidate import (
    prepare_candidate,
    verify_candidate,
)
from src.datamodel_workflow.generation.context import PromptSource
from src.datamodel_workflow.validation.identity import digest, report_identity
from src.datamodel_workflow.validation.models import (
    CompetencyQuestion,
    ContentInput,
    ExpectedAnswer,
    RdfInput,
    ValidationInput,
    ValidationPolicy,
)

PROMPT = """schema_version: 1
id: extract_v1
stages:
  - id: extract
    parser: extract
    validator: extract
    messages:
      - role: system
        template: 'Extract asserted ABox triples from {sources}. Frozen model: {datamodel.relevant}. Constraints: {frozen_constraints}. Return {proposal_schema}. Intent: {intent}'
"""
SOURCE = PromptSource(
    repository="HisQu/test", commit_sha="a" * 40,
    path="prompts/extract.yaml", scope="default",
)


def _rdf(path: str, content: bytes) -> RdfInput:
    return RdfInput(path, content, digest(content))


def _contract(
    *, expected: ExpectedAnswer | None = None, declare_meta_class: bool = False,
) -> ValidationInput:
    ontology = (
        b"<https://example.test/Person> a <http://www.w3.org/2002/07/owl#Class> .\n"
        b"<http://www.w3.org/2000/01/rdf-schema#label> "
        b"a <http://www.w3.org/1999/02/22-rdf-syntax-ns#Property> .\n"
        b"<http://www.w3.org/2002/07/owl#sameAs> "
        b"a <http://www.w3.org/2002/07/owl#ObjectProperty> .\n"
    )
    if declare_meta_class:
        ontology += b"<http://www.w3.org/2002/07/owl#Class> a <http://www.w3.org/2002/07/owl#Class> .\n"
    tbox = _rdf("core.ttl", ontology)
    shapes = _rdf("shapes.ttl", b"<https://example.test/PersonShape> a <http://www.w3.org/ns/shacl#NodeShape> .")
    cq = CompetencyQuestion(
        "people", "Is there a person?", "fixture", "review:1", "core",
        "document", "ASK { ?s a <https://example.test/Person> }", expected=expected,
    )
    cq_bytes = json.dumps({
        "schema_version": 1, "module_id": "core", "cqs": [asdict(cq)],
    }).encode("utf-8")
    catalogue = ContentInput("cqs.json", cq_bytes, digest(cq_bytes))
    module = {
        "module_id": "core", "ontology_iri": "https://example.test/core",
        "declaration_present": True,
        "tbox": {
            "repository": "HisQu/test", "commit_sha": "a" * 40,
            "path": tbox.path, "sha256": tbox.sha256,
            "blob_sha": git_blob_sha(tbox.content),
        },
        "artifacts": [{
            "role": role, "source": {
                "repository": "HisQu/test", "commit_sha": "a" * 40,
                "path": item.path, "sha256": item.sha256,
                "blob_sha": git_blob_sha(item.content),
            },
        } for role, item in (("shapes", shapes), ("cqs", catalogue))],
    }
    manifest = SnapshotManifest.model_validate_json(json.dumps({
        "root_module_ids": ["core"], "modules": [module], "import_edges": [],
    }))
    return ValidationInput(
        closure_sha256=manifest.closure_sha256,
        modules=(tbox,), abox=_rdf("draft-abox.nt", b""), shapes=shapes,
        cqs=(cq,), cq_catalogues={"core": catalogue},
        policy=ValidationPolicy(require_shapes=True),
        manifest_json=manifest.model_dump_json().encode("utf-8"),
        unconstrained_terms={"https://example.test/Person": "fixture only"},
    )


def test_candidate_freezes_prompt_contract_and_draft_authority() -> None:
    contract = _contract()
    candidate = prepare_candidate(prompt_source=SOURCE, prompt_text=PROMPT, contract=contract)
    assert candidate.authority == "draft"
    assert candidate.prompt_set.stages[0].parser == "extract"
    assert candidate.candidate_sha256 == prepare_candidate(
        prompt_source=SOURCE, prompt_text=PROMPT, contract=contract,
    ).candidate_sha256
    verify_candidate(candidate)

    # The caller's later edit cannot rewrite the candidate's copied contract.
    contract.unconstrained_terms["https://example.test/Person"] = "changed"  # type: ignore[index]
    verify_candidate(candidate)
    assert prepare_candidate(
        prompt_source=SOURCE, prompt_text=PROMPT, contract=contract,
    ).candidate_sha256 != candidate.candidate_sha256
    assert prepare_candidate(
        prompt_source=SOURCE.model_copy(update={"commit_sha": "b" * 40}),
        prompt_text=PROMPT, contract=_contract(),
    ).candidate_sha256 != candidate.candidate_sha256


def test_candidate_rejects_tampering_at_execution_boundary() -> None:
    candidate = prepare_candidate(prompt_source=SOURCE, prompt_text=PROMPT, contract=_contract())
    candidate.contract.unconstrained_terms["https://example.test/Person"] = "changed"  # type: ignore[index]
    with pytest.raises(ValueError, match="inputs changed"):
        verify_candidate(candidate)
    with pytest.raises(ValueError, match="inputs changed"):
        verify_candidate(replace(candidate, prompt_text=PROMPT + "\n# changed"))
    with pytest.raises(ValueError, match="unsupported authority"):
        verify_candidate(replace(candidate, authority="approved"))  # type: ignore[arg-type]


@pytest.mark.parametrize("change, message", [
    ({"manifest_json": None}, "pinned snapshot"),
    ({"shapes": None}, "SHACL shapes"),
    ({"policy": ValidationPolicy(require_shapes=False)}, "SHACL shapes"),
    ({"policy": ValidationPolicy(scope="corpus", require_shapes=True)}, "document scope"),
    ({"policy": ValidationPolicy(scope="segment", require_shapes=True)}, "document scope"),
    ({"cqs": ()}, "competency questions"),
    ({"cq_catalogues": {}}, "competency questions"),
    ({"candidate_owned_paths": ("core.ttl",)}, "editable source"),
    ({"abox": _rdf("draft-abox.nt", b"<https://example.test/a> <https://example.test/p> <https://example.test/b> .")}, "empty instance"),
])
def test_candidate_rejects_unfrozen_or_writable_contract(change: dict[str, object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        prepare_candidate(
            prompt_source=SOURCE, prompt_text=PROMPT,
            contract=replace(_contract(), **change),
        )


def test_candidate_requires_manifest_matched_module_bytes() -> None:
    contract = _contract()
    altered = _rdf("core.ttl", contract.modules[0].content + b"\n# changed")
    with pytest.raises(ValueError, match="ontology module bytes differ"):
        prepare_candidate(
            prompt_source=SOURCE, prompt_text=PROMPT,
            contract=replace(contract, modules=(altered,)),
        )


@pytest.mark.parametrize("cq_change", [
    {"query": "ASK { ?s a <https://example.test/Other> }"},
    {"expected": ExpectedAnswer("review:2", ask=True)},
])
def test_candidate_rejects_cq_record_changed_outside_pinned_catalogue(
    cq_change: dict[str, object],
) -> None:
    contract = _contract()
    with pytest.raises(ValueError, match="submitted CQs differ from pinned catalogue"):
        prepare_candidate(
            prompt_source=SOURCE, prompt_text=PROMPT,
            contract=replace(contract, cqs=(replace(contract.cqs[0], **cq_change),)),
        )


def test_candidate_rejects_missing_module_catalogue() -> None:
    contract = _contract()
    with pytest.raises(ValueError, match="requires pinned competency questions"):
        prepare_candidate(
            prompt_source=SOURCE, prompt_text=PROMPT,
            contract=replace(contract, cq_catalogues={}),
        )


def test_pinned_shape_union_members_are_allowed_without_editable_tree() -> None:
    contract = _contract()
    second_shape = _rdf(
        "extra-shapes.ttl",
        b"<https://example.test/OtherShape> a <http://www.w3.org/ns/shacl#NodeShape> .",
    )
    manifest_data = json.loads(contract.manifest_json)
    manifest_data["modules"][0]["artifacts"].append({
        "role": "shapes", "source": {
            "repository": "HisQu/test", "commit_sha": "a" * 40,
            "path": second_shape.path, "sha256": second_shape.sha256,
            "blob_sha": git_blob_sha(second_shape.content),
        },
    })
    manifest = SnapshotManifest.model_validate_json(json.dumps(manifest_data))
    contract = replace(
        contract, closure_sha256=manifest.closure_sha256,
        manifest_json=manifest.model_dump_json().encode("utf-8"),
    )
    candidate = prepare_candidate(
        prompt_source=SOURCE, prompt_text=PROMPT,
        contract=replace(
            contract,
            shapes=_rdf(
                "@combined-shapes.ttl",
                contract.shapes.content + b"\n" + second_shape.content,
            ),
            candidate_shape_modules=(contract.shapes, second_shape),
        ),
    )
    verify_candidate(candidate)
    with pytest.raises(ValueError, match="SHACL source members differ"):
        prepare_candidate(
            prompt_source=SOURCE, prompt_text=PROMPT,
            contract=replace(contract, candidate_shape_modules=(_rdf("other.ttl", b""),)),
        )


def test_shared_identity_rejects_bogus_member_with_directly_pinned_shape() -> None:
    contract = _contract()
    with pytest.raises(ValueError, match="SHACL source members differ"):
        report_identity(replace(
            contract, candidate_shape_modules=(_rdf("other.ttl", b""),),
        ))
