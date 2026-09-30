# Refactor completion

This is the current status page. The [overall plan](refactor_plan.md) defines intent,
the workpackages define contracts, and [architecture alignment](ArchitectureAlignment.md)
defines ownership. Dated receipts remain in the [archive](archive/RefactorCompletionEvidence-2026-09-29.md).
The [independent review](ReviewFeedback-2026-09-30.md) is preserved unchanged.

DMW lets researchers build and revise a datamodel alongside their sources, then use
the reviewed model for extraction and integration. Annotation, questions, modelling,
checks and review are reusable workflow steps. Reusing a result preserves its origin;
it does not approve that result.

## Delivery path

| Delivery | Researcher outcome | State |
| --- | --- | --- |
| D1 | Generate, correct and review in private threads | Scripted end-to-end proof and feedback regression checks pass; real-result review remains. |
| D2 | Compose workflows, prompts, materials and reusable results | Shared recipe, prompt and reuse paths are implemented, including independent plans and complete private annotation collections; frozen prompt inputs and replay are verified. Scientific NER/OPA parity and remaining adoption capabilities need review. |
| D3 | Import, correct and integrate a corpus | Revision/import contracts exist; semantic mapping and an external-corpus trial remain. |
| D4 | Publish a reviewed model, batch-extract and export checked data | Publication/extraction paths and recorded provenance exist; reviewed release/export acceptance remains. |
| D5 | Connect personal API keys and local providers | API/Claude paths exist; deployed-site/local-provider acceptance and remaining installers need completion. |
| D6 | Verify generalisation and retire replaced code | Old NER/OPA/haiu execution dependencies are removed; second-project proof and real quality/cost comparisons remain. |
| D7 | Use a visual pipeline laboratory notebook | Dedicated Pipelines tab, shared recipe workspace and XYFlow overview are implemented. Full drag/wire graph authoring, execution/batch actions from the tab, frozen historical graph display and broad filters remain open. |

## Current review cleanup

No new narrow workflow variants are being added. These fixes belong to the existing
deliveries, chiefly D2/D4/D6; they do not create another workpackage series.

