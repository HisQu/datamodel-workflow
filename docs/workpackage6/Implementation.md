# WP6 accepted-example retrieval implementation

Status: backend retrieval, explicit source mapping and injected batched vector
production are software verified. Active example retrieval requires a configured
vector file/revision and accepted results. A real local model build, measured
ranking quality and production rollout remain pending.

`generation/examples.py` is the one example-selection boundary for annotation and
modelling. The caller supplies the authorized current document revisions, input
document and exact text, project branch/task, pinned snapshot hash, a source text
loader, and an optional revision-pinned Embedding index. WP5
`AcceptanceService.eligible_document_refs` defines accepted eligibility; the
selector intersects it with those current revisions and excludes the input.
It ranks once and calls `accepted_many` once for at most `max_examples` slots.
The returned frozen `Example` contains exact source text, `DocumentRef`, accepted
output, snapshot hash, score and optional reviewed explanation. WP8 formats it.

The index implementation is upstream in Embedding's
`embedding.document_index`. `embedding.index_builder.build_index` produces
whole-document vectors through an injected batch encoder; `write_index` exports
validated vectors and their explicit source mappings atomically.
`DocumentIndex.load(path, revision)` validates its content-derived revision and
caches one instance per process, path and revision. Its manifest carries model ID,
model version, preprocessing version, dimension and vector-to-document/source
section provenance. Each vector has a full embedded document span plus scoped
source revision, full-text hash, and section IDs/code-point spans/text hashes.
The query accepts only caller-supplied eligible IDs/text hashes and has no Mongo
dependency. `document_vector_id` encodes the complete `DocumentRef` as a stable
opaque SHA-256 key, separate from legacy RG numeric IDs. A producer must export
vectors mapped to this ID and include the query revision. The loader verifies
that each mapped source matches its complete opaque `DocumentRef` identity.
The builder embeds exact whole-document text; sections establish provenance and
do not introduce section-level ranking. No provider embedding run or existing
corpus migration is implied by this package.

`generation/example_index.py` adapts exact `SourceDocument` values to that upstream
builder without Mongo, settings or credentials. `scripts/build_example_index.py`
reads one `SourceDocument.model_dump_json()` per JSONL line, validates the source
contracts before loading a model, and prints the output path and revision to
configure as `workflow.index_path` and `workflow.index_revision`. Include both
query sources and potential accepted candidates; query eligibility and acceptance
remain the selector's authority. The export itself does not grant source access.

From the local sibling-worktree layout, this command installs the optional
upstream `encode` extra and uses an already-provisioned local checkpoint:

```powershell
uv run --with "../Embedding-query-index[encode]" python scripts/build_example_index.py --sources .local/sources.jsonl --output .local/example-index.json --model-path C:/models/checkpoint --model-id sentence-transformers/example --model-version EXACT_CHECKPOINT_REVISION --dimension 768
```

DMW pins Embedding 0.3.0 commit `d283d9b08892eac390d9f87a1ebbeba973c45c68`.
The same pinned optional model extra can be used without the sibling override:

```powershell
uv run --with "embedding[encode] @ git+https://github.com/HisQu/Embedding.git@d283d9b08892eac390d9f87a1ebbeba973c45c68" python scripts/build_example_index.py --sources .local/sources.jsonl --output .local/example-index.json --model-path C:/models/checkpoint --model-id sentence-transformers/example --model-version EXACT_CHECKPOINT_REVISION --dimension 768
```

Model ID/version and dimension
must describe the actual local checkpoint. The adapter uses existing
SentenceTransformer encoding with `local_files_only=True` and remote model code
disabled; it does not download a checkpoint. The caller must change the model
version when the checkpoint/configuration changes. The preprocessing label
records the exact whole-document input policy; arbitrary preprocessing is not
implemented by this command.

Schema-1 derived indexes are deliberately rejected with a rebuild instruction.
The local fictional research-trial index is disposable: rerun its existing
`example-index` command after upgrading, then restart the trial with its new
configured revision. Builder/encoder/hash/dimension failures leave the previous
export intact. A successful build atomically replaces the file; configure its
returned revision explicitly rather than continuing to use an older revision.

Missing acceptance, index, query vector or candidate vectors produces an empty
`ExampleSelection` with an explicit reason. An index hit cannot broaden the
accepted/current set; a changed accepted slot, snapshot or source text is omitted
with a warning. Candidate caps raise rather than rank an arbitrary prefix.
If accepted current candidates exist but no index is configured, the reason is
`missing_index`; if a configured index file is absent, runtime records
`configured_index_missing`. With no eligible accepted candidates, the more
specific `no_accepted_examples` or `no_current_accepted_examples` reason takes
precedence. A malformed or revision-mismatched configured index fails the
preparation rather than silently falling back.
The caller should record the reason in attempt provenance, and use pinned
snapshot examples when available.
Attempt and accepted-result provenance now retain the context index identity,
selected example document references and empty-selection reason, so a reviewed
result remains traceable after its queued work payload is no longer active.

The existing OPA/NER search code remains until its consumer is switched to this
single path. Embedding makes its base install query-only and puts its
legacy model, FAISS and Mongo dependencies in the `build` extra. Existing
consumers must select `embedding[build]` when moving to this version; DMW can
depend on the base package for the standard-library query and injected-builder
modules. The smaller `encode` extra only adds SentenceTransformer for neutral
local model production.

Verification: `tests/generation/test_example_retrieval.py` exercises exact revision filtering,
one rank/one accepted batch, a real upstream index, clean start, changed source and a disposable Mongo
accepted batch. Upstream `tests/test_document_index.py` verifies revision cache,
stable ties, missing vectors and tamper rejection. Upstream
`tests/test_index_builder.py` and DMW `tests/generation/test_example_index.py`
verify batched production, Unicode/non-RG provenance, stale/scoped identities,
atomic failure preservation and the JSONL command through active accepted-example
selection. Tests inject offline encoders; no local checkpoint was available in
this environment, so real-model ranking quality remains unmeasured. The worker
still needs an approved produced index and its returned revision configuration.
