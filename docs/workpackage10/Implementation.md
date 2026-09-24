# WP10 offline checker implementation

The shared checking core is `datamodel_workflow.validation.run_check(ValidationInput)`.
It is independent of app startup, MongoDB and providers. The same callable backs
`scripts/check_datamodel.py job.json` and the authenticated, draft-only
`POST /api/validation/check` adapter. The HTTP adapter accepts bounded inline
artifacts, returns `source_trust: client_supplied_unverified` and never approves a
catalogue or marks a submitted closure as the current release.
The WP9 annotation worker produces labelled spans; its source/label validator
remains appropriate there. The WP11 modelling worker and WP12 publication
preparation already call `run_check` over exact snapshot bytes and fixtures.
WP21/28 will reuse it for prospective integrated datasets; assembling that
dataset and conditionally writing it remain separate responsibilities.

`ValidationInput` supplies a WP4 closure SHA-256, exact module/ABox/SHACL bytes and
their SHA-256s, CQ contracts, optional accepted regression examples and an explicit
policy. When a WP4 `SnapshotManifest` JSON is supplied, the checker recomputes its
closure identity and verifies module, shape and supplied CQ catalogue paths/hashes.
Strict policy requires a schema-versioned JSON CQ catalogue per selected root or
explicitly edited module with
`{"schema_version":1,"module_id":"...","cqs":[...]}`. The CQ records must exactly
match the executable records supplied to the checker, including reviewed answers;
substitution with the same claimed commit fails. A server adapter must
still authenticate a manifest's origin; internal hash consistency alone does not.
The derived report hash uses the existing WP4 `derived_result_sha256` helper and
changes with any input bytes, CQ expectation, review revision, exemption or policy.
The report also records the installed RDFLib and pySHACL versions, and changing
either version changes its identity without changing the source closure hash.

WP12 adds a precommit `candidate_tree_sha256` and exact candidate source hashes
with an explicit owned-path set. The checker verifies unchanged imported paths
against the trusted base manifest while checking changed owned TBox, shape and
CQ bytes. Combined shapes may have a generated path; their graph must equal the
union of the pinned individual shape modules. After publication, a new WP4
manifest pins final bytes and commit, and the same strict checker accepts the
release without candidate mode. `source_commit_sha` on an individual CQ is an
optional historical origin, not the containing catalogue's release commit;
requiring the latter inside the CQ file would make its commit identity circular.
The manifest's exact catalogue artifact pin is the release source authority.
Checker version `wp10-checker-8` preserves the bounded candidate SHACL
source-union proof previously duplicated in publication. Its process is network
disabled, follows the configured deadline up to 30 seconds, and fails closed.
See the [reuse audit](../CleanupAudit-2026-09-24.md).

Version 8 also verifies any supplied final-release shape member list against the
exact pinned inventory, even when the combined graph has a directly pinned path.
WP20 reuses this identity rule and the checker-owned CQ catalogue comparison;
extraction does not maintain a second contract verifier.

The report separates RDF syntax, vocabulary references, shape syntax, pySHACL
conformance, catalogue/coverage checks, CQ execution, reviewed-answer comparison,
accepted-example regressions and optional ROBOT status. `passed`, `failed`,
`skipped` and `unavailable` have distinct meanings. An unreviewed result retains
its observed ASK/SELECT value but has a skipped, **unassessed** comparison; a
release policy requiring review makes it blocking. Explicit `false` ASK and empty
SELECT expectations can pass. SELECT comparison uses RDF term kind, datatype and
language, preserves multiplicity and ignores order unless the CQ requests order.
Version 6 treats bare strings and explicit `xsd:string` as the same RDF 1.1 term
in reviewed CQ rows and modelling evidence through one shared comparator. Original
terms stay in reports; other datatype, language and lexical distinctions remain.
The checker version changes the evidence identity; old reports are not rewritten.
Blank-node fixture matching is deliberately unsupported and fails explicitly.

