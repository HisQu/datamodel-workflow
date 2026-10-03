"""One frozen candidate records model/source bytes independently of recipes."""

from dataclasses import replace

import pytest

from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.extraction.candidate import prepare_candidate, verify_candidate
from tests.support.extraction import extraction_contract
from tests.support.extraction_release import pinned_release_source


def test_candidate_identity_is_deterministic_and_has_no_prompt_owner():
    contract = extraction_contract()
    candidate = prepare_candidate(contract)
    verify_candidate(candidate)
    assert candidate == prepare_candidate(contract)
    assert not hasattr(candidate, "prompt_set")


def test_candidate_detects_changed_contract_bytes():
    candidate = prepare_candidate(extraction_contract())
    changed = replace(candidate.contract.modules[0], content=b"different")
    altered = replace(
        candidate, contract=replace(candidate.contract, modules=(changed,))
    )
    with pytest.raises(IntegrityViolation):
        verify_candidate(altered)


def test_candidate_freezes_optional_generic_recipe_source():
    pin = pinned_release_source("recipe.yaml", b"steps: []\n")
    candidate = prepare_candidate(extraction_contract(), recipe_source=pin)
    verify_candidate(candidate)
    with pytest.raises(IntegrityViolation):
        verify_candidate(
            replace(
                candidate, recipe_source=pin.model_copy(update={"content": b"changed"})
            )
        )


def test_candidate_requires_frozen_shapes():
    with pytest.raises(InvalidRequest) as rejected:
        prepare_candidate(replace(extraction_contract(), shapes=None))
    assert rejected.value.code == "extraction.candidate.shapes_required"


def test_legacy_candidate_json_keeps_its_identity_without_new_policy_field():
    import json
    from pydantic import TypeAdapter
    from datamodel_workflow.extraction.candidate import ExtractionCandidate

    candidate = prepare_candidate(extraction_contract())
    stored = TypeAdapter(ExtractionCandidate).dump_json(candidate)
    assert "execution_policy" not in json.loads(stored)
    loaded = TypeAdapter(ExtractionCandidate).validate_json(stored)
    assert (
        loaded.execution_policy is None
        and loaded.candidate_sha256 == candidate.candidate_sha256
    )
    verify_candidate(loaded)
