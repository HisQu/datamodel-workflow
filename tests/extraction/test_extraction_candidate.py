"""Synthetic draft contract checks; no ontology or historical approval implied."""

from __future__ import annotations
import json
from copy import deepcopy
from dataclasses import replace
import pytest
from datamodel_workflow.datamodel_snapshots.models import (
    SnapshotManifest,
    git_blob_sha,
)
from datamodel_workflow.extraction.candidate import (
    prepare_candidate,
    verify_candidate,
)
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.validation.identity import report_identity
from datamodel_workflow.validation.models import (
    ExpectedAnswer,
    ValidationPolicy,
)

from tests.support.extraction import PROMPT, SOURCE, rdf_input, extraction_contract


def test_candidate_freezes_prompt_contract_and_draft_authority() -> None:
    contract = extraction_contract()
    candidate = prepare_candidate(
        prompt_source=SOURCE, prompt_text=PROMPT, contract=contract
    )
    assert candidate.authority == "draft"
    assert candidate.prompt_set.stages[0].parser == "extract"
    assert (
        candidate.candidate_sha256
        == prepare_candidate(
            prompt_source=SOURCE,
            prompt_text=PROMPT,
            contract=contract,
        ).candidate_sha256
    )
    verify_candidate(candidate)

    # The caller's later edit cannot rewrite the candidate's copied contract.
    contract.unconstrained_terms["https://example.test/Person"] = "changed"  # type: ignore[index]
    verify_candidate(candidate)
    assert (
        prepare_candidate(
            prompt_source=SOURCE,
            prompt_text=PROMPT,
            contract=contract,
        ).candidate_sha256
        != candidate.candidate_sha256
    )
    assert (
        prepare_candidate(
            prompt_source=SOURCE.model_copy(update={"commit_sha": "b" * 40}),
            prompt_text=PROMPT,
            contract=extraction_contract(),
        ).candidate_sha256
        != candidate.candidate_sha256
    )


def test_candidate_rejects_tampering_at_execution_boundary() -> None:
    candidate = prepare_candidate(
        prompt_source=SOURCE, prompt_text=PROMPT, contract=extraction_contract()
    )
    candidate.contract.unconstrained_terms["https://example.test/Person"] = "changed"  # type: ignore[index]
    invalid_candidate = candidate
    before = deepcopy(invalid_candidate)
    with pytest.raises(IntegrityViolation) as rejected:
        verify_candidate(invalid_candidate)
    assert rejected.value.code == "integrity_violation"
    assert invalid_candidate == before
    candidate = prepare_candidate(
        prompt_source=SOURCE, prompt_text=PROMPT, contract=extraction_contract()
    )
    invalid_candidate = replace(candidate, prompt_text=PROMPT + "\n# changed")
    before = deepcopy(invalid_candidate)
    with pytest.raises(IntegrityViolation) as rejected:
        verify_candidate(invalid_candidate)
    assert rejected.value.code == "integrity_violation"
    assert invalid_candidate == before
    invalid_candidate = replace(candidate, authority="approved")  # type: ignore[arg-type]
    before = deepcopy(invalid_candidate)
    with pytest.raises(IntegrityViolation) as rejected:
        verify_candidate(invalid_candidate)
    assert rejected.value.code == "integrity_violation"
    assert invalid_candidate == before


@pytest.mark.parametrize(
    "change, code",
    [
        pytest.param(
            {"manifest_json": None},
            "extraction.candidate.manifest_required",
            id="pinned snapshot",
        ),
        pytest.param(
            {"shapes": None}, "extraction.candidate.shapes_required", id="SHACL shapes"
        ),
        pytest.param(
            {"policy": ValidationPolicy(require_shapes=False)},
            "extraction.candidate.shapes_required",
            id="SHACL shapes",
        ),
        pytest.param(
            {"policy": ValidationPolicy(scope="corpus", require_shapes=True)},
            "extraction.candidate.document_scope_required",
            id="document scope",
        ),
        pytest.param(
            {"policy": ValidationPolicy(scope="segment", require_shapes=True)},
            "extraction.candidate.document_scope_required",
            id="document scope",
        ),
        pytest.param(
            {"cqs": ()},
            "extraction.candidate.questions_required",
            id="competency questions",
        ),
        pytest.param(
            {"cq_catalogues": {}},
            "extraction.candidate.questions_required",
            id="competency questions",
        ),
        pytest.param(
            {"candidate_owned_paths": ("core.ttl",)},
            "extraction.candidate.source_tree_required",
            id="candidate-tree identity",
        ),
        pytest.param(
            {
                "abox": rdf_input(
                    "draft-abox.nt",
                    b"<https://example.test/a> <https://example.test/p> <https://example.test/b> .",
                )
            },
            "extraction.candidate.empty_abox_required",
            id="empty instance",
        ),
    ],
)
def test_candidate_rejects_unfrozen_or_writable_contract(
    change: dict[str, object], code: str
) -> None:
    invalid_contract = replace(extraction_contract(), **change)
    before = deepcopy(invalid_contract)
    with pytest.raises(InvalidRequest) as rejected:
        prepare_candidate(
            prompt_source=SOURCE,
            prompt_text=PROMPT,
            contract=invalid_contract,
        )
    assert rejected.value.code == code
    assert invalid_contract == before


