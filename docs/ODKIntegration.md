# Optional ODK integration and the CQ/SHACL workflow

Reviewed 2026-09-22. This is a design amendment, not an implemented integration.
The bounded implementation is [Workpackage25](Workpackage25.md). Existing packages
keep their numbers; 25 is a parallel pilot, not a new last step for the whole refactor.

## The workflow in simple English

The **ontology** gives us the concepts and relationships we can use. **Competency
questions (CQs)** state what we want to find out. **SHACL shapes** state what an
acceptable data record must contain and how its parts must fit together.

For example, a CQ could ask “Who requested this indulgence?” A shape could require
each extracted claim to point to its source. These are illustrative requirements;
Johannes still decides the actual questions and rules in both review roles.

1. **State the task.** Write the initial modelling request and select/reference documents
   and a starting datamodel. Existing CQs are optional; an empty catalogue is valid.
2. **Translate intent and design.** DMW proposes plain-language CQs from that request,
   then uses them to develop the ontology, example data and shapes. It generates/refines
   executable queries as the candidate model becomes available. No hand-written CQ,
   SPARQL query or expected answer is required to start.
3. **Check it.** Shapes check the record's structure; CQs check the agreed answers.
   “Unknown” or an empty answer can be correct when the source and expectation say so.
   A valid structure does not establish historical truth; a nonempty answer is not
   necessarily the right answer.
   New questions without reviewed expectations remain unassessed; their observed results
   can guide iteration but are not passing regression tests.
4. **Review the result.** Johannes inspects evidence, answers, failures and any proposed
   changes to the rules, representing both user perspectives. The generator must not
   silently weaken checks or rewrite expected answers to make its own draft pass.
   Follow-ups visibly refine intent, questions and the design under a new draft revision.
   Routine stages do not each require separate confirmation. See [IntentCQWorkflow](IntentCQWorkflow.md).
5. **Accept work and prepare a release deliberately.** Accepting a reviewed result saves
   that result through the acceptance service. It does not automatically publish a new
   datamodel. Publishing checks the final edited sources against the applicable reviewed
   examples and records changed outcomes for review.
6. **Use a fixed release for extraction.** Batch extraction follows its selected release's
   shapes, questions and acceptance policy. It reports failures or proposes later changes;
   it does not silently evolve that release. Export checks use the same CQ meanings on
   the intended store dataset.

The UI shows understandable findings and next actions through Patrick's independently
owned interface. It need not expose ROBOT commands, container settings or internal file
layout. Automated success supplies evidence; historical judgment remains with the reviewer.

## What ODK adds, and who owns it

