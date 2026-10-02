from types import SimpleNamespace

import pytest
from rdflib import Graph

from datamodel_workflow.ontology_file_manifest import ontology_file_manifest
from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.routes import ontology_reads as ontology_routes
from datamodel_workflow.runtime import ontology_source
from datamodel_workflow.routes.ontology_reads import create_ontology_reads_router
from datamodel_workflow.ontology.ontology_source_reads import OntologyModuleFiles
from datamodel_workflow.runtime import ontology_viewer
from datamodel_workflow.ontology import ontology_viewer as ontology_projection


PREFIXES = """
@prefix : <http://example.org/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
"""


def _entities_by_iri(model: dict, entity_type: str) -> dict[str, dict]:
    return {entity["iri"]: entity for entity in model["entitiesByType"][entity_type]}


def test_build_viewer_model_normalizes_class_hierarchy_to_owl_thing():
    ttl = (
        PREFIXES
        + """
        :Student a owl:Class ;
            rdfs:subClassOf :Person ;
            rdfs:label "Student"@en ;
            rdfs:label "Studentin"@de ;
            skos:definition "A person enrolled at an institution."@en .
        :Employee a owl:Class ;
            rdfs:subClassOf :Person .
        :Organization a owl:Class .
        """
    )

    model = ontology_viewer.build_ontology_viewer_model(
        ttl_content=ttl,
        branch="main",
        version="v1.0.0",
    )

    classes = _entities_by_iri(model, "classes")
    owl_thing = str(ontology_projection.OWL.Thing)
    person = "http://example.org/Person"
    student = "http://example.org/Student"
    employee = "http://example.org/Employee"
    organization = "http://example.org/Organization"

    assert model["source"]["classification"] == "explicit_normalized"
    assert classes[person]["parents"] == [owl_thing]
    assert classes[student]["parents"] == [person]
    assert classes[employee]["parents"] == [person]
    assert classes[organization]["parents"] == [owl_thing]
    assert sorted(classes[owl_thing]["children"]) == [organization, person]
    assert sorted(classes[person]["children"]) == [employee, student]
    assert classes[student]["label"] == [
        {"value": "Student", "language": "en"},
        {"value": "Studentin", "language": "de"},
    ]
    assert classes[student]["definition"] == [
        {"value": "A person enrolled at an institution.", "language": "en"}
    ]


def test_build_viewer_model_extracts_property_hierarchy_domain_and_range():
    ttl = (
        PREFIXES
        + """
        :Person a owl:Class .
        :Organization a owl:Class .
        :memberOf a owl:ObjectProperty ;
            rdfs:domain :Person ;
            rdfs:range :Organization ;
            rdfs:label "member of"@en .
        :enrolledAt a owl:ObjectProperty ;
            rdfs:subPropertyOf :memberOf ;
            rdfs:domain :Person ;
            rdfs:range :Organization .
        :birthYear a owl:DatatypeProperty ;
            rdfs:domain :Person ;
            rdfs:range xsd:gYear .
        :editorialNote a owl:AnnotationProperty ;
            rdfs:domain :Person ;
            rdfs:range rdfs:Literal .
        """
    )

    model = ontology_viewer.build_ontology_viewer_model(
        ttl_content=ttl,
        branch="main",
        version="v1.0.0",
    )

    object_properties = _entities_by_iri(model, "objectProperties")
    data_properties = _entities_by_iri(model, "dataProperties")
    annotation_properties = _entities_by_iri(model, "annotationProperties")

    member_of = "http://example.org/memberOf"
    enrolled_at = "http://example.org/enrolledAt"
    birth_year = "http://example.org/birthYear"
    editorial_note = "http://example.org/editorialNote"

    assert object_properties[enrolled_at]["parents"] == [member_of]
    assert object_properties[member_of]["parents"] == [
        str(ontology_projection.OWL.topObjectProperty)
    ]
    assert object_properties[member_of]["domain"] == ["http://example.org/Person"]
    assert object_properties[member_of]["range"] == ["http://example.org/Organization"]
    assert data_properties[birth_year]["parents"] == [
        str(ontology_projection.OWL.topDataProperty)
    ]
    assert data_properties[birth_year]["range"] == [str(ontology_projection.XSD.gYear)]
    assert annotation_properties[editorial_note]["parents"] == [
        ontology_projection.ANNOTATION_PROPERTY_ROOT
    ]
    assert annotation_properties[editorial_note]["range"] == [
        str(ontology_projection.RDFS.Literal)
    ]