def test_candidate_requires_manifest_matched_module_bytes() -> None:
    contract = extraction_contract()
    altered = rdf_input("core.ttl", contract.modules[0].content + b"\n# changed")
    invalid_contract = replace(contract, modules=(altered,))
    before = deepcopy(invalid_contract)
    with pytest.raises(InvalidRequest) as rejected:
        prepare_candidate(
            prompt_source=SOURCE,
            prompt_text=PROMPT,
            contract=invalid_contract,
        )
    assert rejected.value.code == "validation.manifest.ontology_mismatch"
    assert invalid_contract == before


@pytest.mark.parametrize(
    "cq_change",
    [
        {"query": "ASK { ?s a <https://example.test/Other> }"},
        {"expected": ExpectedAnswer("review:2", ask=True)},
    ],
)
def test_candidate_rejects_cq_record_changed_outside_pinned_catalogue(
    cq_change: dict[str, object],
) -> None:
    contract = extraction_contract()
    invalid_contract = replace(contract, cqs=(replace(contract.cqs[0], **cq_change),))
    before = deepcopy(invalid_contract)
    with pytest.raises(InvalidRequest) as rejected:
        prepare_candidate(
            prompt_source=SOURCE,
            prompt_text=PROMPT,
            contract=invalid_contract,
        )
    assert rejected.value.code == "extraction.candidate.catalogue_mismatch"
    assert invalid_contract == before


def test_candidate_rejects_missing_module_catalogue() -> None:
    contract = extraction_contract()
    invalid_contract = replace(contract, cq_catalogues={})
    before = deepcopy(invalid_contract)
    with pytest.raises(InvalidRequest) as rejected:
        prepare_candidate(
            prompt_source=SOURCE,
            prompt_text=PROMPT,
            contract=invalid_contract,
        )
    assert rejected.value.code == "extraction.candidate.questions_required"
    assert invalid_contract == before


def test_pinned_shape_union_members_are_allowed_without_editable_tree() -> None:
    contract = extraction_contract()
    second_shape = rdf_input(
        "extra-shapes.ttl",
        b"<https://example.test/OtherShape> a <http://www.w3.org/ns/shacl#NodeShape> .",
    )
    manifest_data = json.loads(contract.manifest_json)
    manifest_data["modules"][0]["artifacts"].append(
        {
            "role": "shapes",
            "source": {
                "repository": "HisQu/test",
                "commit_sha": "a" * 40,
                "path": second_shape.path,
                "sha256": second_shape.sha256,
                "blob_sha": git_blob_sha(second_shape.content),
            },
        }
    )
    manifest = SnapshotManifest.model_validate_json(json.dumps(manifest_data))
    contract = replace(
        contract,
        closure_sha256=manifest.closure_sha256,
        manifest_json=manifest.model_dump_json().encode("utf-8"),
    )
    candidate = prepare_candidate(
        prompt_source=SOURCE,
        prompt_text=PROMPT,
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
    invalid_contract = replace(
        contract, candidate_shape_modules=(rdf_input("other.ttl", b""),)
    )
    before = deepcopy(invalid_contract)
    with pytest.raises(InvalidRequest) as rejected:
        prepare_candidate(
            prompt_source=SOURCE,
            prompt_text=PROMPT,
            contract=invalid_contract,
        )
    assert rejected.value.code == "validation.manifest.shape_sources_mismatch"
    assert invalid_contract == before


def test_shared_identity_rejects_bogus_member_with_directly_pinned_shape() -> None:
    contract = extraction_contract()
    invalid_contract = replace(
        contract,
        candidate_shape_modules=(rdf_input("other.ttl", b""),),
    )
    before = deepcopy(invalid_contract)
    with pytest.raises(InvalidRequest) as rejected:
        report_identity(invalid_contract)
    assert rejected.value.code == "validation.manifest.shape_sources_mismatch"
    assert invalid_contract == before
