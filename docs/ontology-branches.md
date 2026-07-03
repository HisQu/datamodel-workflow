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
