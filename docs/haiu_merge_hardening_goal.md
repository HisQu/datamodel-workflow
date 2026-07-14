# Haiu Merge Hardening Goal

## Objective

Finish the DMW/OPA/haiu merge path with minimal tech debt by tightening ontology identity, prompt-preview reuse, RAG cache UX, fallback policy, diagnostics, tests, and model metadata. Keep ownership clean:

- DMW owns user/API workflows, GitHub ontology selection, frontend state, backend endpoints, and request contracts.
- OPA owns prompt assembly, generation orchestration, ontology-ref RAG routing, diagnostics shape, and strict request policy.
- haiu owns storage layout, workspace lifecycle, sync, retrieval, and embedding cache internals.
- GTA owns model metadata, with KISSKI model specs kept current for DMW/OPA model selection.

## Clarifications To Preserve

### Ontology Identity

The frontend is branch-aware today because tag/version lists are fetched with the active branch. The remaining smell is representational: `branch` and `ontology_version` still travel as separate loose fields through much of the UI/API. The cleaner target is one explicit ontology identity object containing both values and, where available, the resolved `ontology_ref`.

Target object:

```json
{
  "branch": "main",
  "version": "1.16.2",
  "ref": {
    "ref_type": "tag",
    "ref_name": "main_v1.16.2",
    "ttl_sha256": "..."
  }
}
```

This does not require changing user-facing behavior. It reduces ambiguity in code and makes it harder to accidentally treat a bare version as globally unique.

### Prompt Preview Reuse

If preview has already assembled the Stage-1 prompt, generation should reuse the exact assembly when the user clicks Generate with unchanged inputs. Current implementation stores a one-time server-side exact-match cache. Remaining hardening:

- expose whether generation reused a preview assembly in logs/result metadata,
- avoid duplicate work if Generate is clicked while preview is still in flight,
- add broader tests for cold cache, warm cache, changed-input cache miss, and simultaneous branch requests.

### Cold RAG Cache UX

Cold cache means the ontology workspace manifest is missing or stale. Preview should not silently report the base prompt as if it were the real assembled prompt. It should return an explicit estimate kind:

- `cached_rag`: preview used real cached haiu retrieval,
- `base_only`: preview skipped live RAG because cache is cold,
- `full_ontology`: preview injected the full ontology,
- `unavailable`: preview failed.

Frontend should display this distinction with centralized i18n strings.

### Server-Side Preview Cache Scope

The existing regest/version generation lock prevents two users from generating the same target ontology simultaneously. It does not guarantee preview and generate hit the same backend process when multiple workers or replicas exist. For local/single-worker this is fine. For production, use one of:

- one worker plus current in-memory cache,
- sticky sessions,
- shared cache,
- persisted prompt preview artifact.

For this merge, keep the cache in-memory but add metadata, TTL/size guardrails, and tests.

### Legacy OPA Fallback

The legacy request-scoped RAG fallback triggers when `create_prompts(..., include_current_ontology=True, context_mode="rag")` is called without `ontology_ref`. DMW branch-aware generation should always send `ontology_ref`. We can add strict mode first, then remove or fail the fallback once tests prove no DMW path depends on it.

### Diagnostics

Diagnostics are operational facts about the ontology RAG workspace:

- ontology ref,
- workdir base,
- resolved parent workdir,
- canonical workspace,
- embedding cache DB,
- manifest path,
- workdir index path,
- whether manifest exists,
- whether manifest matches the request,
- whether sync would be skipped.

DMW should expose this for debugging branch/cache behavior without requiring shell access.

## Work Plan

### Slice 1: Document And Clarify

- Add this goal document.
- Explain current branch/version behavior and remaining representational issue.
- Identify exactly when legacy fallback triggers.

### Slice 2: Cold Cache UX

- Add `estimate_kind` and cache-state fields to OPA preview return.
- Pass those fields through DMW.
- Surface them in the frontend using i18n.
- Keep existing behavior: do not run multi-minute sync during preview when cache is cold.

### Slice 3: Prompt Preview Reuse Hardening

- Add reusable preview metadata and reuse result logging.
- Add TTL/size guardrails to DMW preview cache.
- Ensure generate does not duplicate preview work when a matching preview is already in flight.
- Add focused tests.

### Slice 4: Ontology Identity Object

- Introduce a shared DMW contract for `{branch, version}` identity.
- Keep existing API fields for compatibility initially.
- Refactor frontend/backend internals to pass the object where practical.
- Avoid redundant code and leave user-facing functionality unchanged.

### Slice 5: Strict OPA Ontology Ref Policy

- Add `OPA_REQUIRE_ONTOLOGY_REF`.
- Enable it in DMW generation payload environment/config where appropriate.
- Test that DMW never hits legacy fallback.
- Decide whether to remove fallback after compatibility review.

### Slice 6: Diagnostics Endpoint

- Add DMW endpoint that delegates to OPA diagnostics for selected ontology identity.
- Return diagnostics JSON for UI/CLI/API use.
- Add tests.

### Slice 7: Thorough Integration Tests

- Add a dedicated suite for:
  - cold branch preview,
  - warm branch preview,
  - changed input cache miss,
  - two ontology refs sequentially,
  - two ontology refs concurrently,
  - generate reuses preview assembly,
  - legacy fallback strict-mode rejection.

### Slice 8: Backend API And CLI Plan

- Write an implementation plan for a sidecar Python API/CLI that exposes frontend workflows directly against backend APIs.
- Defer implementation until core flaws above are addressed.

### Slice 9: OPA Module Split

- Split `nlp_ont_pipeline.py` gradually:
  - `prompt_preview.py`,
  - `stage1.py`,
  - `stage2.py`,
  - keep `rag/ontology_context.py` as the RAG boundary.
- Use compatibility imports to avoid a disruptive migration.

### Slice 10: GTA/KISSKI Model Update

- Locate GTA model catalog/specs.
- Update KISSKI model availability based on the provided GWDG announcement.
- Prefer hardcoded KISSKI specs in GTA over depending on haiu for model metadata.
- Add tests/docs for removed/replaced models.

## Current Priority

Implement Slice 2 first, because it fixes misleading UI semantics without changing the generation contract. Then harden prompt reuse and broaden tests.
