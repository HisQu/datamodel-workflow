"""The DMW process vocabulary file (process-governance.md PG-1): it parses, owns one fixed
namespace, and refuses terms it does not declare."""

from __future__ import annotations

import pytest

from dmw.content.process.graph.vocabulary import (
    DMWP,
    PROCESS_NAMESPACE,
    PROCESS_VOCABULARY_VERSION,
)
from dmw.kernel.errors import DmwError


def test_the_namespace_is_fixed_and_not_under_an_installation_base() -> None:
    assert PROCESS_NAMESPACE == "https://w3id.org/hisqu/dmw/process#"
    assert f"@prefix dmwp: <{PROCESS_NAMESPACE}> ." in DMWP.turtle.decode()


def test_the_file_names_its_release() -> None:
    text = DMWP.turtle.decode()
    assert f'owl:versionInfo "{PROCESS_VOCABULARY_VERSION}"' in text
    assert "owl:versionIRI <https://w3id.org/hisqu/dmw/process/2>" in text
    assert "owl:priorVersion <https://w3id.org/hisqu/dmw/process/1>" in text


def test_a_declared_term_is_an_iri_in_the_namespace() -> None:
    assert DMWP.term("runs").value == f"{PROCESS_NAMESPACE}runs"


def test_an_undeclared_term_is_refused() -> None:
    with pytest.raises(DmwError):
        DMWP.term("usesPromt")


def test_reserved_terms_name_the_work_package_that_builds_them() -> None:
    assert DMWP.reserved["Cookbook"] == "SK-3"
    assert DMWP.reserved["mentionsIri"] == "PS-4"
    assert "Bindings" not in DMWP.reserved
    assert set(DMWP.reserved) <= DMWP.declared
    assert DMWP.abstract <= DMWP.declared
