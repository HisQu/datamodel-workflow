"""Behavioral contract for the pure, pinned WP4 snapshot foundation."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys

import pytest
from pydantic import ValidationError
from rdflib import BNode, OWL, RDF, URIRef

from datamodel_workflow.datamodel.snapshots.models import (
    ArtifactSource,
    ModuleSource,
    PinnedSource,
    SnapshotManifest,
    derived_result_sha256,
)
from datamodel_workflow.datamodel.snapshots.builder import (
    SnapshotBuildError,
    build_snapshot,
)


from datamodel_workflow.datamodel.snapshots.errors import SnapshotIntegrityError


OWL_PREFIX = b"@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
COMMIT = "a" * 40


def source(
    path: str, content: bytes, *, commit: str = COMMIT, **kwargs
) -> PinnedSource:
    return PinnedSource(
        repository="HisQu/Ontology-Development",
        commit_sha=commit,
        path=path,
        content=content,
        **kwargs,
    )


def module(
    module_id: str,
    iri: str,
    body: bytes = b"",
    *,
    artifacts: tuple[ArtifactSource, ...] = (),
) -> ModuleSource:
    ttl = OWL_PREFIX + f"<{iri}> a owl:Ontology .\n".encode() + body
    return ModuleSource(
        module_id=module_id,
        ontology_iri=iri,
        tbox=source(f"src/ontology/{module_id}.ttl", ttl),
        artifacts=artifacts,
    )


def build(*modules: ModuleSource, roots: tuple[str, ...] = ("a",), **kwargs):
    return build_snapshot(root_module_ids=roots, modules=modules, **kwargs)


@pytest.mark.parametrize(
    "roots,code",
    [
        (("missing",), "snapshot.root.unknown"),
        (("a", "a"), "snapshot.root.duplicate"),
    ],
)
def test_root_rejections_distinguish_unknown_and_duplicate(roots, code):
    own = module("a", "https://example.org/a")
    with pytest.raises(SnapshotBuildError) as failure:
        build(own, roots=roots)
    assert failure.value.code == code
    assert build(own).manifest.root_module_ids == ("a",)


def test_duplicate_module_id_is_distinct_from_duplicate_ontology_identity():
    own = module("a", "https://example.org/a")
    other = module("a", "https://example.org/b")
    with pytest.raises(SnapshotBuildError) as failure:
        build(own, other)
    assert failure.value.code == "snapshot.module.id_duplicate"
    assert (
        len(
            build(
                own, module("b", "https://example.org/b"), roots=("a", "b")
            ).manifest.modules
        )
        == 2
    )


def test_duplicate_artifact_has_its_own_rule_and_does_not_change_sources():
    artifact = ArtifactSource(role="shapes", source=source("src/shapes.ttl", b""))
    own = module("a", "https://example.org/a", artifacts=(artifact, artifact))
    before = own.model_dump_json()
    with pytest.raises(SnapshotBuildError) as failure:
        build(own)
    assert failure.value.code == "snapshot.module.artifact_duplicate"
    assert own.model_dump_json() == before
    repaired = module("a", "https://example.org/a", artifacts=(artifact,))
    assert len(build(repaired).manifest.modules[0].artifacts) == 1


@pytest.mark.parametrize(
    "content,code",
    [
        (b"\xff", "snapshot.module.utf8_invalid"),
        (b"<broken", "snapshot.module.turtle_invalid"),
    ],
)
def test_supplied_module_parsing_has_a_specific_boundary_code(content, code):
    own = module("a", "https://example.org/a")
    invalid = own.model_copy(update={"tbox": source(own.tbox.path, content)})
    with pytest.raises(SnapshotBuildError) as failure:
        build(invalid)
    assert failure.value.code == code
    assert invalid.tbox.content == content
    assert build(own).manifest.modules[0].ontology_iri == own.ontology_iri


def test_permutations_of_roots_catalogue_artifacts_and_imports_have_one_identity():
    a_iri, b_iri = "https://example.org/a", "https://example.org/b"
    imports = (
        f"<{a_iri}> owl:imports <{b_iri}>, "
        "<https://example.org/alias-b>, <https://example.org/second-alias-b> .\n"
    ).encode()
    artifacts = (
        ArtifactSource(role="shapes", source=source("a.shapes.ttl", b"shape")),
        ArtifactSource(role="cqs", source=source("a.rq", b"SELECT * WHERE {?s ?p ?o}")),
    )
    a = module("a", a_iri, imports, artifacts=artifacts)
    b = module("b", b_iri)
    first = build(
        a,
        b,
        roots=("a", "b"),
        import_map={
            "https://example.org/alias-b": b_iri,
            "https://example.org/second-alias-b": b_iri,
        },
    )
    reversed_a = a.model_copy(update={"artifacts": artifacts[::-1]})
    second = build(
        b,
        reversed_a,
        roots=("b", "a"),
        import_map={
            "https://example.org/second-alias-b": b_iri,
            "https://example.org/alias-b": b_iri,
        },
    )
    assert first.closure_sha256 == second.closure_sha256
    assert first.manifest.model_dump() == second.manifest.model_dump()


@pytest.mark.parametrize(
    "role", ["shapes", "cqs", "cq_fixtures", "guidelines", "labels", "build_provenance"]
)
def test_each_associated_contract_changes_closure_identity(role: str):
    original = module(
        "a",
        "https://example.org/a",
        artifacts=(
            ArtifactSource(role=role, source=source(f"contracts/{role}.txt", b"first")),
        ),
    )
    edited = original.model_copy(
        update={
            "artifacts": (
                ArtifactSource(
                    role=role, source=source(f"contracts/{role}.txt", b"second")
                ),
            )
        }
    )
    assert build(original).closure_sha256 != build(edited).closure_sha256


def test_tbox_edit_changes_identity_but_unused_catalogue_module_does_not():
    a = module("a", "https://example.org/a")
    edited = module("a", "https://example.org/a", b"<urn:New> a owl:Class .\n")
    unused = module(
        "unused", "https://example.org/unused", b"<urn:Unused> a owl:Class .\n"
    )
    assert build(a).closure_sha256 != build(edited).closure_sha256
    assert build(a).closure_sha256 == build(a, unused).closure_sha256


def test_explicit_empty_cq_catalogue_differs_from_absent_catalogue():
    absent = module("a", "https://example.org/a")
    empty = absent.model_copy(
        update={
            "artifacts": (
                ArtifactSource(role="cqs", source=source("contracts/cqs.txt", b"")),
            )
        }
    )
    assert build(absent).closure_sha256 != build(empty).closure_sha256
    assert hashlib.sha256(b"").hexdigest() in build(empty).manifest.model_dump_json()


def test_exact_bytes_include_line_endings_and_are_recorded_as_sha256():
    lf = module("a", "https://example.org/a")
    crlf = lf.model_copy(
        update={"tbox": source(lf.tbox.path, lf.tbox.content.replace(b"\n", b"\r\n"))}
    )
    left, right = build(lf), build(crlf)
    assert left.closure_sha256 != right.closure_sha256
    assert (
        hashlib.sha256(lf.tbox.content).hexdigest() in left.manifest.model_dump_json()
    )
    assert (
        hashlib.sha256(crlf.tbox.content).hexdigest()
        in right.manifest.model_dump_json()
    )


def test_same_pinned_location_cannot_have_different_bytes():
    a = module("a", "https://example.org/a")
    b = module("b", "https://example.org/b")
    conflicting = b.model_copy(update={"tbox": source(a.tbox.path, b.tbox.content)})
    before = (a.model_dump_json(), conflicting.model_dump_json())
    with pytest.raises(SnapshotIntegrityError):
        build(a, conflicting, roots=("a", "b"))
    assert (a.model_dump_json(), conflicting.model_dump_json()) == before
    assert len(build(a, b, roots=("a", "b")).manifest.modules) == 2


def test_expected_git_blob_must_match_exact_content():
    a = module("a", "https://example.org/a")
    wrong = a.model_copy(
        update={
            "tbox": a.tbox.model_copy(
                update={
                    "expected_blob_sha": "0" * 40,
                }
            )
        }
    )
    before = wrong.model_dump_json()
    with pytest.raises(SnapshotIntegrityError):
        build(wrong)
    assert wrong.model_dump_json() == before
    assert (
        build(a).manifest.modules[0].tbox.sha256
        == hashlib.sha256(a.tbox.content).hexdigest()
    )


def test_cycle_terminates_and_multiple_explicit_roots_are_included():
    a_iri, b_iri, c_iri = (f"https://example.org/{x}" for x in "abc")
    a = module("a", a_iri, f"<{a_iri}> owl:imports <{b_iri}> .\n".encode())
    b = module("b", b_iri, f"<{b_iri}> owl:imports <{a_iri}> .\n".encode())
    c = module("c", c_iri, b"<urn:OnlyInC> a owl:Class .\n")
    snapshot = build(a, b, c, roots=("a", "c"))
    assert (URIRef("urn:OnlyInC"), RDF.type, OWL.Class) in snapshot.graph
    assert build(a, b, c, roots=("a", "c")).closure_sha256 == snapshot.closure_sha256
    assert build(a, b, c).closure_sha256 != snapshot.closure_sha256


@pytest.mark.parametrize(
    "mapping", [None, {"https://example.org/alias": "https://example.org/missing"}]
)
def test_unresolved_import_names_importing_module_and_requested_iri(mapping):
    module_id = "requesting-module"
    a_iri = "https://example.org/a"
    requested_iri = "https://example.org/alias"
    a = module(
        module_id, a_iri, f"<{a_iri}> owl:imports <{requested_iri}> .\n".encode()
    )
    before = a.model_dump_json()
    with pytest.raises(SnapshotBuildError) as failure:
        build(a, roots=(module_id,), import_map=mapping)
    assert failure.value.code == "snapshot.import.unresolved"
    assert module_id in failure.value.args[0]
    assert requested_iri in failure.value.args[0]
    assert a.model_dump_json() == before
    resolved = build(
        a,
        module("b", "https://example.org/b"),
        roots=(module_id,),
        import_map={requested_iri: "https://example.org/b"},
    )
    assert resolved.manifest.import_edges[0].module_id == module_id
    assert resolved.manifest.import_edges[0].imported_iri == requested_iri
    assert resolved.manifest.import_edges[0].target_module_id == "b"


def test_conflicting_ontology_iri_fails_even_if_module_ids_differ():
    a = module("a", "https://example.org/shared")
    b = module("b", "https://example.org/shared")
    before = (a.model_dump_json(), b.model_dump_json())
    with pytest.raises(SnapshotBuildError) as failure:
        build(a, b, roots=("a", "b"))
    assert failure.value.code == "snapshot.module.ontology_iri_duplicate"
    assert (a.model_dump_json(), b.model_dump_json()) == before
    assert (
        len(
            build(
                a, module("b", "https://example.org/b"), roots=("a", "b")
            ).manifest.modules
        )
        == 2
    )


def test_alias_cannot_override_a_configured_canonical_iri():
    a_iri, b_iri = "https://example.org/a", "https://example.org/b"
    a = module("a", a_iri, f"<{a_iri}> owl:imports <{b_iri}> .\n".encode())
    b = module("b", b_iri)
    mapping = {b_iri: a_iri}
    with pytest.raises(SnapshotBuildError) as failure:
        build(a, b, import_map=mapping)
    assert failure.value.code == "snapshot.import.mapping_ambiguous"
    assert mapping == {b_iri: a_iri}
    assert build(a, b).manifest.import_edges[0].target_ontology_iri == b_iri


def test_invalid_literal_import_is_an_error_not_a_silent_omission():
    a = module(
        "a",
        "https://example.org/a",
        b'<https://example.org/a> owl:imports "not an IRI" .\n',
    )
    before = a.tbox.content
    with pytest.raises(SnapshotBuildError) as failure:
        build(a)
    assert failure.value.code == "snapshot.import.iri_required"
    assert a.tbox.content == before
    assert build(module("a", "https://example.org/a")).manifest.import_edges == ()


def test_owl_imports_must_belong_to_the_configured_ontology():
    a = module(
        "a",
        "https://example.org/a",
        b"<https://example.org/SomeClass> owl:imports <https://example.org/b> .\n",
    )
    b = module("b", "https://example.org/b")
    before = a.tbox.content
    with pytest.raises(SnapshotBuildError) as failure:
        build(a, b)
    assert failure.value.code == "snapshot.import.owner_mismatch"
    assert a.tbox.content == before
    repaired = module(
        "a",
        "https://example.org/a",
        b"<https://example.org/a> owl:imports <https://example.org/b> .\n",
    )
    assert build(repaired, b).manifest.import_edges[0].target_module_id == "b"


def test_undeclared_tbox_is_recorded_without_claiming_semantic_validation():
    raw = OWL_PREFIX + b"<urn:Class> a owl:Class .\n"
    a = ModuleSource(
        module_id="a",
        ontology_iri="https://example.org/a",
        tbox=source("src/ontology/a.ttl", raw),
    )
    snapshot = build(a)
    assert snapshot.manifest.modules[0].declaration_present is False
    assert (URIRef("urn:Class"), RDF.type, OWL.Class) in snapshot.graph


def test_blank_nodes_have_distinct_scope_and_named_identifiers_survive():
    a = module(
        "a",
        "https://example.org/a",
        b"""
