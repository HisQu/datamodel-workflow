# WP7 pinned knowledge index and context selection

Status: backend source-aware index and full-context runtime path implemented.
Ranked production cutoffs and domain-quality equivalence remain unapproved.

`knowledge/config.py` declares module ownership and IRI roles for labels,
definitions, examples, typed terms and graph edges. The defaults use standard
RDF/RDFS/OWL/SKOS predicates; project-specific roles and annotation class IRIs
must be configured. The graph builder receives each WP4-pinned module graph and
the `closure_sha256`; it performs no network reads. Ownership comes from the
actual declaring source, allowing modules to share a namespace and rejecting
conflicting declarations. Imported closure modules can contribute labels and
relations without receiving own/edit authority. Every extracted term carries
its module/source when declared in a configured own source. The index identity hash covers closure,
configuration, terms and relations.

`rank_terms` uses deterministic lexical scoring with one bounded neighbor
expansion. `select_context` renders all own terms by default when the compact
model fits the configured threshold and actual token budget. Ranked mode uses
full and brief tiers; both count against the caller-provided model token counter.
The result records selected terms, reasons, ownership, index identity and
truncation. Annotation-only mode requires explicit class IRIs. Pure
`describe_term` derives concise label/definition/related-label text and a cache
key from the full index identity, so related-label or config changes invalidate
it. Accepted co-usage is intentionally absent until an accepted-set revision can
be supplied as a key.

The annotation runtime requires explicit `workflow.knowledge` ownership for the
intended own modules. It reparses all verified pinned closure module bytes to
retain source membership and renders the complete own model. GTA's existing
token estimate checks the configured context budget; it is not a provider-reported
or model-exact count. A full context exceeding the estimate fails before a
provider call. Ranked cutoffs remain inactive pending
ontology review and WP11 evaluation.

Technical check on the local `ebb982a` six-file selection (not an activated
complete import closure): explicit source namespaces yielded 95 owned terms and
113 indexed relations without conflicting own declarations. Adding
`rdfs:comment` as an explicit definition role yielded 19 own definitions; the
full rendered own context was 18,790 UTF-8 bytes, GTA-estimated at 4,773 tokens.
The three cross-file declarations observed were imported OBO annotation terms
outside configured own namespaces. The bibliography, events and geo source
files did not declare distinct ontology IRIs, so this experiment does not supply
missing release/import identity or authorize catalog activation.
Reproduce this read-only inspection from the sibling pinned checkout with
`.venv_test/Scripts/python.exe -m scripts.inspect_core_context`; the JSON
includes each source hash and the unresolved ontology identity list. Its
technical input hash is deliberately distinct from a WP4 closure hash.

`scripts/benchmark_context.py` runs a deterministic synthetic fixture with four
printed contexts and machine-readable recall, nDCG and rendered size metrics:

```powershell
.venv_test/Scripts/python.exe -m scripts.benchmark_context --json-out context-metrics.json
```

The fixture is **not approved domain gold**. Its metrics demonstrate
reproducibility and budget accounting, not quality equivalence; reviewer
inspection and WP11 held-out comparison are needed before activating cutoffs
for production ontology context. The existing OPA context path stays in place
until the generation consumer switches to this pinned index. No ontology
property meanings or module pin set are invented here.
The synthetic full baseline is only 74 whitespace-counted tokens, so the
proposed one-third size gate for large models does not apply to this fixture.