The supported inference profile is **asserted instance data with explicit named-class
subclass matching** (`none`). The proposed ABox (or explicit regression fixture) alone supplies instance triples
to SHACL and CQs; only pinned TBox `rdfs:subClassOf` links between named classes are
projected into their data graphs. SHACL class checks respect the declared hierarchy;
CQs can explicitly join those links without inventing inferred instance types. In particular, ontology-side `owl:NamedIndividual` and
property-value triples cannot create SHACL targets, satisfy required values or
answer corpus CQs. A wildcard CQ can observe schema hierarchy links, so source
questions must use source-specific patterns.
This projection does not add domain/range types, property values or inferred
triples. A declared `sh:entailment` is rejected because this profile cannot
honor it. Turtle and N-Triples are the only allowed input formats; no imports
are fetched. CQ parsing
and evaluation run in a killable socket-disabled child process with time and row
caps. Only ASK/SELECT are accepted; SERVICE, FROM and update operations fail.
pySHACL runs in another bounded socket-disabled child with import traversal,
SHACL-SPARQL, SHACL-JS and SHACL-AF targets/rules/expressions disabled. Engine
exceptions are reported as failed validation, never as conformant shape syntax.
Domain/range declarations never create min-count requirements.
`derive_shape_suggestions` emits only unreviewed
class/datatype range hints for declared classes and datatypes with an explicit
domain; it records unsupported OWL restrictions/anonymous expressions and never
adds its hints to the checked SHACL graph. Schema references in basic/complex paths and CQ graph
patterns are checked against the candidate closure, while RDF built-ins and
instance IRIs are not treated as missing schema terms. Custom terms declared as
`rdfs:Datatype` count as schema declarations.
With a verified snapshot manifest, the full frozen ontology closure supplies
definitions, but vocabulary reference checks inspect schema use in the selected
root modules and explicitly edited candidate TBoxes. ABox, SHACL, CQ and fixture
references are always inspected. Unused metadata inside read-only dependencies
does not become a candidate repair obligation; its discovery status remains in
the pinned manifest. Strict shape/CQ artefact requirements apply to the same
root and edited module roles; any supplied dependency CQ catalogue is still
checked against its pinned bytes. Without a manifest, all supplied TBox inputs
are inspected.

The current contract checks side-by-side commit metadata when a WP4 manifest is
supplied, declared schema references, caller-supplied owned-term coverage or
reasoned exemptions, accepted example regressions, CQ origin/revision and shape
review metadata under strict policy. That policy requires actual pinned shape and
CQ bytes for each selected root or explicitly edited module, a CQ catalogue review revision, and a reviewed expected
outcome for every applicable CQ in each supplied accepted example. The checker
cannot establish that the supplied owned-term inventory or accepted-example set
is complete, or that old failing expectations were not rewritten: this needs a
trusted prior baseline and the still-open D18 breaking-version policy. It does
**not** import or approve the RG/English CQ catalogues, decide D18 release
strictness, or run optional ROBOT. A required but unconfigured ROBOT section is
`unavailable` and blocking. Catalogue promotion and server-side release
authorization remain separate owners; this checker cannot grant them.
The HTTP adapter has a 4-million-character JSON cap, 100-CQ limit, fixed RDF
triple limit and two concurrent checker slots. It rejects unsupported fixture
fields rather than silently ignoring them; regression jobs use the CLI or a
trusted worker until an authenticated fixture source is integrated.

The CLI job JSON contains `closure_sha256`, `modules`, `abox`, optional `shapes`,
`cqs`, `policy`, `owned_terms`, `unconstrained_terms`, optional `manifest_path`,
shape provenance, `accepted_examples`, and `cq_catalogues` keyed by module ID.
Each RDF or CQ-catalogue file entry has a relative
`path`, exact `sha256` and optional `format` (`turtle` or `nt`). The CLI exits 0
for a nonblocking report, 1 for a blocking report and 2 for malformed input.
Focused synthetic tests cover negative and empty answers, an unreviewed proposal,
scope exclusion, unsupported query operations, missing schema terms, shape errors,
timeouts, accepted-example receipts, manifest mismatch, CLI parity and the HTTP
draft boundary. They test checker mechanics, not historian-approved gold answers.

## Read-only Linked Data inputs (2026-09-24)

Version 2 snapshot manifests also pin resolved external schema documents. The same
input identity verifier includes their canonical bytes in the closure/candidate
source tree and rejects changing, omitting or claiming these URLs as owned paths.
Git modules remain the only possible edit targets. Runtime preparation and knowledge
loading use the same verified inputs; no parallel checker or dependency cache exists.
The report keeps exact missing IRIs and adds the recorded retrieval/definition
diagnostic when available. A failed HTTP fetch is not a claim that the term does not
exist. Only the WP4 source boundary fetches; report replay stays offline.
