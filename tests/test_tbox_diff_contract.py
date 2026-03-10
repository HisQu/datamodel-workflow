import pytest

import src.datamodel_workflow.app as app_module


BASE_TTL = """
@prefix : <http://example.org/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

:Person a owl:Class .
:City a owl:Class .

:hasName a owl:DatatypeProperty ;
  rdfs:domain :Person .

:livesIn a owl:ObjectProperty ;
  rdfs:domain :Person ;
  rdfs:range :City .
"""


CANDIDATE_TTL = """
@prefix : <http://example.org/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

:Person a owl:Class .
:Cleric a owl:Class .

:hasName a owl:DatatypeProperty ;
  rdfs:domain :Person .

:hasRank a owl:DatatypeProperty ;
  rdfs:domain :Person .

:servesCity a owl:ObjectProperty ;
  rdfs:domain :Cleric .
"""


CANDIDATE_TTL_WITHOUT_PREFIX_BLOCK = """
# --- Classes ---
:Person a owl:Class .
:Cleric a owl:Class .

# --- Properties ---
:hasName a owl:DatatypeProperty ;
  rdfs:domain :Person .
"""

FENCED_CANDIDATE_TTL = """
```ttl
# --- Classes ---
:Person a owl:Class .
:Cleric a owl:Class .

# --- Properties ---
:hasName a owl:DatatypeProperty ;
  rdfs:domain :Person .
```
"""

BASE_TTL_WITHOUT_DEFAULT_PREFIX = """
@prefix ex: <http://example.org/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

ex:Person a owl:Class .
"""

CANDIDATE_TTL_WITH_DEFAULT_PREFIX_ONLY = """
# --- Classes ---
:Person a owl:Class .
:Cleric a owl:Class .
"""


def _index_by_label(entries: list[dict], key: str) -> dict[str, dict]:
    return {entry[key]: entry for entry in entries}


def test_build_tbox_diff_detects_new_existing_changed_and_removed_properties():
    diff = app_module._build_tbox_diff(BASE_TTL, CANDIDATE_TTL)

    assert "classes" in diff
    assert "summary" in diff

    classes_by_iri = _index_by_label(diff["classes"], "class_iri")

    person = classes_by_iri["http://example.org/Person"]
    cleric = classes_by_iri["http://example.org/Cleric"]
    assert "http://example.org/City" not in classes_by_iri

    assert person["status"] == "changed"
    assert cleric["status"] == "new"

    person_props = _index_by_label(person["properties"], "property_iri")
    assert person_props["http://example.org/hasName"]["status"] == "existing"
    assert person_props["http://example.org/hasRank"]["status"] == "new"
    assert person_props["http://example.org/livesIn"]["status"] == "removed"

    cleric_props = _index_by_label(cleric["properties"], "property_iri")
    assert cleric_props["http://example.org/servesCity"]["status"] == "new"

    summary = diff["summary"]
    assert summary["new_classes"] == 1
    assert summary["changed_classes"] == 1
    assert summary["existing_classes"] == 0
    assert summary["new_properties"] >= 2
    assert summary["existing_properties"] >= 1
    assert summary["removed_properties"] >= 1


def test_build_tbox_diff_raises_on_invalid_turtle():
    with pytest.raises(ValueError):
        app_module._build_tbox_diff(BASE_TTL, "not valid turtle")


def test_build_tbox_diff_raises_on_invalid_base_turtle():
    with pytest.raises(ValueError):
        app_module._build_tbox_diff("not valid turtle", CANDIDATE_TTL)


def test_build_tbox_diff_raises_on_empty_candidate_tbox():
    with pytest.raises(ValueError, match="candidate tbox is empty"):
        app_module._build_tbox_diff(BASE_TTL, "")


def test_build_tbox_diff_accepts_candidate_without_prefix_declarations():
    diff = app_module._build_tbox_diff(BASE_TTL, CANDIDATE_TTL_WITHOUT_PREFIX_BLOCK)
    classes_by_iri = _index_by_label(diff["classes"], "class_iri")

    assert "http://example.org/Person" in classes_by_iri
    assert "http://example.org/Cleric" in classes_by_iri


def test_build_tbox_diff_accepts_markdown_fenced_turtle_candidate():
    diff = app_module._build_tbox_diff(BASE_TTL, FENCED_CANDIDATE_TTL)
    classes_by_iri = _index_by_label(diff["classes"], "class_iri")

    assert "http://example.org/Person" in classes_by_iri
    assert "http://example.org/Cleric" in classes_by_iri


def test_build_tbox_diff_infers_default_prefix_from_base_when_missing():
    diff = app_module._build_tbox_diff(
        BASE_TTL_WITHOUT_DEFAULT_PREFIX,
        CANDIDATE_TTL_WITH_DEFAULT_PREFIX_ONLY,
    )
    classes_by_iri = _index_by_label(diff["classes"], "class_iri")

    assert "http://example.org/Person" in classes_by_iri
    assert "http://example.org/Cleric" in classes_by_iri