@base <https://example.org/a/> .
@prefix one: <https://example.org/one#> .
<RelativeClass> a owl:Class; <https://example.org/restriction> _:same .
one:property a owl:ObjectProperty .
_:same <https://example.org/value> <RelativeClass> .
""",
    )
    b = module(
        "b",
        "https://example.org/b",
        b"""
@prefix one: <https://example.org/two#> .
one:Class a owl:Class; <https://example.org/restriction> _:same .
one:property a owl:ObjectProperty .
_:same <https://example.org/value> one:Class .
""",
    )
    graph = build(a, b, roots=("a", "b")).graph
    a_class = URIRef("https://example.org/a/RelativeClass")
    b_class = URIRef("https://example.org/two#Class")
    predicate = URIRef("https://example.org/restriction")
    a_node, b_node = graph.value(a_class, predicate), graph.value(b_class, predicate)
    assert isinstance(a_node, BNode) and isinstance(b_node, BNode) and a_node != b_node
    assert (a_node, URIRef("https://example.org/value"), a_class) in graph
    assert (b_node, URIRef("https://example.org/value"), b_class) in graph
    assert (
        URIRef("https://example.org/one#property"),
        RDF.type,
        OWL.ObjectProperty,
    ) in graph
    assert (
        URIRef("https://example.org/two#property"),
        RDF.type,
        OWL.ObjectProperty,
    ) in graph


def test_manifest_roundtrip_is_strict_and_graph_is_caller_owned():
    snapshot = build(module("a", "https://example.org/a"))
    encoded = snapshot.manifest.model_dump_json()
    restored = SnapshotManifest.model_validate_json(encoded)
    assert restored == snapshot.manifest
    assert restored.schema_version == 2
    assert restored.linked_data is None
    before = snapshot.closure_sha256
    snapshot.graph.add((URIRef("urn:caller"), RDF.type, OWL.Class))
    assert snapshot.closure_sha256 == before
    with pytest.raises(ValidationError):
        SnapshotManifest.model_validate({**json.loads(encoded), "surprise": True})
    with pytest.raises(ValidationError):
        SnapshotManifest.model_validate({**json.loads(encoded), "schema_version": True})
    with pytest.raises(ValidationError):
        SnapshotManifest.model_validate_json(
            json.dumps({**json.loads(encoded), "schema_version": 1})
        )


def test_explicit_declarations_preserve_headers_and_follow_all_their_imports():
    iri, second, imported = (
        f"https://example.org/{name}" for name in ("a", "header", "b")
    )
    original = module(
        "a", iri, (f"<{second}> a owl:Ontology; owl:imports <{imported}> .\n").encode()
    )
    before = original.tbox.content
    with pytest.raises(SnapshotBuildError) as failure:
        build(original, module("b", imported))
    assert failure.value.code == "snapshot.module.declarations_mismatch"
    assert original.tbox.content == before
    configured = ModuleSource.model_validate(
        {
            **original.model_dump(),
            "ontology_declarations": (second, iri),
        }
    )
    result = build(configured, module("b", imported))
    assert result.manifest.modules[0].ontology_declarations == tuple(
        sorted((iri, second))
    )
    assert (URIRef(second), RDF.type, OWL.Ontology) in result.graph
    assert result.manifest.import_edges[0].target_module_id == "b"
    assert configured.tbox.content == original.tbox.content
    configured_before = configured.model_dump_json()
    with pytest.raises(SnapshotBuildError) as failure:
        build(configured)
    assert failure.value.code == "snapshot.import.unresolved"
    assert configured.model_dump_json() == configured_before
    unexpected = configured.model_copy(
        update={
            "tbox": source(
                "src/ontology/a.ttl",
                configured.tbox.content
                + b"<https://example.org/third> a owl:Ontology .",
            )
        }
    )
    unexpected_before = unexpected.model_dump_json()
    with pytest.raises(SnapshotBuildError) as failure:
        build(unexpected, module("b", imported))
    assert failure.value.code == "snapshot.module.declarations_mismatch"
    assert unexpected.model_dump_json() == unexpected_before
    assert (
        build(configured, module("b", imported)).closure_sha256 == result.closure_sha256
    )


@pytest.mark.parametrize(
    "declarations",
    [
        (),
        ("https://example.org/other",),
        ("https://example.org/a", "https://example.org/a"),
        ("https://example.org/a", "urn:extra"),
    ],
)
def test_explicit_declarations_reject_empty_duplicate_or_wrong_identity(declarations):
    with pytest.raises(ValueError):
        ModuleSource.model_validate(
            {
                **module("a", "https://example.org/a").model_dump(),
                "ontology_declarations": declarations,
            }
        )


def test_omitted_optional_fields_use_canonical_manifest_identity():
    snapshot = build(module("a", "https://example.org/a"))
    payload = snapshot.manifest.model_dump(mode="json", exclude_none=True)
    assert payload["schema_version"] == 2
    assert "linked_data" not in payload
    assert all("ontology_declarations" not in item for item in payload["modules"])
    canonical_hash = hashlib.sha256(
        json.dumps(
            payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode()
    ).hexdigest()
    restored = SnapshotManifest.model_validate_json(json.dumps(payload))
    assert restored.closure_sha256 == snapshot.closure_sha256 == canonical_hash


def test_derived_result_key_changes_for_each_declared_input_and_is_order_independent():
    closure, config, source_hash = ("a" * 64, "b" * 64, "c" * 64)
    first = derived_result_sha256(
        closure,
        builder_version="viewer-v1",
        config_sha256=config,
        input_hashes={"labels": source_hash, "query": "d" * 64},
    )
    assert first == derived_result_sha256(
        closure,
        builder_version="viewer-v1",
        config_sha256=config,
        input_hashes={"query": "d" * 64, "labels": source_hash},
    )
    assert first != derived_result_sha256(
        closure,
        builder_version="viewer-v2",
        config_sha256=config,
        input_hashes={"labels": source_hash, "query": "d" * 64},
    )
    assert first != derived_result_sha256(
        closure,
        builder_version="viewer-v1",
        config_sha256="e" * 64,
        input_hashes={"labels": source_hash, "query": "d" * 64},
    )
    with pytest.raises(ValueError):
        derived_result_sha256(
            closure,
            builder_version="viewer-v1",
            config_sha256=config,
            input_hashes={"closure": source_hash},
        )


def test_derived_result_key_keeps_canonical_unicode_and_nested_facts():
    hashes = {"ÃƒÂ©tiquette": "c" * 64, "query": "d" * 64}
    facts = {
        "builder_version": "viewer-ÃƒÂ©",
        "input_hashes": {"closure": "a" * 64, "config": "b" * 64, **hashes},
    }
    old_bytes = json.dumps(
        facts,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    assert (
        derived_result_sha256(
            "a" * 64,
            builder_version="viewer-ÃƒÂ©",
            config_sha256="b" * 64,
            input_hashes=hashes,
        )
        == hashlib.sha256(old_bytes).hexdigest()
    )


def test_snapshot_import_and_build_have_no_io_or_environment_bootstrap():
    code = """
