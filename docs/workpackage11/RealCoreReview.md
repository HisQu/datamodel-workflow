# Real Core modelling review and continuation

2026-09-24, `refactor/datamodel-workflow`, existing PR183. This records a live
engineering exercise, not historian acceptance or completed WP11/12 delivery.
The [WP26–29 handoff](../Workpackage26-29-Continuation.md) preserves the surrounding
contracts; continue here before adding another import or pipeline mechanism.

## What to inspect

Open the [saved local conversation](http://127.0.0.1:3012/app?view=threads&thread=thread_core_rg_mainpath_20260924).
It uses actual RG record `10100081`, not an invented fixture. The initial request
asks for explicitly named people and relationships, and at most two proposed CQs.
The model proposes questions about named people and evidence for a relationship.
Neither their historical interpretation nor their expected answers is approved.

The first model response copied its JSON Schema instead of filling it. DMW retained
that failed response and the valid plan. A saved correction then produced a parsed
model, example data, proposed SHACL shapes and two queries in the same thread.
Its report is still invalid: the conversation is at **Needs input**, with no
review/publish action. The old draft, correction and second draft remain available.

Johannes can review whether the questions fit the research request and how the
model handles abbreviations, source meaning and uncertainty. In particular, its
description of the first subentry as just a citation is an unreviewed model claim.
The second query also uses shared-fragment/string-absence tests rather than a
reviewed definition of a historical relationship. A query returning rows, or no
rows, would not establish that interpretation. Do not approve expected answers
from these generated examples alone.

## Exact run boundary

| Input | Frozen selection |
| --- | --- |
| Source | RG `10100081`, revision/text SHA-256 `6d75067d997a93fce3103359673780a23fe908cb8ba356cdfb2fbc3b044dab63` |
| Ontology | Daniel's six Core modules at `HisQu/Ontology-Development@ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4`, plus nine pinned external modules |
| Closure | `23efb5579913fc4712aeee4cca3574b67bde5a1ce25ea7168c13be7d3c47b7b3` |
| Prompt | `rg_modelling_v1.yaml` at `35454141b422431d34b2064ed60455729eba7243`; prompt hash `1ead1e2d936b75655ec0bbdbe7dd89b8615c6df671180627c2b1554802b0afb1` |
| Provider/model | KISSKI / `qwen3-30b-a3b-instruct-2507` |
| Writable proposal destinations | `src/ontology/rgo_core.ttl` and provisional new `src/shapes/rgo_core.shacl.ttl`; no files published |

Each of the two attempts allowed two stage completions, no feedback loop, no
request tools, a 6,144 output-token cap per call and a 60,000 estimated-token run
budget. GTA's bounded transport retry policy is separate from completion counts.
Four responses were retained: **28,678 input and 7,674 output tokens** reported in
total. Monetary cost is unknown. Ordinary local limits were restored afterward;
the explicit draft shape destination remains configured. Choosing that destination
does not approve shape semantics or activate publication.

## Findings and ownership

Implementation stays in the existing [canonical prompt](../../src/datamodel_workflow/generation/prompt_sets/rg_modelling_v1.yaml),
[evidence validator](../../src/datamodel_workflow/generation/stages/modelling.py),
[shared RDF term contract](../../src/datamodel_workflow/validation/models.py),
[CQ comparator](../../src/datamodel_workflow/validation/cq.py) and
[vocabulary checker](../../src/datamodel_workflow/validation/rdf.py).

- **Prompt clarity (WP11):** clarify in the existing canonical YAML that the schema
  specifies a populated proposal, and that Turtle/SPARQL belong in its fields.
  Keep strict parsing. Both recorded attempts used the old pinned prompt; the
  clarification applies to future attempts after selecting its new commit.
- **RDF term equality (WP10/11):** three evidence failures compare explicit
  `xsd:string` claims with bare Turtle strings. Those are the same RDF 1.1 term.
  Comparison is now fixed once for evidence and reviewed CQ rows, preserving original
  stored terms, other datatypes/languages and exact lexical text. See
  [RDF 1.1 literal rules](https://www.w3.org/TR/rdf11-concepts/#section-Graph-Literal).
- **Model errors (WP11):** five quoted spans omit the source's final period.
  The proposal also uses 12 undeclared terms: `fco:hasContent`, `hasEndOffset`,
  `hasMention`, `hasStartOffset`, and `rgo:CurialUnitOfTransmission`, `PetitionerVita`,
  `PetitionerVitaHead`, `Regesta`, `belongsToVita`, `hasLocationInArchive`, `hasRegesta`,
  `hasVitaHead`. These remain failures; fixing string equivalence cannot approve them.
- **Inherited vocabulary gate (WP4/Core + WP10):** all candidate TBox module hashes
  equal the base hashes, yet the unchanged closure already has **23 unresolved
  vocabulary references**. Correcting only the generated proposal cannot clear
  that strict gate. Resolve them through pinned declarations/imports or a separately
  justified shared validation policy; do not add model-specific exceptions,
  invented declarations, network lookups during checking or silent exemptions.

The inherited references are `dcterms:description`, `bibo:status`,
`http://purl.org/orb/1.0/Acknowledgements`, `doap:repository`, SWRL's `argument1`,
`argument2`, `arguments`, `body`, `builtin`, `classPredicate`, `head`,
`propertyPredicate`, SKOS's `altLabel`, `closeMatch`, `definition`, `editorialNote`,
`exactMatch`, `example`, `scopeNote`, `time:TRS`, ActivityStreams `OrderedCollection`,
`foaf:name` and `https://hisqu.de/rgo#Benefice`. This is a project vocabulary-policy
failure, not a claim that using an undeclared RDF predicate makes Turtle invalid.
An ontology owner must resolve what `rgo:Benefice` should denote; external vocabulary
coverage needs explicit reproducible imports or a reviewed vocabulary policy.

This breakdown was computed read-only from the frozen attempt: union `base.modules`,
call the existing `validation.rdf.vocabulary_result` with empty example data/shapes,
then compare with the candidate report. No new checker input, baseline store or
parallel diagnostic engine was added just to classify this one report.

## Verification and next slice

The live API exercised preparation, durable queue/worker, provider execution,
strict validation, saved correction and unchanged earlier audit items. Desktop and
390-pixel browser checks confirmed reload persistence, unavailable approval for the
invalid draft, no document overflow, no JavaScript errors and no write/model calls
while browsing. Private local evidence is under `.local/wp11-mainpath/`; credentials
and full source/provider transcripts are not committed.

After the fix, **781 offline backend tests pass**, including all four bare/typed
string combinations, reverse CQ comparison and unchanged span/datatype failures.
All nine focused disposable-Mongo modelling/continuation tests also pass.
Targeted Ruff and strict typing pass; relative documentation links resolve.
An offline recheck of the exact saved proposal removes the three false string
mismatches and retains all five bad-span failures. No additional provider call or
audit rewrite was made: the saved UI report still records the original checker
result. New checks identify `wp10-checker-6`; older evidence retains its version.

Next, resolve the inherited Core vocabulary gate, then obtain a technically valid
real two-source correction example
for historian review. WP11's held-out quality comparison remains open. WP12 then
needs reviewed shape requirements, independently reviewed CQ expectations and a
disposable staging publication rehearsal. Follow with WP20's immutable extraction
candidate and WP21's single-document draft pilot on the same queue/executor/checker.
Do not add extraction batches or another evidence store before that contract works.

No remote ontology publication, original-Mongo mutation, personal-prompt write,
automatic CQ approval or historian approval occurred in this exercise.

Johannes is reviewing the vocabulary issue separately. Independent engineering
continues through [WP16's second-project/source-refresh proof](../workpackage16/Implementation.md)
and [WP21/WP28's combined-data checker](../workpackage21/Implementation.md), using
synthetic fixtures and the existing worker/checker. Invalid model drafts now
expose the existing **Request changes** action; this does not approve or rewrite
the saved Core draft or its original report. The real release gates above remain.

## Interpretation correction before upstream changes (2026-09-24)

The recorded failure is historical evidence from a Git-only closure. Of the 23
baseline terms flagged, 22 were external vocabulary references absent from its
15 files; this did not establish that those terms lack public definitions. In
particular, SKOS defines `definition` and `editorialNote`. The remaining owned
`rgo#Benefice` reference appears to differ from the declared `ontology#Benefice`;
recheck against the corrected resolver before proposing a minimal source edit.
Generated undeclared FCO/RGO names are model-output defects, not requests to invent
matching Core declarations. Ontology examples must not satisfy corpus CQs.
See the WP4/WP10 amendments. Preserve this original receipt and produce new checks
under a new closure/checker identity rather than relabelling previous evidence.

## Reduced review draft after linked-vocabulary resolution (2026-09-25)

The inherited vocabulary gap has now been resolved through the shared linked-data
resolver and the one-line owned reference correction on `coreApplied`. The frozen
run above remains unchanged. A new, **offline and unaccepted** review draft for the
same source is under the ignored `.local/wp11-correction/` directory:
`candidate.json`, `validation.json` and `REVIEW.md`. It uses closure
`ef0720b4b9423353daf80e35721469b1abc845198d61baee09e544cd7937d0b8`.

The draft records two explicit name mentions and their exact source passages,
without claiming canonical person identities or a relationship. It removes the
12 generated undeclared names, uses declared provenance terms and corrects the
quoted spans. No new TBox declarations, shape requirements or historical
interpretations were invented to make the checker pass.

The existing checker reports zero technical issues for its 13 triples and one
document-scoped query. The query produces two rows; independently reviewed expected
answers, SHACL requirements, catalogue review, evidence coverage and reasoning are
still unassessed or skipped. This is material for review, not a validated release
or a replacement for the saved UI attempt. No model call, acceptance, publication
or source/database change was made.

Johannes still needs to decide what the abbreviation `v.` means in this record,
how to interpret the middle entry, and whether any relationship is actually
asserted. Those decisions determine the CQs and data requirements; they cannot be
inferred from a technically successful query. The two-source quality comparison
and staging publication rehearsal remain open.
