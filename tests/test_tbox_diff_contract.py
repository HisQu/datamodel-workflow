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

BASE_TTL_WITH_CRM_AND_DCTERMS_PREFIX = """
@prefix rg: <http://hisqu.de/rg_ontology/ontology/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix crm: <http://www.cidoc-crm.org/cidoc-crm/> .
@prefix dcterms: <http://purl.org/dc/terms/> .

rg:AdministrativeAct a rdfs:Class .
"""

CANDIDATE_TTL_WITH_COMMON_UNBOUND_PREFIXES = """
# --- Classes ---
rg:AdministrativeAct a rdfs:Class .
crm:E52_Time-Span a rdfs:Class .

# --- Properties ---
crm:P4_has_time-span a rdf:Property ;
  rdfs:domain rg:AdministrativeAct .

dcterms:source a rdf:Property ;
  rdfs:domain rg:AdministrativeAct .
"""

CANDIDATE_TTL_WITH_UNKNOWN_UNBOUND_PREFIX = """
# --- Classes ---
foo:Bar a rdfs:Class .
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


def test_build_tbox_diff_uses_base_prefixes_for_unbound_candidate_prefixes():
    diff = app_module._build_tbox_diff(
        BASE_TTL_WITH_CRM_AND_DCTERMS_PREFIX,
        CANDIDATE_TTL_WITH_COMMON_UNBOUND_PREFIXES,
    )
    classes_by_iri = _index_by_label(diff["classes"], "class_iri")

    assert "http://hisqu.de/rg_ontology/ontology/AdministrativeAct" in classes_by_iri
    assert "http://www.cidoc-crm.org/cidoc-crm/E52_Time-Span" in classes_by_iri

    admin_props = _index_by_label(
        classes_by_iri["http://hisqu.de/rg_ontology/ontology/AdministrativeAct"]["properties"],
        "property_iri",
    )
    assert "http://www.cidoc-crm.org/cidoc-crm/P4_has_time-span" in admin_props
    assert "http://purl.org/dc/terms/source" in admin_props


def test_build_tbox_diff_does_not_inject_prefixes_missing_in_base():
    with pytest.raises(ValueError, match="Invalid candidate tbox Turtle content"):
        app_module._build_tbox_diff(
            BASE_TTL_WITH_CRM_AND_DCTERMS_PREFIX,
            CANDIDATE_TTL_WITH_UNKNOWN_UNBOUND_PREFIX,
        )
