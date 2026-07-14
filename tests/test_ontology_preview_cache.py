from __future__ import annotations

from src.datamodel_workflow.services import ontology_preview


def _clear_cache() -> None:
    ontology_preview.PROMPT_PREVIEW_CACHE.clear()
    ontology_preview.PROMPT_PREVIEW_CACHE_TIMESTAMPS.clear()
    ontology_preview.PROMPT_PREVIEW_INFLIGHT.clear()


def test_prompt_preview_cache_prunes_expired_entries(monkeypatch):
    _clear_cache()
    monkeypatch.setenv("ONTOLOGY_PROMPT_PREVIEW_CACHE_TTL_SECONDS", "10")
    ontology_preview.PROMPT_PREVIEW_CACHE["old"] = {"instruction_prompt": "OLD"}
    ontology_preview.PROMPT_PREVIEW_CACHE["fresh"] = {"instruction_prompt": "FRESH"}
    ontology_preview.PROMPT_PREVIEW_CACHE_TIMESTAMPS["old"] = 100.0
    ontology_preview.PROMPT_PREVIEW_CACHE_TIMESTAMPS["fresh"] = 109.0

    ontology_preview.prune_prompt_preview_cache(now=111.0)

    assert list(ontology_preview.PROMPT_PREVIEW_CACHE) == ["fresh"]
    assert list(ontology_preview.PROMPT_PREVIEW_CACHE_TIMESTAMPS) == ["fresh"]


def test_prompt_preview_cache_prunes_to_size_budget(monkeypatch):
    _clear_cache()
    monkeypatch.setenv("ONTOLOGY_PROMPT_PREVIEW_CACHE_MAX_CHARS", "7")
    ontology_preview.PROMPT_PREVIEW_CACHE["a"] = {"instruction_prompt": "1234"}
    ontology_preview.PROMPT_PREVIEW_CACHE["b"] = {"instruction_prompt": "5678"}
    ontology_preview.PROMPT_PREVIEW_CACHE_TIMESTAMPS["a"] = 100.0
    ontology_preview.PROMPT_PREVIEW_CACHE_TIMESTAMPS["b"] = 101.0

    ontology_preview.prune_prompt_preview_cache(now=102.0)

    assert list(ontology_preview.PROMPT_PREVIEW_CACHE) == ["b"]
    assert "a" not in ontology_preview.PROMPT_PREVIEW_CACHE_TIMESTAMPS


def test_pop_prompt_preview_assembly_removes_timestamp():
    _clear_cache()
    ontology_preview.store_prompt_preview_assembly(
        "cache-key",
        {
            "instruction_prompt": "I",
            "reference_ontology_ttl": "RAG_TTL",
            "estimate_kind": "cached_rag",
        },
    )

    result = ontology_preview.pop_prompt_preview_assembly("cache-key")

    assert result == {
        "instruction_prompt": "I",
        "reference_ontology_ttl": "RAG_TTL",
        "estimate_kind": "cached_rag",
    }
    assert "cache-key" not in ontology_preview.PROMPT_PREVIEW_CACHE
    assert "cache-key" not in ontology_preview.PROMPT_PREVIEW_CACHE_TIMESTAMPS


def test_base_only_prompt_preview_assembly_is_not_reused_for_generation():
    _clear_cache()

    ontology_preview.store_prompt_preview_assembly(
        "cache-key",
        {
            "instruction_prompt": "BASE_ONLY",
            "reference_ontology_ttl": "",
            "estimate_kind": "base_only",
        },
    )

    assert "cache-key" not in ontology_preview.PROMPT_PREVIEW_CACHE
    assert ontology_preview.pop_prompt_preview_assembly("cache-key") is None


def test_cached_rag_prompt_preview_assembly_is_reusable():
    assert ontology_preview.is_reusable_prompt_assembly(
        {
            "instruction_prompt": "RAG",
            "reference_ontology_ttl": "RAG_TTL",
            "estimate_kind": "cached_rag",
        }
    )
