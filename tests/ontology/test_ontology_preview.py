"""The retained CLI preview binds an exact branch ref and shares matching work."""

from __future__ import annotations

import asyncio
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from src.datamodel_workflow import branch_storage
from src.datamodel_workflow.api_models import OntologyPromptPreviewRequest
from src.datamodel_workflow.github_io import ONTOLOGY_TTL_PROCESSED
from src.datamodel_workflow.ontology_refs import ttl_sha256
from src.datamodel_workflow.services import ontology_identity, ontology_preview


def _request(branch: str = "feature_foo") -> OntologyPromptPreviewRequest:
    return OntologyPromptPreviewRequest(
        regest_id="10300011", branch=branch, ontology_version="1.2.3",
        user_input="Model petitioners", model_name="shared-id", provider="google",
        context_mode="rag",
    )


def _install_preview(monkeypatch, preview) -> None:
    module = ModuleType("opa.nlp_ont_pipeline")
    module.preview_ontology_stage1_prompt = preview
    monkeypatch.setitem(sys.modules, "opa.nlp_ont_pipeline", module)


def test_preview_request_key_scopes_provider_owner_branch_and_input() -> None:
    inputs = dict(
        user_id="alice", regest_id="10300011", branch_slug="feature_foo",
        ontology_version="1.2.3", user_input="Model petitioners",
        min_example_version="1.0.0", model_name="shared-id", provider="google",
        context_mode="rag", include_annotations=True,
        use_only_existing_ontology_terms=False, allow_text_interpretation=False,
        ontology_ref={"commit_sha": "a" * 40},
    )
    key = ontology_preview.prompt_preview_request_key(**inputs)
    for changed in (
        {"user_id": "bob"}, {"branch_slug": "feature_bar"},
        {"provider": "openai"}, {"ontology_ref": {"commit_sha": "b" * 40}},
        {"user_input": "Model donors"},
    ):
        assert ontology_preview.prompt_preview_request_key(**{**inputs, **changed}) != key


@pytest.mark.asyncio
async def test_preview_passes_exact_scoped_tag_and_provider_to_opa(monkeypatch) -> None:
    ontology_preview.PROMPT_PREVIEW_INFLIGHT.clear()

    async def branch_context(branch: str):
        assert branch == "feature_foo"
        return SimpleNamespace(branch_slug=branch, github_branch="feature/foo")

    monkeypatch.setattr(branch_storage, "resolve_branch_context", branch_context)
    monkeypatch.setattr(ontology_identity, "_get_file_from_ref",
                        lambda *args, **kwargs: ("RAG_TTL", "a" * 40, "b" * 40))
    preview = AsyncMock(return_value={
        "promptTokenReport": {"stage1": {
            "requested_total_tokens": 42, "effective_total_tokens": 40,
        }},
        "estimateKind": "cached_rag", "ragCacheReady": True,
    })
    _install_preview(monkeypatch, preview)

    result = await ontology_preview.preview_ontology_prompt(
        request=_request(), user_id="alice",
    )

    assert result["estimated_prompt_tokens"] == 42
    assert result["effective_prompt_tokens"] == 40
    assert result["provider"] == "google"
    assert preview.await_args.kwargs["ontology_ttl_string"] == "RAG_TTL"
    assert preview.await_args.kwargs["provider"] == "google"
    assert preview.await_args.kwargs["ontology_ref"] == {
        "repo": "HisQu/Ontology-Development",
        "ref_type": "tag", "ref_name": "feature_foo_v1.2.3",
        "base_ref_name": "feature/foo", "commit_sha": "a" * 40,
        "file_path": ONTOLOGY_TTL_PROCESSED,
        "ttl_sha256": ttl_sha256("RAG_TTL"),
        "ontology_family_id": "HisQu/Ontology-Development",
    }


@pytest.mark.asyncio
async def test_concurrent_matching_preview_deduplicates_only_its_branch(monkeypatch) -> None:
    ontology_preview.PROMPT_PREVIEW_INFLIGHT.clear()

    async def branch_context(branch: str):
        return SimpleNamespace(branch_slug=branch, github_branch=branch.replace("_", "/"))

    def ontology_file(*args, ref_name: str, **kwargs):
        return "TTL::" + ref_name, "a" * 40, "b" * 40

    seen: list[str] = []

    async def preview_stage(**kwargs):
        ref_name = kwargs["ontology_ref"]["ref_name"]
        seen.append(ref_name)
        await asyncio.sleep(0.01)
        return {"promptTokenReport": {"stage1": {
            "requested_total_tokens": 101 if ref_name.startswith("feature_a") else 202,
        }}}

    monkeypatch.setattr(branch_storage, "resolve_branch_context", branch_context)
    monkeypatch.setattr(ontology_identity, "_get_file_from_ref", ontology_file)
    _install_preview(monkeypatch, preview_stage)

    results = await asyncio.gather(*(
        ontology_preview.preview_ontology_prompt(request=_request(branch), user_id="alice")
        for branch in ("feature_a", "feature_a", "feature_b")
    ))

    assert [result["estimated_prompt_tokens"] for result in results] == [101, 101, 202]
    assert sorted(seen) == ["feature_a_v1.2.3", "feature_b_v1.2.3"]
    assert ontology_preview.PROMPT_PREVIEW_INFLIGHT == {}
