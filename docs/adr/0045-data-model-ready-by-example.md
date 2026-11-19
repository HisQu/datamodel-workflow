# ADR-0045: A data model earns readiness for a task through reviewed examples

- Status: taken by the orchestrator on Johannes's delegation of 19 Nov 15:27; he may reverse
- Date: 2026-11-15
- Deciders: Johannes
- Requirements: FR-MODEL-2, FR-MODEL-4, FR-MODEL-8, FR-VERSION-5, NFR-3.

## Context

I-216 — Johannes, 13 Nov 19:58, verbatim:
> Well is that not also a conceptual error, what would be industry leading Deisgn here?

[Issue #216](https://github.com/HisQu/datamodel-workflow/issues/216), including its recovery comment, reports a generated data model that passed its configured checks but admitted no figure. Removing its redundant required provenance shape let the known figure through. This is evidence of one failure, not a measured generation failure rate.
The conceptual error is treating consistency, conformance and an empty query answer as evidence that the intended task works. A declaration check alone would catch the missing property, but declaring that property alone would not prove that a figure can be admitted.

## As built

All references below are at `origin/v2 = 821ea775917dae76053a0097a858da37787fcad8`. Paths prefixed `P/` mean `server/src/dmw/`.

- A1 — The walkthrough generates ontology, shapes, labels and query text, then checks, reviews and merges: `docs/demo/mvp2/README.md:94–108`. `P/content/project/check_requests.py:127–141` requests consistency, unsatisfiable classes, supplied SHACL, questions and test data. Process checks are a separate request when relevant: `P/content/services/change_sets/check_runs.py:77`, `run_checks_at`. These are configured checks, not an extraction-completeness claim.
- A2 — Machine expectations live in `competency_question.expected_result`: Boolean, at least one solution, or exact rows. `example_answer` is prose and is never compared: `P/content/project/item_contents.py:102–141,172–184`. Exact rows may be empty; comparison uses the returned rows: `P/data/checks/competency_questions.py:123–153`. The stored format is `dmw-competency-question/1`: `P/content/project/competency_question_files.py:19`.
- A3 — Projects already hold `few_shot_example` items in `dmw-few-shot-example/1`, with input text, source, output Turtle and optional expected violations: `P/content/project/few_shot_example_files.py:25`; `P/content/project/item_contents.py:222–244`. No expected-violations field means pooled examples. An explicit empty list means an isolated conforming test; a nonempty list means an isolated negative test. A question's `test_data` names one such isolated example: `P/content/project/check_requests.py:284–307`.
- A4 — The annual-report starter has no such examples. Its prepared fallback has two fictional examples; its corpus fixtures are test inputs, not example items: `server/seed/annual-reports/README.md:19–23`. They cover development costs across years and report parts, and research/workforce disclosures. The latter includes 640 million EUR, FY2025: `prepared/few-shot-examples/research-and-workforce-in-the-management-report.json:7` under that seed. Prepared CQ-8 deliberately expects zero disclosures without provenance: `prepared/competency-questions/cq-8.json:2–12`.
- A5 — Instance admission requires local extraction individuals and properties/classes in the bound data model: `P/content/services/change_sets/instance_data.py:248–276`. It runs the terms gate before reasoning and shapes: `112–139`. Evidence anchoring separately refuses missing evidence or an unfound quote: `P/threads/services/output_checks/instance_data_submission.py:48–84`.
- A6 — DMW's knowledge-data graph writer writes `prov:wasDerivedFrom` from each statement record to an evidence target, whose source is a segment: `P/data/knowledge/graphs/instance_assertions.py:198–219`; the predicate comes from `graphs/provenance-mapping.toml:7`. It also writes extraction-to-document/data-model links: `graphs/provenance.py:69–88`. It does not thereby write disclosure-to-segment triples in the submitted domain graph.
- A7 — The starter's domain convention and generation prompt demand that extra disclosure link: `server/seed/annual-reports/items/artifacts/modelling-conventions.md:36`; `items/prompts/propose-disclosure-model.md:36`. This demand and A6 concern different subjects and objects. They are competing evidence representations, not interchangeable copies.
- A8 — The SHACL wrapper reports success from the absence of violations; its pySHACL adapter disables Meta-SHACL: `P/data/checks/shapes.py:43–62`; `P/data/checks/shacl/pyshacl_validation.py:21–31`. The stored report has statuses, summaries and findings, but no focus-count field: `P/content/persistence/check_runs_mongo.py:57–71`. Existing merge rules block inconsistency and introduced SHACL violations, with other findings acknowledged: `docs/components/reviews.md:115–190`.

## Practice checked

These sources support the parts below. They do not establish this whole proposal as an industry standard.

- S1 — C. Maria Keet and Agnieszka Ławrynowicz, *Test-Driven Development of ontologies*, extended version, 2015 ([paper](https://arxiv.org/html/1512.06211v1)). Tests of intended axioms, including tests using individuals, go beyond asking a reasoner whether anything is inconsistent.
- S2 — Alba Fernández-Izquierdo, *Ontology testing based on requirements formalization in collaborative development environments*, 2017 ([paper](https://ceur-ws.org/Vol-1962/paper_8.pdf), §6). Formalised questions become reusable tests tied to requirements. Its evaluation is proposed, not evidence of a proven completeness guarantee.
- S3 — W3C RDF Data Shapes Working Group, *SHACL Test Suite and Implementation Report*, 2017–2019 ([suite](https://w3c.github.io/data-shapes/data-shapes-test-suite/)). Tests pair data and shapes with an expected validation report.
- S4 — W3C, *Shapes Constraint Language (SHACL)*, 2017 ([§2.1.3 and §3.6](https://www.w3.org/TR/2017/REC-shacl-20170720/)); RDFLib, *pySHACL README*, checked 2026 ([documentation](https://github.com/RDFLib/pySHACL)). Conformance does not certify coverage. Shape syntax checking and Meta-SHACL do not establish that domain properties are declared or that a task works.
- S5 — pytest project, *API Reference: empty_parameter_set_mark*, checked 2026 ([reference](https://docs.pytest.org/en/stable/reference/reference.html#confval-empty_parameter_set_mark)). An empty set of test cases is skipped by default; it can instead fail collection. This supports distinguishing no test from a successful test. It does not mean an expected empty answer is invalid.
- S6 — Data Contract Specification project, *Data Contract Workshop*, 2025 revision ([source](https://github.com/datacontract/datacontract-specification/blob/e7a0259a002b5b82ba3bb8a02323cc47a20d374c/workshop.md)). It recommends examples before the data schema and testing the schema against them. Its historical CLI command is not a verified current command; current [Data Contract CLI testing documentation](https://cli.datacontract.com/testing), checked 2026, tests actual data against schema and quality rules.

## Options

1. **Repair the starter prompt and convention only.** Small and directly useful. Another project or LLM can create the same contradiction; green checks still do not establish task success.
2. **Require every shape to fire and every question to return a row before any merge.** Simple to describe. It rejects valid negative questions, makes imported vocabularies need irrelevant examples, and changes merge policy far beyond this failure.
3. **Use existing example items and checks to establish readiness for a stated task.** Chosen. Reuses versioning and review, detects an unusable first example, and keeps content with projects. It needs honest coverage reporting and shared admission checks.
4. **Create a separate acceptance-test item kind and stored readiness certificate.** Could describe richer suites. It duplicates today's examples and expectations, adds stored formats and stale-certificate rules, and is unnecessary for the first useful check.

## Decision

D1 — Readiness is a computed claim about an exact data model version, its pinned imports, and the task/examples selected by the project's Workflow. It is never inferred from an agent turn completing or from the report's overall green status.
D2 — The selected cases must include at least one reviewed positive example. Check its expected graph through the same term and shape admission used for instance data. Rehearse one known statement through normal evidence admission too, using the example's source and quoted input. Existing statement submissions and Run outputs hold this evidence; no new example format is needed.
D3 — Compare exact expected query rows with the admitted rehearsal graph, not just the supplied expected graph. The project supplies the expected values and reviews them against the text before generation. A generated query and generated expectations do not certify each other. The annual-report case must recover the known amount, currency, scale, year/date and source quote; these are that project's content.
D4 — Reuse isolated examples with `expected_violations: []`, negative examples with named expected violations, and questions bound by `test_data`. Test missing required values, wrong quotes and forbidden schema edits through their existing admission owners. A nonempty but irrelevant graph is insufficient.
D5 — Report no exercised focus as **not exercised** in the selected acceptance scope. Count actual evaluations, including shapes reached through other shapes; a shape with no own target can still be exercised. Unknown coverage cannot satisfy readiness. Keep the underlying SHACL conformance meaning intact.
Not built: the positive witness over the admitted graph covers the contract; reach waits for a case that needs it.
D6 — Correct the candidate's blanket rule about zero solutions. A deliberate zero-answer question on a supplied, relevant example may pass. No positive witness means the positive readiness requirement is not exercised. A positive question must recover its declared rows; merely returning something is too weak.
D7 — Check shape syntax and domain term references separately. For instance-admission shapes, resolve classes and property-path terms against the same declared/imported inventory as the admission gate. Recognise standard syntax and datatype terms. Do not demand declarations for every IRI, such as example individuals. No live import fetching during a check.
D8 — DMW owns statement evidence and its validation. A project owns provenance facts about its domain, with declared terms and its own rules. Neither graph supplies missing triples to the other. Fix the starter's duplicate evidence requirement as starter content; do not exempt all provenance properties or weaken evidence admission.
D9 — The 7 Nov boundary applies throughout: DMW supplies the reusable selection, checks, settings and reporting. Projects supply tasks, examples, expected answers, conventions and required checks. Starter examples are starter examples, not gold sets. Project people adopt or revise them through normal review.
D10 — Withhold “ready for this task” until every required case passes and the positive case is exercised. Unrelated imported shapes need not be covered. Show missing examples and failures in existing check/Run views (IM-DATA-MODEL, IM-THREAD). This proposal adds no blanket merge ban and no claim of readiness for all future data.
D11 — A repair changes the reviewed data model version. Recheck the selected cases there and start a new Run, or fork bound to it. A Run pinned to the old version does not acquire the repair.

## Consequences

- Owner/level: module B owns version-bound readiness and the term inventory; module D owns check execution and SHACL coverage. Existing thread-output admission owns quote checks. The web app presents their results. Project content owns the acceptance cases.
- Reuse the current check request, engine, instance admission and review paths. Add no parallel validator, example catalogue or project-specific rule in the server.
- Readiness proves the selected examples work, not extraction accuracy on unseen text or full logical consistency. Projects can expand their cases as they learn.
- Run deterministic cases once per changed set of exact inputs. Reuse the existing bounded check execution and cache. No added paid LLM call is needed to prove that known statements can be admitted. Measure runtime and report size in the first build; no benchmark was run for this draft.
- Old reports stay historical. Their missing coverage cannot become new readiness evidence; rerun. Broaden the existing `not_checked` meaning to include unexercised acceptance cases, with the visible wording above. Readiness checks each required result, not today's “any pass” report aggregation.

## Stored formats: changes for Johannes to accept

1. **Store records and check reports: none.** Reuse existing result statuses, summaries and findings. The broadened meaning of `not_checked` is an explicit behaviour change, not a new field or enum value. Coverage details fit existing findings; machine decisions use typed execution outcomes, never parsed prose.
2. **Competency-question items: none.** Keep `dmw-competency-question/1`, `expected_result` and `test_data`.
3. **Few-shot example items: none.** Keep `dmw-few-shot-example/1`. Admission-ready examples use permitted individual names and a resolvable source. Do not assume the older prepared graphs already meet that contract.
4. **Ontology and shapes items: none.** Check and revise their ordinary content; keep their RDF headers.
5. **Step, Workflow, bindings and artifact formats: none.** Select cases through existing item references and Workflow inputs/settings. Changed definitions and pins get ordinary reviewed versions.
6. **Extraction records, evidence graphs and exports: none.** Reuse their current writers and formats. No stored readiness state, migration or automatic rewrite is proposed. The richer example format described in AB-8 is not required here; A3 is the implemented format at this revision.

## Questions for Johannes

None beyond accepting or rejecting this proposal. Making readiness a universal merge or release block would be a separate policy decision; it is not needed to stop the false readiness claim.

## Build slices

All sizes below are guesses in net source lines, including focused tests; content edits are stated separately. Dependencies are slice numbers. No implementation or tests were run.

1. **Exercise and lint checks** — owner: `server/src/dmw/data/checks/`. Guess: +220–380 lines. Add coverage and shape syntax checks at the existing adapters; preserve negative-query semantics. Depends: accepted D5–D7. Stored format/item format changes: none.
2. **Readiness at one content version** — owner: `server/src/dmw/content/services/change_sets/`, with inventory/request types in `content/project/`. Guess: +180–300 lines. Reuse admission and the engine for selected positive/negative cases, term-reference checks and the required-case verdict. Depends: 1. Stored format/item format changes: none.
3. **Evidence rehearsal** — owner: `server/src/dmw/threads/services/output_checks/` and the existing built-in check-tool caller in `threads/services/tool_turns/`. Guess: +100–180 lines. Reuse quote admission; compare queries on admitted outputs; return the existing report form. Depends: 2. Stored format/item format changes: none.
4. **Show the result** — owner: `frontend/src/features/ontology/checks/` and existing shared check rendering. Guess: +40–90 lines. Show readiness scope, failures and “not exercised” from the server result. Depends: 2–3. Stored format/item format changes: none.
5. **Starter acceptance path** — owner: `server/seed/annual-reports/`, then the project's reviewed content; walkthrough: `docs/demo/mvp2/`. Guess: +30–80 source lines; item/docs edits extra. Add one known-figure case and negative controls, correct the competing evidence convention, and repin the normal Workflow. Depends: 1–4. Stored format/item format changes: none.
The lead verifies the known figure is admitted, the empty witness cannot establish readiness, zero-answer negative tests still pass on relevant data, wrong quotes and undeclared properties fail, and repaired-version Runs use the new version. Use focused fleet checks in the implementation packages, not this helper task.
