"""RG's view profile judged as a merge judges it (document-view.md DV-3): it names only terms
its data model declares, before and after the targeted seed `rg-stack-upgrade` loaded, so that
seed's change set is not refused at its merge. The model is RG's modules with the DMW library's,
which every project pins."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.content.ontology.model_graph import ModelGraph, ModuleGraph, model_graph
from dmw.content.process.abox_view import ABOX_VIEW_SCHEMA, AboxView
from dmw.content.process.artifacts import ArtifactContent, artifact_content_as
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.public.project import OxigraphRdfSyntax, canonical_graph
from dmw.content.services.change_sets.document_view_admission import view_problems
from dmw.kernel.refs import VersionRef
from tests.seed.seed_checks import held_items

UPGRADE: Final = "rg/rg-derived/rg-stack-upgrade"
RETIRED_DIOCESE: Final = "https://hisqu.de/rgo#Diocesis"


def _view_and_model(moved_by: str | None) -> tuple[str, AboxView, ModelGraph]:
    items = {**held_items("library"), **held_items("rg", moved_by=moved_by)}
    syntax = OxigraphRdfSyntax()
    modules = []
    views = []
    for item_id, item in items.items():
        if item.file.content.item_kind is ProjectItemKind.ONTOLOGY_MODULE:
            parsed = syntax.parse_turtle(item.content, maximum_triples=1_000_000)
            modules.append(
                ModuleGraph(
                    reference=VersionRef.parse(f"{item_id}@{item.blob}"),
                    name=item.path.stem,
                    prefixes=dict(parsed.prefixes),
                    graph=canonical_graph(parsed.triples, syntax),
                )
            )
        elif isinstance(artifact := item.file.content, ArtifactContent):
            if artifact.schema_name == ABOX_VIEW_SCHEMA:
                views.append((item_id, artifact_content_as(artifact, ABOX_VIEW_SCHEMA, AboxView)))
    ((view_id, view),) = views
    return view_id, view, model_graph(modules)


@pytest.mark.parametrize("moved_by", [None, UPGRADE], ids=["rg", "upgraded"])
def test_rgs_view_names_only_terms_its_data_model_declares(moved_by: str | None) -> None:
    # Spec: DV-3: a merge after which the view names a term the merged data model lacks, in the
    # role it uses it, is refused; RG's seed and its upgrade must merge.
    item, view, model = _view_and_model(moved_by)
    assert view_problems(item, view, model) == {}


def test_the_upgraded_view_naming_a_retired_term_would_be_refused() -> None:
    # Spec: DV-3, and the orchestrator's 9 Dec answer (option A): RGO 0.17 no longer declares
    # rgo:Diocesis, so the upgraded profile names rgo:Diocese only; naming both would stop the
    # upgrade's merge.
    item, view, model = _view_and_model(UPGRADE)
    written = view.model_dump(mode="json")
    for group in written["entities"]:
        if "https://hisqu.de/rgo#Diocese" in group["classes"]:
            group["classes"].append(RETIRED_DIOCESE)
    problems = view_problems(item, AboxView.model_validate(written), model)
    assert {key[2] for key in problems} == {RETIRED_DIOCESE}
