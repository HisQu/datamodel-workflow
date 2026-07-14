# Haiu Cache and Ontology Workspaces

This guide covers the branch-aware ontology RAG runtime used by Datamodel
Workflow, OPA, and haiu.

## Runtime Roots

- `HAIU_STORAGE` selects the shared haiu storage root.
- OPA derives one unsuffixed workdir base per ontology ref:
  `DMW/ontologies/<repo>/<ref_type>__<ref_name>`.
- haiu appends the embedding model suffix, for example
  `--qwen3-embedding-4b`.

Each ontology ref gets its own parent workspace tree with `canonical`,
`canonical-backup`, and temporary `stage-*` children. Mutable ontology branches
must not share these workspaces.

## Embedding Cache

haiu keeps one shared SQLite embedding cache at:

```text
<HAIU_STORAGE>/.haiu-cache/embeddings.sqlite3
```

The cache key uses the embedding model, provider base URL, and exact text hash.
It intentionally does not include branch or workspace identity. Unchanged RDF
resource text can therefore reuse embeddings across `main`, feature branches,
tags, and commits while changed text gets embedded again.

## Manifests

OPA writes branch-aware metadata under:

```text
<HAIU_STORAGE>/DMW/ontology-manifests/
```

Per-ref manifests store the ontology ref, TTL hash, commit SHA, embedding model,
workdir base, and last sync time. `workdir-index.json` records which ontology
identity owns each sanitized workdir base and prevents path collisions before
haiu sync or retrieval starts.

## Reset One Ontology Ref

To reset one branch/tag/commit workspace:

1. Stop active OPA workers for that environment.
2. Remove the matching parent workspace below `<HAIU_STORAGE>/DMW/ontologies/`.
3. Remove the matching manifest below `<HAIU_STORAGE>/DMW/ontology-manifests/`.
4. Remove the matching entry from `workdir-index.json`.
5. Start OPA again and trigger a request for that ontology ref.

Do not delete `.haiu-cache/embeddings.sqlite3` for a single branch reset; keeping
it preserves safe cross-branch embedding reuse.

## Recover From Partial Sync

If a request fails during sync, keep `canonical-backup` intact. Remove only the
incomplete `stage-*` directory for that ontology ref, then retry the request. If
canonical cannot open read-only, OPA will resync even when the manifest matches.

Delete the global embedding cache only when provider/model settings changed in a
way that makes all cached vectors obsolete, or when disk pressure requires it.
