# DMW Backend API and CLI Plan

## Goal

Expose the DMW workflows that are currently frontend-driven through a typed Python API
and a CLI, so ontology generation, prompt preview, diagnostics, review, and merge flows
can run without the frontend while reusing the same backend contracts.

## Design Principles

- Keep FastAPI routes as transport adapters, not the owner of workflow logic.
- Move reusable workflow calls into a small service layer with typed request/response models.
- Reuse existing Pydantic contracts from `api_models.py`, `ontology_contracts.py`, and
  `ontology_refs.py`.
- Keep branch-aware ontology identity first-class: branch slug, ontology version, TTL content,
  and `OntologyRef` travel together.
- Do not add a second persistence path. The CLI/API must use the same branch storage,
  placeholder locking, prompt-preview reuse, and progress semantics as the backend.
- Prefer narrow commands that map to real workflows over a broad generic RPC wrapper.

## Proposed Module Layout

- `src/datamodel_workflow/services/ontology_generation.py`
  - Resolve branch and ontology identity.
  - Validate regest/annotation availability.
  - Build prompt-preview cache keys.
  - Start generation and return progress/session metadata.
  - Own prompt-preview reuse for generate-after-preview.

- `src/datamodel_workflow/services/ontology_preview.py`
  - Assemble prompt preview inputs.
  - Call OPA preview.
  - Store and await prompt assemblies.
  - Return estimate metadata including `estimate_kind`.

- `src/datamodel_workflow/services/ontology_diagnostics.py`
  - Return OPA/haiu workspace diagnostics for branch+version.

- `src/datamodel_workflow/api.py`
  - Public Python facade for scripts and tests.
  - Provides functions with docstrings and typed inputs.

- `src/datamodel_workflow/cli.py`
  - Typer-based CLI using the public Python facade.

## Initial CLI Commands

- `dmw ontology preview`
  - Inputs: `--regest-id`, `--branch`, `--ontology-version`, `--message`,
    `--model`, `--context-mode`, annotation flags.
  - Output: JSON prompt token report and estimate kind.

- `dmw ontology generate`
  - Inputs: same as preview plus target ontology `--version`.
  - Output: session id, ontology id, and progress polling hint.

- `dmw ontology progress`
  - Inputs: `--session-id`.
  - Output: current progress/result JSON.

- `dmw ontology diagnostics`
  - Inputs: `--branch`, `--ontology-version`.
  - Output: OPA/haiu workspace paths, manifest status, cache match status.

- `dmw ontology refs`
  - Inputs: optional branch and tag filters.
  - Output: available branch/tag ontology refs.

## Implementation Steps

1. Extract prompt-preview logic from `routes/ontology.py` into `services/ontology_preview.py`.
   Keep the existing route response shape unchanged.
2. Extract workspace diagnostics into `services/ontology_diagnostics.py`.
   Keep `/api/ontology/workspace-diagnostics` as a thin wrapper.
3. Extract generation startup into `services/ontology_generation.py`.
   Leave background worker execution unchanged in the first pass.
4. Add `src/datamodel_workflow/api.py` facade functions with docstrings and typed kwargs.
5. Add Typer CLI commands that call the facade.
6. Add tests that call the service/facade directly and compare route behavior against it.
7. Add documentation with examples for backend-only local runs.

## Acceptance Criteria

- Existing frontend routes keep their response payloads.
- CLI preview and frontend preview call the same service code.
- CLI generate and frontend generate share placeholder locking and prompt-preview reuse.
- Branch A, branch B, and branch A again can run through the Python API without cache bleed.
- Concurrent CLI/API preview requests for different branches resolve different `OntologyRef`
  payloads and haiu workspaces.
- No route contains more than transport-level orchestration after extraction.

## Deferred

- Long-running progress streaming over CLI.
- Remote API client package for calling a deployed DMW instance.
- Rich terminal UI.
