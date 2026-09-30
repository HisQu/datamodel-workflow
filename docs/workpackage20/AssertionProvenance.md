# Recorded assertion and source provenance

The shared [assertion projector](../../src/datamodel_workflow/assertion_provenance.py)
maps existing `AssertionEvidence` and frozen `SourceDocument` values into the
existing protected provenance graph. The modelling stage/human-edit and extraction
draft consumers supply their recorded output and action identities. This creates
no additional executor, source store, acceptance path or provider request.

## RDF mapping and evidence authority

Each recorded evidence claim has a deterministic, output-scoped `prov:Entity`
with its actual generating activity and derivation from the saved output.
`dcterms:type` retains the recorded `explicit`, `interpretation` or `unresolved`
basis and distinguishes verified from unverified source evidence. These are
classifications of the recorded claim, not historical truth or review approval.

The shared assertion checker parses the supplied ABox once and verifies every
claim's named triple, selected source ID, segment, exact quote and character range.
Only individually matching, non-unresolved claims receive an `rdf:Statement`
body, `prov:wasDerivedFrom` the canonical scoped document revision, and an
`oa:Annotation` target. The target is an `oa:SpecificResource` with `oa:hasSource`
the same document entity and `oa:hasSelector` an `oa:TextPositionSelector`.
The selector uses half-open Unicode code-point offsets into the immutable full
document text, including supplementary characters, combining marks and CRLF.
This follows the [Web Annotation text-position model](https://www.w3.org/TR/annotation-model/#text-position-selector).
The containing segment constrains validation; offsets are not made relative to it.

Domain IRIs come directly from the recorded assertion. A factoid can be queried
through `rdf:subject` without assuming an RG class or predicate namespace. The
projection reifies the triple without asserting that domain triple into the
provenance graph, preventing a source citation from becoming semantic acceptance.
Exact RDF object values, including their recorded language or datatype, remain
available. Additional source quotes and private rationales are omitted; assertion
literal values can themselves contain source words. The authenticated owner
download remains the privacy boundary, not a claim that this graph is public.

Identity binds the project, exact saved output, evidence claim and complete
document reference. Equal local document IDs in different corpora or revisions
cannot collapse, nor can repeated attempts reuse an earlier claim or selector.
Reprojecting the same facts is idempotent. Existing provenance helpers continue
to own documents, activities, people, reported model agents and frozen recipe associations.

## Historical and producer compatibility

No producer schema or prompt changes are needed: source IDs, immutable references,
spans, triple terms and evidence basis already belong to the recorded contracts.
Modelling uses only primary/reference and verified search sources available through
the selected stage's transcript prefix. Human-edited terminal ABox evidence is
checked against the current recorded ABox and attributed to the human edit;
the original provider stage and its evidence remain separate.

Historical outputs with no evidence remain event-auditable. Invalid ABox bytes,
ambiguous source IDs, unsupported triples, invalid spans and unresolved claims
retain unverified claim entities without source selectors. One invalid claim does
not suppress an independently valid claim. Missing or malformed old extraction
proposals retain their recorded event facts. This projection does not rerun today's
prompt resolver, ontology checker or source selection, and never replaces old text
with a current corpus revision. Modelling projection version 4 and the canonical
`dmw-symbolic-provenance-v2` mapping make the current projection explicit;
archived attempt bytes remain unchanged. A release with the older mapping remains
readable, but new execution or acceptance requires publishing a release with the
current mapping and preparing a new run. This also applies to already queued or
resumed work: the worker verifies its scoped release authority before dispatch.
Existing accepted provenance is loaded from its verified frozen bytes,
including during export, rather than projected again with today's mapping or facts.

## Reported provider facts

The existing usage ledger retains one immutable receipt for each logical GTA
adapter submission, including retries and tool corrections. It stores the
request-content hash, requested model and the response's nullable reported model,
response identifier and typed runtime facts. It does not copy credentials,
request bodies, transcripts or usage into a second journal. An authorized
thread/attempt loader reads these receipts through the connection usage owner.

Each submission activity is part of the recorded attempt and uses a hashed request
entity when that hash was recorded. Configured models are explicitly requested
evidence. Actual model and adapter agents come only from reported response facts;
old or unavailable facts stay unknown. Response identifiers may identify an API
response or a native turn; they are not guaranteed HTTP request IDs. Receipt times
record local submission/finalization observations, not provider computation times.
Runtime metadata is the runner adapter's reported GTA/SDK/CLI identity, never the
server's current installed version substituted into historical evidence.
Its entity points to the runtime agent with `dcterms:subject`; `prov:value` is one
canonical JSON literal with the reported `CompletionRuntimeFacts` fields
(`adapter_id`, optional `gta_version`, `gta_revision`, `sdk_name`/`sdk_version`,
`cli_name`/`cli_version`). Absent fields remain absent, and the entity identity
binds this exact object to its submission receipt.

These facts share the protected provenance path. They are not added to generation
outputs or example prompts. Metering counts logical adapter submissions; a native
client may perform multiple internal inferences whose reported usage is aggregate.

## Contribution retained and corrected

Lotta Freyburg's `feature/factoid_extraction` at
`ece0bdbec4e82613a0aa55185f6545fcc012003d` adds PROV-O links for factoids and
Web Annotation text selectors, with an example in `DMW-Output.ttl`. The integration
retains those capabilities through the current symbolic provenance owner. The
standalone script and root example are historical source material, not application
entry points or configured ontology inputs.

The original script chose the longest label/comment substring and read source text
from generated RDF rather than the selected immutable corpus revision. It also
assumed a first archival source, fixed RG terms and a `run_1` activity identifier,
and tagged extracted text as English. Those assumptions cannot establish exact
source grounding. Here the existing typed evidence and stored producer identities
replace those guesses; uncertain claims remain visible as uncertain.

## Verification

The assertion tests check RDF statement/object semantics, actual producer and
document links, repeated mentions, Unicode/CRLF offsets, distinct corpus/revision/
attempt identities, idempotence, one ABox parse, and selective grounding of failed
or incomplete records. Modelling tests cover full and independent ABox producers
and archived replay without today's prompt interpreter. Protected HTTP tests use
the existing disposable Mongo fixture for extraction and human-edit attribution.
The independent import test excludes application/storage adapters from the shared
projector. These tests verify software provenance mechanics, not historian approval
of the proposed assertion or completion of release/export work.
