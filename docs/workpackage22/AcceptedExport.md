# Accepted extraction export

The exporter consumes only `load_accepted_extraction` from the acceptance owner.
The selection pins project, branch, exact source revision, release hash and accepted
revision. The owner verifies the durable acceptance operation, immutable release,
frozen RDF/provenance bytes and current source grants for the complete checked
dataset. A draft, technical report or reviewed pilot alone is not export authority.

The authenticated API is under `/api/threads/extraction-exports`: POST `/download`
returns a deterministic ZIP; POST the root starts a configured store export;
GET `/{operation_id}` returns progress; POST `/{operation_id}/retry` resumes it.
Downloads need no store configuration. Store destinations come from
`ApplicationSettings.exports`, default empty. Each target requires an explicit
deployment identity, data/query endpoints and writer IDs; an empty writer list
denies all writes. An optional `bearer_token_env` names a server-side environment
secret. Neither the secret nor an arbitrary client-supplied URL enters persisted
commands, manifests or settings. Current writer policy is checked before loading
accepted content or constructing transport.

The ZIP contains its manifest, N-Quads and independently usable N-Triples graph
files (also valid Turtle). Each manifest graph entry identifies its archive file,
original source path/hash, exported hash and triple count. RDFLib canonical labels
are scoped by graph identity; blank nodes retain their RDF node kind and cannot
merge across file graphs. Data and provenance graph identities include project,
release, exact source document/revision, accepted revision and acceptance operation.
Fixed datamodel modules and shapes share graph identities across documents using
the same project/release and exact source path/hash. The CQ graph is scoped to the
checked dataset manifest, check and revision within that project/release. Each graph
also includes canonical content in its identity. The manifest records the
canonicalization policy and RDFLib version; later revisions preserve old graph names.

Data, fixed datamodel modules, shapes and frozen acceptance provenance are separate
graphs. The CQ graph contains exactly the acceptance-time checked internal dataset
plus the shared named subclass links used by WP10. Ontology individuals, provenance,
shapes and unrelated historical releases do not become evidence. Store queries use
the explicit SPARQL protocol default graph and the existing bounded read-only query
parser and reviewed-answer comparator, including the accepted sample oracle.
Inference remains the recorded asserted policy. Failed/unavailable CQ results stay
in the export journal and prevent completion.

Each export operation pins the nonsecret destination configuration/deployment hash
and package manifest. Successful graph replacements receive independent durable
checkpoints. A timeout after a successful PUT leaves that graph retryable; repeating
PUT replaces the full immutable graph harmlessly, including shared release artifacts.
Checkpoints remain per export operation; shared graph names avoid storing duplicate
modules and shapes without adding a store cache. Store outages do not undo internal
acceptance. A changed endpoint/deployment under the same ID rejects old checkpoint
reuse. Authenticated retries recheck current source and destination grants.

This mode exports immutable named graphs. It does **not** promote a mutable live
dataset, promise multi-graph atomicity or assert conformance of unrelated destination
data. `live_promotion` is rejected before writes because Graph Store PUT supplies no
atomic checked-target revision enforcement. The file manifest records the checked
internal dataset revision/manifest/check identity and the exact CQ graph instead.

Tests cover deterministic literals/blank nodes/archive bytes, current grants,
foreign ownership, interrupted writes, changed destination identity, pending CQ
failure and protected downloads. Explicit disposable integration options exercise
the same adapter against local Fuseki and QLever, including repeated replacement,
exact named-graph CQ scope, ASK/SELECT comparison and QLever authenticated writes.
These synthetic fixtures prove mechanics, not scientific release approval.
Pinned deployment and restart-persistence evidence remains in [LocalStores](LocalStores.md).