import sys
import urllib.request

class NoIOImports:
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'MongoDBAPI', 'pymongo', 'requests', 'requests_cache', 'dotenv'}:
            raise AssertionError(f'Pure snapshot imported {fullname}')

sys.meta_path.insert(0, NoIOImports())
urllib.request.urlopen = lambda *a, **k: (_ for _ in ()).throw(AssertionError('network access'))
from datamodel_workflow.datamodel.snapshots.models import PinnedSource, ModuleSource
from datamodel_workflow.datamodel.snapshots.builder import build_snapshot
ttl = b'@prefix owl: <http://www.w3.org/2002/07/owl#> . <https://example.org/a> a owl:Ontology; owl:imports <https://remote.invalid/import> .'
pin = PinnedSource(repository='HisQu/Example', commit_sha='a' * 40, path='a.ttl', content=ttl)
module = ModuleSource(module_id='a', ontology_iri='https://example.org/a', tbox=pin)
other = ModuleSource(module_id='other', ontology_iri='https://example.org/other', tbox=PinnedSource(
    repository='HisQu/Example', commit_sha='a' * 40, path='other.ttl',
    content=b'@prefix owl: <http://www.w3.org/2002/07/owl#> . <https://example.org/other> a owl:Ontology .',
))
assert build_snapshot(root_module_ids=('a',), modules=(module, other),
    import_map={'https://remote.invalid/import': 'https://example.org/other'}).closure_sha256
"""
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr


def test_manifest_identity_golden_survives_builder_phase_refactors():
    a = module(
        "a",
        "https://example.org/a",
        b"<https://example.org/a> owl:imports <https://example.org/b> .\n",
        artifacts=(ArtifactSource(role="cqs", source=source("a.cqs.json", b"[]")),),
    )
    b = module("b", "https://example.org/b")
    assert (
        build(a, b).closure_sha256
        == "7d29eb6910f1602a959eff6cdfcb314ffa92025d7854de308717fbe62e25308b"
    )
