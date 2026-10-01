from __future__ import annotations

import subprocess
import sys

import pytest

from datamodel_workflow.ontology_refs import OntologyVersionIdentity
from datamodel_workflow.ontology_versions import (
    BranchValidationError,
    build_scoped_tag_name,
    normalize_branch_slug,
    normalize_ontology_version,
    validate_branch_slug,
)


def test_retained_modules_export_the_single_pure_rule_owner() -> None:
    from datamodel_workflow import branch_storage, github_io

    assert branch_storage.normalize_branch_slug is normalize_branch_slug
    assert branch_storage.BranchValidationError is BranchValidationError
    assert github_io.normalize_ontology_version is normalize_ontology_version
    assert github_io.build_scoped_tag_name is build_scoped_tag_name


@pytest.mark.parametrize("version", ["v1.2.3", "1.2.3", "review_1_v1.2.3"])
def test_branch_and_version_normalization_remains_compatible(version: str) -> None:
    identity = OntologyVersionIdentity(branch=" Review_1 ", version=version)
    assert identity.branch == "review_1"
    assert identity.version == "1.2.3"
    assert identity.tag_name == "review_1_v1.2.3"


def test_cross_branch_scoped_version_and_unsafe_branch_are_rejected() -> None:
    identity = OntologyVersionIdentity(branch="other", version="other_v1.2.3")
    with pytest.raises(ValueError):
        OntologyVersionIdentity(branch="main", version="other_v1.2.3")
    assert identity.tag_name == "other_v1.2.3"
    with pytest.raises(BranchValidationError):
        normalize_branch_slug("../main")


@pytest.mark.parametrize(
    "branch",
    ["main", "review_1", "2-review", "", "../main", "main\n", "Review", "with space"],
)
def test_pure_slug_contract_matches_installed_storage_boundary(branch: str) -> None:
    from MongoDBAPI.collection_scopes import validate_branch_slug as storage_validate

    try:
        expected = storage_validate(branch)
    except ValueError:
        with pytest.raises(BranchValidationError):
            validate_branch_slug(branch)
    else:
        assert validate_branch_slug(branch) == expected


def test_identity_contracts_import_and_validate_without_io_dependencies() -> None:
    code = """
import sys

class NoIOImports:
    def find_spec(self, fullname, path=None, target=None):
        blocked = ("MongoDBAPI", "pymongo", "requests", "requests_cache", "dotenv")
        if fullname.split(".")[0] in blocked or fullname.endswith(
            (".github_io", ".branch_storage", ".env")
        ):
            raise AssertionError(f"Pure identity imported {fullname}")

sys.meta_path.insert(0, NoIOImports())
from datamodel_workflow.ontology_refs import OntologyVersionIdentity, build_ontology_ref
from datamodel_workflow.core.text_references import document_reference
assert OntologyVersionIdentity(branch="MAIN", version="v1.2.3").tag_name == "main_v1.2.3"
assert build_ontology_ref(
    repo_name="HisQu/Example", ref_type="branch", ref_name="main", ttl_content=""
).repo == "HisQu/Example"
assert document_reference(
    project_id="rg", corpus_id="rg", document_id="1", revision="1", text=""
).project_id == "rg"
"""
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr


def test_legacy_ref_builder_retains_explicit_and_legacy_repo_defaults(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from datamodel_workflow import github_io
    from datamodel_workflow.ontology_refs import build_ontology_ref

    monkeypatch.setattr(github_io, "ONTOLOGY_REPO_NAME", "Legacy-Configured")
    assert (
        build_ontology_ref(ref_type="branch", ref_name="main", ttl_content="").repo
        == "HisQu/Legacy-Configured"
    )
    assert (
        build_ontology_ref(
            repo_name="Another/Explicit",
            ref_type="branch",
            ref_name="main",
            ttl_content="",
        ).repo
        == "Another/Explicit"
    )