- [x] **Q7/Q11:** automatic strict application/script checking; typed retained backend modules; ontology routes split without losing endpoints.
- [x] **Q3:** thread API contracts generated from FastAPI; frontend lint and contract-drift checks in CI. The earlier frontend already had CRA ESLint configuration.
- [x] **Q8/Q9/Q10:** recipe text owns correction, finish, interpretation and schema instructions; code supplies selected facts and enforces output/access contracts. GTA owns provider capabilities; shared run limits distinguish workflow policy from engine capacity.
- [x] **P1/P4/Q4:** new attempts freeze resolved steps, formatted static inputs and prompt components, bound to the exact input and checkpoint. Extraction records its initial message bytes. Shared blocks are pinned by source/hash; one authoring format and a read-only history codec preserve earlier evidence.
- [x] **P5:** CQ and saved-stage reuse share verification. Public accepted examples retain their different visibility and eligibility rules.
- [x] **Q1/Q2:** typed stored envelopes, explicit public response fields and classified errors pass privacy, corruption and worker/review regression checks. Unexpected failures are sanitized server errors.
- [x] **P2/P3:** common symbolic provenance covers modelling, annotation, extraction, CQ decisions, source corrections and imports. Frozen recipes are plans; unknown historical actors/times stay unknown.
- [x] **Q5/Q6:** the reported input, snapshot, prompt, reuse, execution, import and publication hotspots are below the complexity threshold; shared scope and limits rules have one owner.
- [x] **Q6:** the ratchet checks router assembly and each endpoint separately; inline `noqa` cannot bypass it. Six reviewed catch allowances cover process, queue and HTTP failure boundaries, with no complexity/branch/statement allowances.
- [x] **Q12:** all exception-regex assertions are replaced by codes, typed findings or state/identity checks. Positive controls reject unconditional-failure mutations; unused auth fakes are deleted.
- [x] **Q13/S4:** one current status page and an ordered review guide with receipts and line accounting in [PR183](https://github.com/HisQu/datamodel-workflow/pull/183).
- [x] **P1/S1 tooling:** evaluation verifies the recorded workflow identity and frozen steps, including the source pin, rather than parsing the current recipe.

Latest software checks pass: 1,383 offline tests, 28 focused disposable-Mongo tests
and 431 frontend tests. The Mongo cohort covers independent plan correction/reuse,
complete private annotation reuse and existing saved-result/modelling paths.
The earlier complete Mongo run at `f02902c` passed 317 tests; the unchanged
Fuseki/SHACL and local-client slices retain their two- and 19-test receipts. Strict
Windows/Linux types cover all 263 application/script files; lint, the ratchet,
API schema drift and frontend build pass. The shared Windows handle race is
reproduced and repaired without serialising validation work. The maintained app
uses exact Git pins for prompt defaults; local refresh/read and code/CI receipts
are recorded in PR183. CI passed at `f02902c`; subsequent GitHub jobs could not
start because of the account billing/spending limit. Local checks are not presented
as a successful cloud run. These checks do not establish scientific
acceptance, and the interface still needs human review.

Independent plans use the existing result, review and correction contracts; they
cannot authorize extraction or publication. A private annotation stage is reusable
only as its complete ordered source collection, bound to the original completion
event and hash. Saved-result lookup rechecks exact sources, snapshot and current
access. Listing uses already-audited projections; it does not repeat provider calls
or evidence discovery. These capabilities belong to D2, not separate executors.

Patrick's [merge viewer #185](https://github.com/HisQu/datamodel-workflow/pull/185)
and [Core workflow #184](https://github.com/HisQu/datamodel-workflow/pull/184) are
merged into `dev`, in that order. The combined changes pass 104 targeted backend
tests, six frontend tests and TypeScript checking. Review fixes protect in-flight
edits, publish the module set in one commit and preserve competing release tags.
This refactor branch still needs integration with that new `dev` baseline: the
merge inventory has 25 conflicting paths. Map publication, labels and viewer
contracts to the current module owners, then rerun the refactor's gates.

Old completed history remains readable. Older modelling/extraction attempts without
the frozen prompt facts need a fresh prepare. Saved personal recipes using the retired
`interpretation_policy` need an explicit upgrade from the new default; existing
facts and history are not silently rewritten.

**Retained test choices (Q7/Q12):** tests are linted and behavior-checked, not all
strictly typed. The evaluation-baseline checklist still tests diagnostic strings;
replacing them with generic rejection would lose the reason being checked. I/O and
concurrency tests retain patches where they establish a real boundary or race.
Patch counts have grown with coverage; reducing that number alone is not an
acceptance gate. This is not a claim of zero maintenance debt.

## Human and external review

1. **Scientific quality (S1):** review approximately ten real RG results, expected CQ
   answers and SHACL requirements; compare full/ranked context quality and tokens.
   Structural tests cannot approve historical meaning.
2. **Ontology mapping (P2):** agree the public provenance namespace and FCO
   extraction/provenance terms with the ontology owner. The implementation currently
   uses PROV-O and stable URN identifiers; that is not an approved public mapping.
3. **Dependencies (S3):** maintainers review the GTA, Embedding and MongoDBAPI PRs
   before release depends on their default branches. Development uses exact tested pins.
4. **Interface (S6):** Johannes and Patrick review the integrated surfaces. Original
   dialog functionality remains the minimum capability contract.
5. **Release infrastructure:** provide a dedicated read-only original-Mongo account
   and accepted RDF-store/provider deployment settings before release.

These decisions do not block independent cleanup. Finish this review slice, exercise
the whole research/review/extraction path, close D2–D6 against their existing contracts,
then co-design D7. Do not close a delivery from test counts alone.

<a id="d4--release-extract-in-batches-and-export"></a>
Earlier D4 details: [release, extraction and export evidence](archive/RefactorCompletionEvidence-2026-09-29.md#d4--release-extract-in-batches-and-export).

<a id="d6--complete-generalisation-and-legacy-cutover"></a>
Earlier D6 details: [generalisation and legacy-cutover evidence](archive/RefactorCompletionEvidence-2026-09-29.md#d6--complete-generalisation-and-legacy-cutover).
