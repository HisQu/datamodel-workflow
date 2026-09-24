# WP6 accepted-example retrieval implementation

Status: backend retrieval and query index implemented. Active example retrieval
requires a configured vector file/revision and accepted results; model-producing
vector preparation and rollout remain explicit integration work.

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
`embedding.document_index`. `write_index` exports precomputed vectors atomically;
`DocumentIndex.load(path, revision)` validates its content-derived revision and
caches one instance per process, path and revision. Its manifest carries model ID,
model version, preprocessing version, dimension and per-document text hashes.
The query accepts only caller-supplied eligible IDs/text hashes and has no Mongo
dependency. `document_vector_id` encodes the complete `DocumentRef` as a stable
opaque SHA-256 key, separate from legacy RG numeric IDs. A producer must export
vectors under this ID and include the query revision. No provider embedding run
or existing corpus migration is implied by this package.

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
single path. Embedding 0.2.0 makes its base install query-only and puts its
legacy model, FAISS and Mongo dependencies in the `build` extra. Existing
consumers must select `embedding[build]` when moving to this version; DMW can
depend on the base package for the standard-library query module.

Verification: `tests/generation/test_example_retrieval.py` exercises exact revision filtering,
one rank/one accepted batch, a real upstream index, clean start, changed source and a disposable Mongo
accepted batch. Upstream `tests/test_document_index.py` verifies revision cache,
stable ties, missing vectors and tamper rejection. This is a backend seam; the
generation worker still needs its approved vector producer/index revision config
to supply the optional ranker in an active run.
