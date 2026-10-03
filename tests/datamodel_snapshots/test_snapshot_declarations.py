"""Ownership checks for explicit ontology headers in pinned modules."""

import pytest

from datamodel_workflow.datamodel.snapshots.models import ModuleSource, PinnedSource
from datamodel_workflow.datamodel.snapshots.builder import (
    SnapshotBuildError,
    build_snapshot,
)


def _module(
    module_id: str,
    primary: str,
    secondary: str | None = None,
    imports: tuple[str, ...] = (),
) -> ModuleSource:
    headers = (primary,) if secondary is None else (primary, secondary)
    content = (
        "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
        + "".join(f"<{iri}> a owl:Ontology .\n" for iri in headers)
        + "".join(f"<{primary}> owl:imports <{iri}> .\n" for iri in imports)
    ).encode()
    return ModuleSource(
        module_id=module_id,
        ontology_iri=primary,
        ontology_declarations=headers if secondary is not None else None,
        tbox=PinnedSource(
            repository="HisQu/Ontology-Development",
            commit_sha="a" * 40,
            path=f"{module_id}.ttl",
            content=content,
        ),
    )


@pytest.mark.parametrize("duplicate_is_primary", [True, False])
def test_ontology_header_is_owned_by_only_one_module(duplicate_is_primary: bool):
    primary_a = "https://example.org/a"
    primary_b = "https://example.org/b"
    shared = primary_b if duplicate_is_primary else "https://example.org/shared"
    modules = (
        _module("a", primary_a, shared),
        _module("b", primary_b, None if duplicate_is_primary else shared),
    )
    before = tuple(module.model_dump_json() for module in modules)
    with pytest.raises(SnapshotBuildError) as failure:
        build_snapshot(root_module_ids=("a", "b"), modules=modules)
    assert failure.value.code == "snapshot.module.declaration_owner_conflict"
    assert tuple(module.model_dump_json() for module in modules) == before
    repaired = (modules[0], _module("b", "https://example.org/unique-b"))
    assert (
        len(
            build_snapshot(
                root_module_ids=("a", "b"), modules=repaired
            ).manifest.modules
        )
        == 2
    )


def test_secondary_declaration_is_not_an_implicit_import_alias():
    primary = "https://example.org/a"
    secondary = "https://example.org/secondary"
    importer = "https://example.org/b"
    modules = (
        _module("a", primary, secondary),
        _module("b", importer, imports=(secondary,)),
    )
    with pytest.raises(SnapshotBuildError) as failure:
        build_snapshot(root_module_ids=("b",), modules=modules)
    assert failure.value.code == "snapshot.import.unresolved"
    assert modules[0].ontology_declarations == (primary, secondary)
    assert modules[1].tbox.content.endswith(
        f"<{importer}> owl:imports <{secondary}> .\n".encode()
    )

    result = build_snapshot(
        root_module_ids=("b",),
        modules=modules,
        import_map={secondary: primary},
    )
    assert result.manifest.import_edges[0].imported_iri == secondary
    assert result.manifest.import_edges[0].target_ontology_iri == primary