def test_build_viewer_model_infers_undeclared_entities_from_usage():
    ttl = (
        PREFIXES
        + """
        :Child rdfs:subClassOf :Parent .
        :implicitTextProperty rdfs:domain :Parent ;
            rdfs:range xsd:string .
        :implicitObjectProperty rdfs:domain :Parent ;
            rdfs:range :Child .
        """
    )

    model = ontology_viewer.build_ontology_viewer_model(
        ttl_content=ttl,
        branch="main",
        version="v1.0.0",
    )

    classes = _entities_by_iri(model, "classes")
    data_properties = _entities_by_iri(model, "dataProperties")
    object_properties = _entities_by_iri(model, "objectProperties")

    assert classes["http://example.org/Child"]["parents"] == [
        "http://example.org/Parent"
    ]
    assert classes["http://example.org/Parent"]["parents"] == [
        str(ontology_projection.OWL.Thing)
    ]
    assert "http://example.org/implicitTextProperty" in data_properties
    assert "http://example.org/implicitObjectProperty" in object_properties


def test_build_viewer_model_uses_parent_usage_hint_for_subproperty_type():
    ttl = (
        PREFIXES
        + """
        :birthName rdfs:subPropertyOf :name ;
            rdfs:domain :Person .
        :name rdfs:range xsd:string .
        """
    )

    model = ontology_viewer.build_ontology_viewer_model(
        ttl_content=ttl,
        branch="main",
        version="v1.0.0",
    )

    data_properties = _entities_by_iri(model, "dataProperties")
    object_properties = _entities_by_iri(model, "objectProperties")
    birth_name = "http://example.org/birthName"
    name = "http://example.org/name"

    assert birth_name in data_properties
    assert name in data_properties
    assert data_properties[birth_name]["parents"] == [name]
    assert birth_name not in object_properties


def test_build_viewer_model_from_graph_matches_ttl_builder():
    ttl = (
        PREFIXES
        + """
        :Person a owl:Class ;
            rdfs:label "Person"@en .
        :Place a owl:Class .
        :locatedIn a owl:ObjectProperty ;
            rdfs:domain :Person ;
            rdfs:range :Place .
        """
    )
    graph = Graph().parse(data=ttl, format="turtle")

    from_graph = ontology_projection.build_ontology_viewer_model_from_graph(
        graph=graph,
        ttl_content=ttl,
        branch="review-branch",
        version="review:10300057:1.0.0",
    )
    from_ttl = ontology_viewer.build_ontology_viewer_model(
        ttl_content=ttl,
        branch="review-branch",
        version="review:10300057:1.0.0",
    )

    assert from_graph == from_ttl
    assert from_graph["source"] == {
        "branch": "review-branch",
        "version": "review:10300057:1.0.0",
        "ttlSha256": utf8_sha256(ttl),
        "classification": "explicit_normalized",
        "warnings": [],
    }


def test_ontology_router_registers_viewer_endpoint():
    router = create_ontology_reads_router()

    assert any(
        getattr(route, "path", None) == "/api/github_ontology/viewer/{tag}"
        and "GET" in getattr(route, "methods", set())
        for route in router.routes
    )


@pytest.mark.asyncio
async def test_build_ontology_viewer_response_returns_scoped_tag_file_models(
    monkeypatch,
):
    ontology_viewer.clear_viewer_cache()

    async def _fake_resolve_branch_context(branch):
        assert branch == "feature_foo"
        return SimpleNamespace(branch_slug="feature_foo")

    processed_ttl = PREFIXES + ':Person a owl:Class ; rdfs:label "Person"@en .'

    def _fake_get_file_from_ref(repo_name, file_path, *, ref_type, ref_name):
        assert repo_name == ontology_routes.ONTOLOGY_REPO_NAME
        assert ref_type == (
            "tag"
            if file_path == ontology_file_manifest()[0].processed_path
            else "commit"
        )
        assert ref_name == ("feature_foo_v1.2.3" if ref_type == "tag" else "a" * 40)
        content = "RAW_TTL" if "/raw/" in file_path else processed_ttl
        return content, "a" * 40, f"blob-{file_path}"

    monkeypatch.setattr(
        ontology_routes.branch_storage,
        "resolve_branch_context",
        _fake_resolve_branch_context,
    )
    monkeypatch.setattr(
        ontology_source,
        "read_github_file_at_ref",
        _fake_get_file_from_ref,
    )

    payload = await ontology_routes._build_ontology_viewer_response(
        tag="v1.2.3",
        branch="feature_foo",
    )

    assert payload["success"] is True
    assert payload["version"] == "feature_foo_v1.2.3"
    assert [file["id"] for file in payload["files"]] == [
        entry.id for entry in ontology_file_manifest()
    ]
    first_file = payload["files"][0]
    assert first_file["raw_ttl"] == "RAW_TTL"
    assert first_file["model"]["source"] == {
        "branch": "feature_foo",
        "version": "feature_foo_v1.2.3:rgo_core",
        "ttlSha256": utf8_sha256(processed_ttl),
        "classification": "explicit_normalized",
        "warnings": [],
    }
    assert payload["ontology_ref"]["ttl_sha256"] == utf8_sha256(processed_ttl)
    assert payload["ontology_ref"]["file_path"] == "files/processed/rgo_core.ttl"
    assert "http://example.org/Person" in _entities_by_iri(
        first_file["model"], "classes"
    )


