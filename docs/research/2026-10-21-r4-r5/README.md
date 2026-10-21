# R4 and R5 · DMW design digest

Status: design proposals, 2026-10-21 · Lane h2 · No implementation in this change.

The reports inform [ADR-0024](../../adr/0024-identity-for-companion-apps.md) and
[ADR-0025](../../adr/0025-write-back-from-companion-apps.md). Johannes decides whether to
accept them. His [2026-10-20 decisions](../../sources/johannes-intent-2026-10-20.md#mvp-3-decisions-q-113-to-q-121-same-day-verbatim)
and [2026-10-21 statements](../../sources/johannes-intent-2026-10-21.md#verbatim) govern.
Source numbers below are local to each report: **R4 S1 is not R5 S1**. The reports contain
the numbered references, URLs, access dates and evidence qualifications.

## R4 · Shared login and attributable edits

[Report](r4-shared-login-research-report.md) ·
[Evidence ledger](r4-shared-login-evidence-ledger.json) ·
[Search log](r4-shared-login-search-log.json)

**Finding for DMW.** Use native OIDC, with an explicit mapping back to a DMW account.
A successful login does not prove that an edit records its human author. R4 recommends
a separate provider, preferably an existing university/community service; that removes
protocol implementation from the research application. It does not remove local account
mapping, authorization or audit work (R4 S11, S67, S70–S72; documentation and synthesis).

**Fit to DMW.** A second identity directory would duplicate module A's approved accounts,
password recovery and sessions. R4 identifies a useful middle option: Hydra supplies the
OIDC protocol engine while DMW supplies login and consent; Kratos is optional (R4 S23,
S25). ADR-0024 recommends this composition for MVP 3, rather than moving accounts now.
It adds a Go service and durable protocol storage, but no Java service beyond
ResearchSpace. This is DMW-specific judgement, not R4's overall winner or a proven
RAM advantage. An existing research AAI remains a future upstream identity source.

**Alternatives.** Embedding an OP with Authlib/idpy-oidc avoids another process but gives
DMW ownership of protocol assembly, signing keys, codes, claims and conformance (R4
S55–S57, P1). A proxy can gate access without selecting the right backend user; trusted
headers need documented backend support and protection from direct access and spoofing
(R4 S37, S60–S64). Institutional federation is an upstream layer, not a substitute for
the DMW account link; DFN/NFDI registration and attribute release still need work (R4
S67–S71, P2). No such service is shown to be provisioned for DMW.

**Identifiers and lifecycle.** Key identities by exact `(issuer, subject)`, never email
or `preferred_username` (R4 S1). Supply an opaque, durable pairwise subject per companion
app and a separately protected mapping in A. ResearchSpace's username claim must also
be opaque because its user IRI uses that value ([trial RS-5](../researchspace-trial.md#rs-5--login)).
Link existing accounts only after proof of control or recorded administrator review;
do not merge matching emails automatically (R4 S11, S76, P3). Disable access in every
layer and test existing sessions, not just fresh login (R4 S5–S8). Pseudonymous IDs are
not anonymous to DMW, which keeps the mapping (R4 S65–S66; qualified regulatory evidence).

**Evidence strength.** Strong for OIDC's identifier/security rules; moderate for documented
integration patterns. The ledger and log make the search traceable, not a deployment
test. R4 did not identify or run ResearchSpace. The local trial establishes OIDC settings
at source level only. R4 has no comparable idle/light-load memory benchmark: Keycloak's
1,250 MB HA sizing, authentik's 2 GB host requirement, and Authelia/Rauthy developer claims
measure different things (R4 S12, S16, S34, S49). Certification applies to the listed
version/profile, not every configuration (R4 S3–S4). The full later privacy judgment was
not verified. M3-8 must prove actor attribution, revocation, recovery and whole-stack RAM
on pinned software before this design is called working.

## R5 · Write-back into the authoritative graph

[Report](r5-authoritative-graph-editing-research.md)

**Principal finding for DMW.** Capture an attributable proposal against an identified
published revision, then validate, review and commit through DMW. Keep additions,
deletions, evidence and context together. A later store diff cannot recover A→B→A edits,
their authors or their reasons (R5 S1–S3, S7, S30; specifications, documentation and
inference). Combine explicit patches with provenance records: neither alone is review.

**Why the old backward direction changes.** ADR-0014/K-8's receipt-graph read misses
ResearchSpace's inserted values in shared `g/data`. The local trial found old values
deleted on Blazegraph but retained on QLever; replaying a release reintroduces them
([RS-4](../researchspace-trial.md#rs-4--how-an-edit-is-stored-key-input-for-k-8)).
This is local runtime evidence. R5 treats that behavior as supplied context, not its own
experiment. An isolated graph or `targetGraphIri` alone would still lack an action log.
ADR-0025 therefore replaces diff-as-import with capture through DMW's proposal API.
Diffing remains a drift alarm, not evidence of authorship.

**Review and publication.** A durable envelope names the publication/base revision,
old/new quads, human and submitting service, source selectors, form and mapping versions,
checks, decisions and resulting release (R5 §4; S2, S7–S10, S13–S14). DMW keeps pending
proposals outside export replacement scope. Compare base, proposed and current state;
resolve and revalidate stale changes before acceptance (R5 §5; S6, S14, S32). A proposal
ID makes retries identifiable. Acknowledgement of capture, acceptance and publication
are separate events (R5 §8; recommendation).

**Fit to DMW.** The correction is a human answer in the library Workflow, with a new
module D result revision. Model changes use module B change sets and existing review
rules. Both appear in Q-124's curator inbox, with send-back, comments and attributable
small fixes. A compact final PROV record must link to the retained, expandable full
change history; squashing must not erase authorship. This is a proposed DMW mapping,
not functionality supplied by ResearchSpace or a patch format.

**Edit scope and generic forms (Q-129).** Generate forms from versioned shapes wherever
the generator supports their paths and constraints. Use ontology metadata for labels
and discovery, not as a complete editing contract. R5's metaphactory form account and
HERITRACE show that automatic forms are feasible; neither proves a turnkey generator in
ResearchSpace v4.1.0 (R5 S23, P7). FCO's factoid, participation, source-span and identity
layers need reusable pattern forms and explicit semantics; a flat property form cannot
decide stated versus inferred content or entity identity. Recommend generic generation
by default for supported data patterns, with visible coverage gaps and a contextual
DMW modelling route. Details and MVP bounds are in ADR-0025 §5.

**Evidence strength.** Strong for patch/provenance semantics and documented revision
preconditions; moderate for application examples, weak for comparative effectiveness.
VocBench stages acceptance, Wikibase records revisions, and ResearchSpace argumentation
records beliefs: these are different guarantees (R5 S14–S15, S22, S30). No controlled
comparison establishes the best integration architecture. Small editor studies report
omissions: VRTI averaged 77% correct edits; HERITRACE reported 78% editing success (R5
P8, P7). VRTI's printed negative “p-values” are unusable, and HERITRACE is a preprint in
this review. ResearchSpace's design paper was abstract-only (R5 P5). The proposal favors
DMW's required review boundary; it does not claim proven error reduction.

## Replacement status lines proposed to the orchestrator

These replace only the `Status` lines. They record recommendations, not Johannes's
acceptance of the ADRs. No change to `open-questions.md` is made here.

- **Q-116:** `Decided in principle 2026-10-20; R5 returned 2026-10-21. ADR-0025
  (proposed) makes the backward unit an attributable proposal with explicit additions
  and deletions against an identified published revision, captured before save and
  passed through DMW's Workflow, checks and curator inbox. A store diff detects drift
  only. M3-7 builds the real ResearchSpace capture path; no detection stand-in (Q-127).`
- **Q-117:** `Decided in principle 2026-10-20; R4 returned 2026-10-21. ADR-0024
  (proposed) recommends Hydra as the OIDC engine with DMW accounts, login and sessions
  retained. Every human edit maps an issuer-qualified, pseudonymous app subject to an
  active DMW account. M3-8 must prove the real login/edit/revocation path and RAM fit;
  provider choice awaits Johannes's acceptance.`
- **Q-121:** `Decided in principle 2026-10-20; R5 returned 2026-10-21. ADR-0025
  (proposed) routes supported instance corrections through knowledge-data revision
  review, and schema, mappings and new modelling needs through modelling change sets.
  Identity changes and competing interpretations need explicit workflows. All changes
  retain evidence and authorship; using a model predicate on an individual is not itself
  a model change. No ResearchSpace write bypasses DMW review.`
- **Q-129:** `Answered in part 2026-10-21; ADR-0025 proposes generic, shape-driven
  forms by default for supported instance patterns, plus reusable FCO pattern forms.
  Every class can have a generated page, but unsupported or ambiguous edits route to
  DMW with context rather than receive an unsafe writable form. MVP 3 verifies real
  FCO/RGO patterns and publishes generation coverage; universal editing is not yet
  demonstrated. This recommendation awaits Johannes's acceptance.`

## Spec reconciliation for the orchestrator

- Accepting ADR-0024 requires updating A's `IdentityProvider` scope and FR-ACCESS-2's
  timing. An incoming identity adapter and an outward OIDC bridge are different ports.
- Accepting ADR-0025 amends ADR-0014/K-8. Module D results are currently records, not
  module B Git items; a shared inbox must retain those distinct review mechanisms.
- M3-14 currently routes a change if its **predicate** is a model term. This would
  route normal FCO/RGO data properties to modelling. Use ADR-0025's semantic classifier
  instead. M3-14 is outside this lane's permitted build-plan changes.
- ADR-0003 requires a merge commit. Q-124 permits compact final provenance, but the
  exact Git squash policy and expandable bundle format still need acceptance. Preserve
  the existing merge semantics until then.
- Q-125 removes the old RG-text-on-PC restriction; it does not itself order production
  ResearchSpace deployment. The dated M3-6/7/8 plan notes retain local reproducibility
  and allow a server deployment with the same identity/proposal boundary.