ODK supports using its toolbox independently of an ODK-generated repository. Our choice
is a pinned toolbox runner at the ontology checking/build boundary, with no repository
re-seeding requirement. [ODK toolbox documentation](https://oboacademy.github.io/obook/tutorial/odk-toolbox/)

| Responsibility | Single owner | Optional contribution |
|---|---|---|
| Generation, threads, review, acceptance | DMW services | None from ODK |
| Fixed source modules and import resolution | Workpackage4 snapshot manifest | Generate ROBOT's local catalog from that manifest; no second import inventory |
| SHACL and CQ meanings/results | Workpackage10 shared checker | Keep pySHACL and one expected-answer comparator |
| OWL profile, logical checks, ontology quality | One ROBOT adapter behind the shared checker | Add structured findings for the selected profile |
| Combined/reasoned file construction | Ontology build boundary in Workpackage12 | Invoke a pinned build recipe on immutable candidate inputs |
| Git tree, branch/tag updates and recovery | Workpackage12 publisher | Consume build evidence; the checker has no publish credentials |
| Extraction release and export | Workpackages20/22 | Reference the approved outputs and receipt; no rebuild during export |

The normal DMW environment, fast tests, annotation workflows, retrieval, personal runners
and frontend do not acquire an ODK dependency. A selected ontology release policy may
require ROBOT checks; in that case a missing tool or timeout blocks that release. Otherwise
the optional section is explicitly `skipped`, never reported as having passed.

## One checking contract

Workpackage10 supplies one application-independent entry point for checking an explicit
manifest. Local ontology contributors, ontology-repository CI and DMW candidate checks
invoke the same versioned code and policy. It imports no app startup, Mongo, credentials
or model runtime. A thin CLI calls those functions; the ROBOT process adapter is one
additional boundary, not a general plugin framework or a new validation service.

The manifest fixes source/module/import bytes, shapes, CQ queries, example datasets and
expected answers. It also fixes inference semantics and the selected check/build profile.
Results distinguish syntax, references, shapes, data conformance, CQ outcomes, OWL profile,
logic and quality rules. Each section reports `passed`, `failed`, `skipped` or `unavailable`
with named findings. An unsupported profile is an explicit unavailable check, not success.

Exploratory CQ execution can succeed while its expected-answer comparison is skipped with
the explicit reason `unreviewed expectation`; its assessment remains unassessed. This can
accompany a reviewable draft, but cannot satisfy a mandatory regression/release check.
The selected release profile requires reviewed expectations for its required tests.
Do not mistake missing expectations for expected empty results or human approval.

For reproducibility compare normalized findings and RDF graph isomorphism under the
declared output/inference profile; ignore execution timings in that comparison. Always
record actual output-byte hashes. Require byte identity only with an explicitly tested
serialization policy, including blank-node and generated-metadata handling.

`closure_sha256` remains the identity of the source datamodel and its contract closure.
Derived check/build identity additionally includes candidate ABox/fixture hashes, expected
answers, inference policy, report rules, tool/container/recipe versions and settings.
The receipt records this input identity plus the exact output-file hashes and check
statuses. A change to any relevant input invalidates the evidence. Candidate source
tree identity and final commit identity are separate: do not create a circular hash by
embedding a final commit's own hash inside itself.

Generated module/combined files live apart from editable sources. The initial consumer
needs reviewed source modules and one explicitly specified combined artifact. Add a
reasoned output only when its consumer and inference meaning are agreed. Never feed
inferred output back into the editable module by overwriting it. These output choices
are meaningful transformations, not just filename changes.
[ODK release artifacts](https://oboacademy.github.io/obook/reference/release-artefacts/)

DMW validates/builds a candidate in an isolated worker and checks its receipt before
publishing. Direct developer PRs run the same command against their exact candidate tree.
The publisher rejects a changed branch head or changed input/output hashes. CI success
alone neither approves domain changes nor creates a release tag. There is one publishing
authority; ODK's automatic release/tag operations are outside this integration.

## Semantic choices that cannot be delegated to defaults

- **Reasoner:** check the actual OWL profile first. ROBOT defaults to ELK, whose scope is
  OWL 2 EL; a successful ELK run is insufficient evidence for unsupported constructs.
  Select and pin a compatible reasoner, and test a known inconsistency and unsatisfiable
  class. [ROBOT reason](https://robot.obolibrary.org/reason),
  [profile checking](https://robot.obolibrary.org/validate-profile)
- **Quality rules:** choose a small humanities-specific report profile and severity policy,
  including multilingual labels and the actual definition predicates. ROBOT's report does
  not inspect the import chain by default; supply the resolved closure and distinguish
  owned-term findings from imported vocabulary issues. Do not impose every OBO convention.
  [ROBOT reports](https://robot.obolibrary.org/report)
- **Imports:** a catalog maps IRIs to files; it does not pin versions. Workpackage4 supplies
  exact local bytes and hashes. No implicit import refresh or network fallback occurs
  during checking/building. Refreshing an external dependency is a separate reviewed
  source change. [ROBOT catalogs](https://robot.obolibrary.org/global#xml-catalogs)
- **CQs:** use explicit ASK truth values or SELECT expected bindings, with declared
  set/multiset/order, literal and blank-node comparison rules. ROBOT `verify` finds
  violations through SELECT results; it does not replace a positive CQ answer comparator.
  [ROBOT verify](https://robot.obolibrary.org/verify)
- **Shapes:** an OWL range may imply a value's type, and OWL cardinality may be satisfied
  without a value being explicitly recorded. Derived SHACL is therefore a reviewable
  suggestion. Agree whether each check examines asserted data or an inference-expanded
  graph; inferred triples must not quietly satisfy a requirement for recorded source
  evidence. [OWL 2 primer](https://www.w3.org/TR/owl2-primer/),
  [SHACL specification](https://www.w3.org/TR/shacl/)

## Fit with the core-first design

Start from the [pinned six-file core set](workpackage1/CoreOntologyBaseline.md).
Resolve its missing module declarations, FCO IRI mismatch and unpinned external imports
through the ontology owner before claiming a reproducible closure. A one-module pilot
still includes that module's required dependencies; it is not a test of all six modules.

The historians' older ontology remains outside the core's automatic imports and generated
few-shot examples. A reusable term enters through an explicit proposal: source IRI and
revision, intended meaning, destination module, example data, supporting CQ, and review.
Record mappings/provenance when adopting or changing it; neither ODK nor a merger decides
that two terms have the same meaning merely because their labels match.

## Workpackage mapping and open decisions

| Friend's original-plan reference | Actual implementation package | Change |
|---|---|---|
| Original WP13 module foundations | Workpackage4, then Workpackage12 | Agree layout/IRIs/import pins before snapshot-dependent work; larger review/publish work stays in 12 |
| Original WP4 ranking | Workpackage7 | Consumes resolved snapshots; no ODK integration in ranking |
| Original WP6/WP7 validation | Workpackage10 and its Workpackage11 consumer | One checker, expected CQ answers, reviewed shape proposals |
| Original WP7/WP13 publishing | Workpackage12 | Separate editable sources, checked build outputs and publisher authority |
| Original WP14/WP15 release/export | Workpackages20/22 | Reuse frozen evidence/artifacts, never duplicate the checker |
| New optional lane | Workpackage25 | One substantive core module, five CQs, reviewed fixtures and one check/build command |

Workpackage13 in this series is frontend/inbox integration, not the draft's module
package. It does not gain an ODK-specific UI requirement.

Open before the pilot runs: module/closure, five CQs and examples selected with Johannes;
agreed shape and inference policy; supported OWL profile/reasoner; reviewed quality rules;
exact tool image/version; and the combined output's consuming use case. These are bounded
pilot inputs. No tool installation, runtime implementation, upstream ontology edit or
CI/publication change is performed by this planning amendment.