@pytest.mark.asyncio
async def test_viewer_fetch_and_graph_build_run_off_event_loop(monkeypatch):
    import asyncio

    async def branch_context(branch):
        return SimpleNamespace(branch_slug="main")

    def off_loop() -> None:
        with pytest.raises(RuntimeError):
            asyncio.get_running_loop()

    def files(*args, **kwargs):
        off_loop()
        return tuple(
            OntologyModuleFiles(
                entry, "<urn:a> <urn:b> <urn:c> .", "RAW", "a" * 40, "blob"
            )
            for entry in ontology_file_manifest()
        )

    def model(**kwargs):
        off_loop()
        return {"source": {"warnings": []}}

    monkeypatch.setattr(
        ontology_routes.branch_storage, "resolve_branch_context", branch_context
    )
    monkeypatch.setattr(ontology_routes, "release_modules", files)
    monkeypatch.setattr(
        ontology_routes.ontology_viewer, "build_ontology_viewer_model", model
    )
    result = await ontology_routes._build_ontology_viewer_response(
        tag="v1.2.3", branch="main"
    )
    assert result["files"][0]["model"] == {"source": {"warnings": []}}


def test_manifest_reader_pins_all_modules_and_raw_files_to_one_commit():
    from datamodel_workflow.runtime.ontology_source import read_manifest_modules
    from datamodel_workflow.core.context import DatamodelSelector

    observed = []

    def fetch(repo, path, *, ref_type, ref_name):
        observed.append((path, ref_type, ref_name))
        return "<urn:a> <urn:b> <urn:c> .", "a" * 40, "blob"

    modules = read_manifest_modules(
        repository="Ontology-Development",
        selector=DatamodelSelector(ref_type="tag", ref_name="feature_v1.0.0"),
        fetch_file=fetch,
        include_raw=True,
    )
    entries = ontology_file_manifest()
    assert [module.entry.id for module in modules] == [entry.id for entry in entries]
    assert observed[0] == (entries[0].processed_path, "tag", "feature_v1.0.0")
    assert (
        observed[1:]
        == [
            (path, "commit", "a" * 40)
            for entry in entries
            for path in (entry.processed_path, entry.raw_path)
        ][1:]
    )
    assert {module.commit_sha for module in modules} == {"a" * 40}


@pytest.mark.parametrize("failure", ["missing", "empty", "different_commit"])
def test_manifest_reader_rejects_incomplete_or_mixed_release(failure):
    from datamodel_workflow.github_errors import GitHubFileNotFoundError
    from datamodel_workflow.core.errors import IntegrityViolation, ResourceNotFound
    from datamodel_workflow.runtime.ontology_source import read_manifest_modules
    from datamodel_workflow.core.context import DatamodelSelector

    entries = ontology_file_manifest()

    def fetch(repo, path, *, ref_type, ref_name):
        if path == entries[1].processed_path:
            if failure == "missing":
                raise GitHubFileNotFoundError("missing")
            if failure == "empty":
                return " ", "a" * 40, "blob"
            return "TTL", "b" * 40, "blob"
        return "TTL", "a" * 40, "blob"

    with pytest.raises(
        IntegrityViolation if failure == "different_commit" else ResourceNotFound
    ) as rejection:
        read_manifest_modules(
            repository="Ontology-Development",
            selector=DatamodelSelector(ref_type="tag", ref_name="main_v1.0.0"),
            fetch_file=fetch,
        )
    assert rejection.value.code == (
        "integrity_violation" if failure == "different_commit" else "not_found"
    )


def test_viewer_keeps_obo_definitions_for_module_entities():
    model = ontology_viewer.build_ontology_viewer_model(
        ttl_content=PREFIXES
        + ':Person a owl:Class ; <http://purl.obolibrary.org/obo/IAO_0000115> "An OBO definition"@en .',
        branch="main",
        version="main_v1.0.0:fco",
    )
    person = _entities_by_iri(model, "classes")["http://example.org/Person"]
    assert person["definition"] == [{"value": "An OBO definition", "language": "en"}]


@pytest.mark.parametrize("status", [None, 502])
def test_manifest_reader_preserves_transport_failure(status):
    from requests import HTTPError, Timeout, Response
    from datamodel_workflow.runtime.ontology_source import read_manifest_modules
    from datamodel_workflow.core.context import DatamodelSelector

    error = Timeout("source timed out")
    if status is not None:
        response = Response()
        response.status_code = status
        error = HTTPError(response=response)

    def fetch(*args, **kwargs):
        raise error

    with pytest.raises(type(error)) as caught:
        read_manifest_modules(
            repository="Ontology-Development",
            selector=DatamodelSelector(ref_type="tag", ref_name="main_v1.0.0"),
            fetch_file=fetch,
        )
    assert caught.value is error
