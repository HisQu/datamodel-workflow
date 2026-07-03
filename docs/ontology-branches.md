# Ontology Branches

Datamodel Workflow treats the selected ontology as explicit request provenance.
Generation requests still send the processed TTL content to OPA, but now also
include an `ontology_ref` object that identifies where that TTL came from.

## Ontology Ref

`ontology_ref` contains:

- `repo`: GitHub repository identity, for example `HisQu/Ontology-Development`.
- `ref_type`: `branch`, `tag`, or `commit`.
- `ref_name`: selected branch, scoped tag, or commit identifier.
- `base_ref_name`: optional source branch context.
- `commit_sha`: optional resolved Git commit.
- `file_path`: ontology file path, currently `files/processed/rg_ontology.ttl`.
- `ttl_sha256`: SHA-256 of the exact TTL payload sent to OPA.
- `ontology_family_id`: stable family identity for cross-branch cache reuse.

The current generation flow fetches versioned ontology TTL from the scoped tag
for the active DMW branch. This means two branches can both use version `1.2.3`
without sharing the same OPA/haiu workspace identity.

## Ownership

DMW owns branch selection, GitHub content fetching, TTL hashing, and passing
`ontology_ref` to OPA. OPA owns mapping that ref to a haiu workspace and deciding
whether retrieval state must be synced.

DMW does not manipulate LightRAG workspaces or embedding caches directly.

## GitHub Ref Lookup

Use `GET /api/github_ontology/refs` to discover selectable ontology refs. The
response includes active DMW ontology branches and, by default, their scoped
GitHub tags. Pass `include_tags=false` for branch-only discovery.

Use `GET /api/github_ontology/files/by-ref` when the caller already knows the
GitHub ref identity:

```text
/api/github_ontology/files/by-ref?ref_type=branch&ref_name=feature/foo&base_ref_name=main
```

The endpoint returns raw and processed TTL files, per-file blob hashes, per-file
TTL hashes, and a ready-to-forward `ontology_ref` for the processed ontology.
The legacy `/api/github_ontology/files/{tag}` route remains for version/tag
workflows.

## Generation Provenance

Generated ontology payloads include the selected `ontology_ref` and OPA's
`ontology_context` diagnostics. DMW also persists these fields with generated
ontology snippets when the backing collection accepts extra update fields, so
review/debug views can show which ontology ref and haiu workspace produced a
result.

See `docs/operations/haiu-cache-and-workspaces.md` for cache/workspace reset and
recovery notes.
