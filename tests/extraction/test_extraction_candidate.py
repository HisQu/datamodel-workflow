"""Synthetic draft contract checks; no ontology or historical approval implied."""

from __future__ import annotations
import json
from dataclasses import replace
import pytest
from src.datamodel_workflow.datamodel_snapshots.models import (
    SnapshotManifest,
    git_blob_sha,
)
from src.datamodel_workflow.extraction.candidate import (
    prepare_candidate,
    verify_candidate,
)
from src.datamodel_workflow.validation.identity import report_identity
from src.datamodel_workflow.validation.models import (
    ExpectedAnswer,
    ValidationPolicy,
)

from tests.support.extraction import PROMPT, SOURCE, rdf_input, extraction_contract


def test_candidate_freezes_prompt_contract_and_draft_authority() -> None:
    contract = extraction_contract()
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
        prompt_text=PROMPT, contract=extraction_contract(),
    ).candidate_sha256 != candidate.candidate_sha256


def test_candidate_rejects_tampering_at_execution_boundary() -> None:
    candidate = prepare_candidate(prompt_source=SOURCE, prompt_text=PROMPT, contract=extraction_contract())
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
    ({"candidate_owned_paths": ("core.ttl",)}, "candidate-tree identity"),
    ({"abox": rdf_input("draft-abox.nt", b"<https://example.test/a> <https://example.test/p> <https://example.test/b> .")}, "empty instance"),
])
def test_candidate_rejects_unfrozen_or_writable_contract(change: dict[str, object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        prepare_candidate(
            prompt_source=SOURCE, prompt_text=PROMPT,
            contract=replace(extraction_contract(), **change),
        )


def test_candidate_requires_manifest_matched_module_bytes() -> None:
    contract = extraction_contract()
    altered = rdf_input("core.ttl", contract.modules[0].content + b"\n# changed")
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
    contract = extraction_contract()
    with pytest.raises(ValueError, match="submitted CQs differ from pinned catalogue"):
        prepare_candidate(
            prompt_source=SOURCE, prompt_text=PROMPT,
            contract=replace(contract, cqs=(replace(contract.cqs[0], **cq_change),)),
        )


def test_candidate_rejects_missing_module_catalogue() -> None:
    contract = extraction_contract()
    with pytest.raises(ValueError, match="requires pinned competency questions"):
        prepare_candidate(
            prompt_source=SOURCE, prompt_text=PROMPT,
            contract=replace(contract, cq_catalogues={}),
        )


def test_pinned_shape_union_members_are_allowed_without_editable_tree() -> None:
    contract = extraction_contract()
    second_shape = rdf_input(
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
            shapes=rdf_input(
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
            contract=replace(contract, candidate_shape_modules=(rdf_input("other.ttl", b""),)),
        )


def test_shared_identity_rejects_bogus_member_with_directly_pinned_shape() -> None:
    contract = extraction_contract()
    with pytest.raises(ValueError, match="SHACL source members differ"):
        report_identity(replace(
            contract, candidate_shape_modules=(rdf_input("other.ttl", b""),),
        ))
