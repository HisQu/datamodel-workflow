# RG campaign audit, 2026-10-20

Docs only. This audit proposes changes. It changes no executable code, seed, or content repository.

The campaign demonstrated annotate → human review → model on four real entries from four volumes. It produced useful general extensions, not a copy of the historians' taxonomy. It is not yet a reproducible library deliverable. Its process governance and several checks are incomplete. The most urgent remaining security issue is already acknowledged in RGC-1.

## Scope and evidence

I read the design, the campaign findings, the saved review exchanges, the four requested code commits, and the campaign content through Git. The app and its database were not started or read. Other agents' working changes were left alone.

Content citations below use these prefixes. A suffix gives the repository-relative path and line. All `C/` citations are at the same immutable commit unless another commit is specified.

- `C/`: `.local/rgcamp/data/content-repositories/01a15888-b3a3-7388-8a8c-ce93a1eb5169.git`, commit `2b8326c` (the audited project main).
- `D/`: `.local/rgcamp/data/content-repositories/01a15888-91db-71df-b609-aee93d0961fc.git`, commit `de5d01c` (the reviewed corpus).
- Ordinary paths are relative to `v2/`. Code findings name the introducing commit. Line numbers refer to that version where stated.

The authority is `AGENTS.md:5`, `AGENTS.md:14`, `docs/requirements.md:62`, `docs/components/process-governance.md:186`, and `docs/adr/0021-the-process-library-is-a-governed-data-model.md:43`. The accepted ADR supersedes the older copy-based sharing proposal in `docs/components/skills.md:76`. I did not treat that older proposal as permission to copy generic items.

## Findings by severity

### A1 — High: the default Codex profile still exposes ungoverned MCP servers

Commit `8954cb40` usefully disables built-in escape routes. It does not isolate the user's MCP configuration. The campaign confirms that codex-acp merges those servers back, and that telling the agent to use DMW tools was the workaround. The shipped local template still selects `profile = "user"` for Codex. This is a permission boundary, not a skill problem. Evidence: `docs/demo/rg/campaign.md:137`; `docs/components/connector.md:571`; `scripts/templates/connector.local.toml:23`; `connector/src/routes/acp/codexSessionConfig.ts:25`.

Use the existing dedicated profile for governed sessions. Test the effective tool inventory through the adapter, with a fictional extra MCP server in a test home. The present tests compare a constructed configuration object; they do not prove that the adapter removes a tool. Evidence at `8954cb40`: `connector/test/routes/codexSessionConfig.test.ts:7`, `connector/test/routes/codexSessionConfig.test.ts:25`.

This is a remaining gap, not evidence that the new feature switches failed. No secret or personal configuration was inspected during this audit.

### A2 — High: a fresh installation cannot reproduce the campaign result

The six exported runs are deliberately outside the seed's loaded folder. They depend on generic versions that have not reached the library. Authoring runs were not exported. The rename, reviewed annotation sets, and starter set need separate replay. The README gives an honest recovery plan, but it is not a complete executable package. Evidence: `server/seed/rg/rg-derived/saved-runs-after-library/README.md:8`, `:29`, `:40`; `docs/demo/rg/campaign.md:107`.

The content repository still holds the reusable prompts, skills, tools, steps, and Workflows inside RG. For example, the modelling step binds Corpus description by RG item ID, not a role. The matcher similarly binds the RG reference settings and term properties. These are useful generic items awaiting promotion, not justified RG forks. Evidence: `C/steps/e7/01a15806-d722-75c5-a78e-28b5c3d2a8e7.json:63`; `C/steps/f3/01a158e5-0777-7672-b51f-9bf8131510f3.json:23`; `docs/components/process-governance.md:269`, `:296`.

Complete the library closure and role bindings, then replay on a fresh fictional installation. Preserve authoring histories without replaying generic items into RG. This is required by the campaign's reusable-output and everything-recorded criteria. It does not invalidate the four demonstrated runs.

### A3 — Medium: the merged process content fails the governance rules it teaches

I derived the process graph from the actual Git item files with the current exporter. I ran the shipped process shapes directly in memory. I supplied one fictional curator for every kind, since Git content cannot establish real curator assignments. Result: 22 PS-1 description findings, four additional PS-1 sentence findings, and seven PS-6 orphan warnings. This was a static replay, not a recorded app check.

Prompts and Markdown artifacts have no description header. JSON artifacts often put a description inside their payload, which does not become `schema:description`. Two Workflow descriptions are 277 and 270 characters. The convention's fallback to an opening sentence therefore contradicts the exporter and PS-1. Evidence: `C/artifacts/dd/01a158a5-a008-7435-93ec-bfd724a218dd.md:49`; `C/prompts/9c/01a15988-8571-7757-a5d5-d75fe150439c.md:1`; `C/workflows/08/01a15806-d722-75c5-a78e-28bd1345ea08.json:3`; `C/workflows/5a/01a15806-d722-75c5-a78e-28ba8305c95a.json:3`; `server/src/dmw/content/process/graph/item_triples.py:150`, `:198`.

The project tree contains no process shapes or process questions. Its sole shapes item is a model check. The normal check request only includes process checks present in the content. Thus successful model checks do not show PS compliance. Evidence: `C/shapes/f7/01a1598c-b66d-75ad-b410-1e7945d42ef7.ttl:1`; `server/src/dmw/content/project/check_requests.py:76`; `docs/components/process-governance.md:186`.

PS audit coverage:

| Rule | Result and limit |
|---|---|
| PS-1 | Fails as above. Put descriptions in the item header or top-level definition. |
| PS-2 | No finding in the static replay. The unused human decision in A7 is outside the shipped unused-tool-output check. |
| PS-3 | The starter example blobs resolve; current definition consumers pin current local definitions. This is not a fresh-install closure test. |
| PS-4 / PS-11 | Promotion would fail the role-only requirement until RG item-ID bindings are replaced. They are project items today, so calling them existing library violations would be inaccurate. |
| PS-5 | The two names starting “Modelling mode:” and “Extraction mode:” are not verb phrases. The generic modelling prompt also names RG. |
| PS-6 | Seven warnings: coverage tool, taxonomy artifact, starter set, and four saved annotation artifacts. Some are deliberate reference material. Define reachability for those uses instead of ignoring all orphans. |
| PS-7 / PS-8 | No lifecycle finding in the replay. It does not establish a deliberate activation/deprecation review. |
| PS-9 | All five tools declare runtimes and limits. Both Python tools pin dependencies or declare none, with `exclude-newer`. No fixture-test declarations were found. |
| PS-10 | No exact-copy finding in the project replay. It cannot rule out remapped copies in other projects. |
| PS-12 | Not verifiable from these Git files. The replay's curator assignments were fictional. The campaign records a second tool reviewer and owner consent (`docs/demo/rg/campaign.md:167`). |

### A4 — Medium: generic guidance still depends on RG and on missing API features

The generic “Propose the model change” prompt explicitly names “Modelling conventions for the RG”. The `ontology-lookup` skill bundles that RG artifact by ID. Most prompt wording is now neutral, but this dependency prevents unchanged reuse. The source comments in three tools also name legacy RG paths. Those are provenance comments, not runtime corpus logic; still, the generic-text convention needs an explicit exception or different storage for them. Evidence: `C/prompts/e9/01a15806-d722-75c5-a78e-28aded45cfe9.md:37`; `C/skills/2b/01a15806-d722-75c5-a78e-28c4184a6f2b.md:5`; `C/tools/bf/01a15806-d722-75c5-a78e-28c0aa64b7bf.mjs:41`.

The skill, conventions, and modelling prompt repeatedly require a change-set description, although the API has no such field. Evidence was moved into `skos:example`, mixing register quotations with English entry keys and review evidence. The formats reference still says “change a copy”, directly opposing reuse-first. Evidence: `C/skills/f4/01a15806-d722-75c5-a78e-28c3d76da4f4.md:32`; `C/artifacts/30/01a15806-d722-75c5-a78e-28c59ae9f530.md:9`; `docs/demo/rg/campaign.md:154`; `C/ontology-modules/05/01a15806-d722-75c5-a78e-28cbd3a18305.ttl:23`.

Keep corpus description, label list, abbreviations, term properties, taxonomy settings, and RG ontology conventions in RG. Promote the authoring skill, format reference, general process conventions, computation tools, and reusable Workflows. Supply ontology conventions to the generic lookup skill through project configuration. Do not copy the skill per corpus.

### A5 — Medium: thirteen node shapes do not mean coverage of C1–C13

The merged file has 13 node shapes. It omits Fragment (C2), State (C9), and ActorRole (C11), and adds Dispensation, Petition, and ProvisionMandate. C2 and C11 were optional diagnostics, so omission alone is not a defect. C9's present-value check is required by the brief. C12 also omits the variant-name datatype warning. Evidence: `docs/research/rg-shapes-brief.md:159`, `:166`, `:168`, `:169`; `C/shapes/f7/01a1598c-b66d-75ad-b410-1e7945d42ef7.ttl:76`, `:247`, `:275`.

The three added subclass participation minima repeat Event's minimum. The file even says duplicate warnings are expected. They test no new invariant and increase warning noise. Remove them unless a distinct constraint is intended. Evidence: `C/shapes/f7/01a1598c-b66d-75ad-b410-1e7945d42ef7.ttl:226`, `:233`, `:240`, `:254`.

Many class checks are tautological for resource objects after range inference. This is explicitly disclosed in the shapes and anticipated by the brief. Preserve that disclosure. A literal counterexample can exercise `sh:class` without proving that a wrongly typed historical resource is rejected. Keep asserted-graph diagnostics separate from inferred validation. Evidence: `C/shapes/f7/01a1598c-b66d-75ad-b410-1e7945d42ef7.ttl:20`; `docs/research/rg-shapes-brief.md:192`.

The ontology convention incorrectly says shapes run without inference. The shapes header selects OWL 2 RL. Correct the convention, while retaining explicit typing as an authoring rule. Evidence: `C/artifacts/ba/01a15806-d722-75c5-a78e-28c8d9a4f8ba.md:27`; `C/shapes/f7/01a1598c-b66d-75ad-b410-1e7945d42ef7.ttl:4`.

### A6 — Medium: the starter pins resolve, but two model pins disagree with their examples

All four starter example blobs resolve. Their source fields also pin document versions. The volumes are 3, 5, 7, and 9, with different legal situations. This satisfies the campaign's basic diversity requirement. It is not a gold set.

However, after the curator rename the starter set pins the updated examples while retaining the old `review_merged_content_version` values. Those model commits do not declare `RenewedProvision` or `ProvisionSiNeutri`; they declare the old names. The initial `content_version` is also an assembly version before those corrections. The notes acknowledge the rename but do not make the model/example pair consistent. Evidence: `C/artifacts/aa/01a15930-b46f-7598-9c3c-80bea99ea2aa.json:5`; its entries for keys `10700441` and `10905046`; content commit `36a99aa`.

Keep the original review version as historical provenance. Add an exact compatible model version for each example and validate the pair mechanically. The set also lacks head-only and cross-reference cases. Add those as evolving examples before claiming broad extraction coverage, without demanding a fixed gold standard. Evidence: `docs/sources/johannes-intent-2026-10-20.md:392`; `docs/research/rg-shapes-brief.md:161`.

### A7 — Medium: a review choice is decorative, and the old example is still executable data

“Revise them first” has no effect on the sequence. The next check always uses the original draft. Neither the choice nor its comment is consumed. RGC-21 records the manual workaround. This is misleading interaction, not an agent obedience problem. Evidence: `C/steps/ac/01a15806-d722-75c5-a78e-28b0f1c030ac.json:14`; `C/workflows/39/01a15806-d722-75c5-a78e-28bcd4532639.json:33`; `docs/demo/rg/campaign.md:157`.

The old RG 1 377 example remains in the normal example pool with `source: null`, tag `modelling`, and the undeclared `rg:hasDate` placeholder. Excluding it from the starter artifact does not exclude it from checks: the check builder loads every few-shot example. Evidence: `C/few-shot-examples/84/01a15806-d722-75c5-a78e-28d02b543784.json:1`; `server/src/dmw/content/project/check_requests.py:122`; `C/artifacts/aa/01a15930-b46f-7598-9c3c-80bea99ea2aa.json:5`.

The temporary fictional shapes examples were removed before merge: commits `10c7111`, `e5f65e6`, and `aa42ab6` prove the cleanup. But the shapes prompt still permits “retained conforming examples” after counterexamples are removed. That leaves a route for another fictional baseline to enter the real pool. Evidence: `C/prompts/9c/01a15988-8571-7757-a5d5-d75fe150439c.md:25`.

### A8 — Medium: general competency questions still have brittle or incomplete tests

All six current questions have SPARQL. None asks about a named person or fixes an entry in its query. The sent-back person-specific questions were corrected. Evidence: `C/competency-questions/2c/01a15914-ff9f-767a-9573-ea8f8976952c.json:9`; `server/seed/rg/rg-derived/saved-runs-after-library/03-modelling-rg3-10300058.json:10843`.

Two general SELECT questions nevertheless freeze their complete expected rows to current individuals. Adding another valid petition or qualification can fail them. That is appropriate for a scoped regression fixture, not for a growing model-wide competence check. Evidence: `C/competency-questions/e2/01a158f0-2f76-7784-a947-d46c3eccb8e2.json:3`; `C/competency-questions/e0/01a15917-81ad-7228-ba0e-48a3e54141e0.json:3`.

Other ASK questions show that one qualifying pattern exists, not that all relevant notices preserve evidence. The vacancy query additionally requires specific lexical strings. Label it a representative-case test or replace that condition with model semantics. The dating SELECT does not prove that its Factoid covers just one notice; its answer correctly admits that precondition. Evidence: `C/competency-questions/8a/01a1591f-6210-7059-a644-888df8cd248a.json:11`; `C/competency-questions/2c/01a15914-ff9f-767a-9573-ea8f8976952c.json:2`.

### A9 — Medium: core limitations leave important semantic links in prose

The new classes are recurring kinds, with second-entry evidence in `skos:example`. The final classes are beside Event and State, not entry-specific properties. I found no final `sourceDate`, `Matter` suffix, or imported taxonomy module. The curator's module and naming corrections worked. Evidence: `C/ontology-modules/05/01a15806-d722-75c5-a78e-28cbd3a18305.ttl:19`; `server/seed/rg/rg-derived/saved-runs-after-library/04-modelling-rg5-10500240.json:8693`; `06-modelling-rg9-10905046.json:9267` in that same folder.

The existing Event-only domain of `hasParticipation` still prevents a clean State-to-person chain. Examples intentionally leave those associations in comments. Qualification and entitlement nodes can be found, but their holder cannot be queried from those comments. This is a known inherited core issue, not a reason to invent a local bypass. Evidence: `C/ontology-modules/84/01a15806-d722-75c5-a78e-28ca80ecc384.ttl:117`; `C/few-shot-examples/49/01a1592a-fc14-7183-8c77-ae3544061e49.json:1`; `docs/research/rg-shapes-brief.md:166`.

`ProspectiveVacancy` subclasses `Vacancy`, whose definition describes actual absence of an incumbent. The vacancy question filters the prospective subtype out again. This is a semantic review point: choose whether Vacancy is temporally neutral, or model prospective claims with explicit temporal/modality context. A lexical trigger alone cannot settle it. Evidence: `C/ontology-modules/05/01a15806-d722-75c5-a78e-28cbd3a18305.ttl:150`, `:199`; `C/competency-questions/8a/01a1591f-6210-7059-a644-888df8cd248a.json:11`.

Do not require a separate specialist module merely because these classes concern benefices. Johannes explicitly allowed extensions of the general core. A future split should follow independent questions, authority, or curation, as the convention says. Evidence: `docs/sources/johannes-intent-2026-10-20.md:313`; `C/artifacts/ba/01a15806-d722-75c5-a78e-28c8d9a4f8ba.md:52`.

### A10 — Medium: coverage is not runnable corpus-wide and can pass vacuously

RGC-27 confirms no Workflow can supply the whole corpus. A direct in-memory probe of the final tool returned `passed` with “0 of 0 trigger phrases occur in 0 text units.” Its trigger-role validator accepts an empty list. An empty corpus, missing triggers, and genuine complete coverage need different results. Evidence: `docs/demo/rg/campaign.md:163`; `C/tools/bf/01a15806-d722-75c5-a78e-28c0aa64b7bf.mjs:56`, `:75`, `:101`.

The punctuation boundary also misses `vac.` inside square brackets or immediately after a comma. Both were reproduced without reading corpus text. The renderer and coverage checker use different matching rules, so a guideline example need not pass coverage. Keep scope metadata and exact source versions in a future corpus-wide report.

### A11 — Medium: the guideline renderer can manufacture an annotation span

Its snippet search is a case-insensitive substring match. With trigger `prov.` and the fictional input `improv. context`, it produces `im **prov.** context` and recommends `prov.` as the annotation value. This is not a token boundary. Evidence: `C/tools/44/01a15806-d722-75c5-a78e-28c21211b044.mjs:188`.

The fallback shows a trigger alone when no supporting example contains it. That is useful as a cue, but should be labelled “unverified trigger”, not indistinguishably presented as a standard source example. Share one reviewed literal-matching contract across renderer, matcher, and coverage. Do not duplicate three subtly different regex policies. Evidence: that same file at `:173`; `C/tools/bf/01a15806-d722-75c5-a78e-28c0aa64b7bf.mjs:92`; `C/tools/01/01a158e4-8b47-72f1-84eb-f0010f55c401.py:235`.

### A12 — Medium: matcher output is narrower than the reference-lookup brief

The matcher securely checks workspace containment, bounded bytes, LF-normalised SHA-256, Turtle format, term count, and deterministic tie breaks. It keeps reference results separate from active-core results and never imports them. These are strong patterns.

It discards literal languages and datatypes, retains only the first definition sentence, and omits editorial notes and examples. The brief asks for those fields with language tags and expandable context. The tool has `example` and `note` roles but does not use them to return that context. A high lexical score is therefore especially easy to overread. Evidence: `C/tools/01/01a158e4-8b47-72f1-84eb-f0010f55c401.py:101`, `:199`, `:224`, `:290`; `docs/research/rg-shapes-brief.md:247`.

The SHA-checked workspace workaround is reasonable. Finish it with bounded structured term records and an on-demand read for the selected candidates. Do not solve this by putting the entire taxonomy into every prompt. Similarity-selected examples remain a separate, openly blocked feature (RGC-11), not something this lexical matcher implements.

### A13 — Medium: scrapped replay is not repaired after an interrupted replay

Commit `a2ab9972` records and replays scrapping correctly on a fresh run. But `_replay` returns immediately when it finds the matching title in any state, including `open`. If a previous attempt created the proposal and stopped before `_scrap`, retrying leaves it open forever. The same applies to an older incorrectly open replay. I reproduced the early return with an in-memory fake API and a scrapped recording: `('existing', 0)` without a scrap operation. Evidence at `a2ab9972`: `server/src/dmw/seeding/saved_run_seeding.py:75`; `server/tests/seeding/test_saved_run_replay.py:57`.

Reconcile the existing state with the recorded terminal state before returning. Test an interrupted open replay, not only a second load of an already scrapped one. `merged` plus `scrapped` are independent booleans, so an invalid recording can set both and silently take the merge branch. Add mutually exclusive validation or a typed state while preserving old exports. Evidence: `server/src/dmw/seeding/saved_runs.py:62`; `server/src/dmw/seeding/saved_run_seeding.py:84`.

### A14 — Low: validation's regression test misses the MCP boundary

Commit `1dbd7122` passes the bound commit from MCP to the service. The new regression test calls the service twice. It would still pass if the MCP caller stopped forwarding the bound version. Add a test invoking `ValidateDefinition` in a Thread bound to an open change-set head. Keep the existing main-versus-head service assertions. Evidence at `1dbd7122`: `server/src/dmw/api/mcp/tools/process_items.py:374`; `server/tests/threads/test_process_mcp_tools.py:301`, `:325`.

### A15 — Low: tool code needs typed fixtures and tighter failure bounds

The importer correctly rejects duplicate JSON members, non-standard numeric constants, duplicate keys, bad UTF-8, and paths escaping the workspace. It stops the whole import on any rejected line. It writes a file-backed payload rather than inlining the corpus. There are no network calls or secret lookups in the four audited tools. The matcher parses checked Turtle bytes and does not fetch imports. Evidence: `C/tools/fd/01a158ba-27e7-7550-a673-1d9c481bb1fd.py:41`, `:54`, `:79`, `:126`; matcher at `:176`.

The Python tools have no function type annotations. Both JSON-role readers in Node duplicate almost the same logic. The importer has no explicit file, line, document-count, nesting, or diagnostic-count bounds before reading; process memory/time limits eventually kill it instead of giving a controlled finding. The matcher validates its file size but checks triple count only after parsing. Add adversarial fixtures at these boundaries. Do not claim these are network or traversal vulnerabilities; the current path and parser choices are sound for the reviewed workflow.

The final file sizes are modest: importer 145 lines, matcher 334, renderer 347, coverage 121. None breaches the approximate 500-line rule. The two role readers do not justify a new package by themselves; share the contract when introducing the common matcher and fixtures.

### A16 — Low: the seed guard tests location and kinds, not reproducibility

Commit `f9d2456f` responsibly removes a stale historical run and prevents generic item kinds from being replayed into RG. The new test only checks six files, allowed kinds, and the unloaded folder. It does not check pin closure, the curator rename, final annotation/starter artifacts, or source compatibility. Add a closure/replay acceptance test when the library export exists. Evidence at `f9d2456f`: `server/tests/seed/test_rg_seed.py:154`; `server/seed/rg/rg-derived/saved-runs-after-library/README.md:29`.

The JSON recordings contain repeated full item text. They are data exports, so their line counts are not a code-size violation. Compression or a shared blob archive can wait until the replay format supports it without losing review history.

## Concrete skill and process proposals

These are replacement paragraphs or small diffs, ready to put into the named in-app items through review. Mechanical checks that need new engine fields are explicitly called out. SHACL cannot reliably infer generality or source authenticity from an arbitrary English paragraph.

### 1. Invented IDs and wrong input levels: fix the interface, then the skill

Target: skill `dmw-authoring`, `C/skills/f4/01a15806-d722-75c5-a78e-28c3d76da4f4.md`, after step 5.

> For a create edit, omit item_id. Let DMW return it. If another edit needs the new item, create it in the same change set first, then append the dependent edits using the returned ID, change_set_id and expected_head. Never fabricate a UUID. Distinguish an item's stored definition from a tool-input value: read the SDK's value-kind schema and a recorded input fixture before writing a tool. Validate the outer value kind and the inner artifact schema before reading payload fields. Do not infer either structure from a similarly named JSON object.

Target: artifact `Process item formats`, `C/artifacts/30/01a15806-d722-75c5-a78e-28c59ae9f530.md:9`.

```diff
- When in doubt, read an existing item of the same kind and change a copy.
+ When in doubt, read an existing item of the same kind. Reuse it or propose a new version; create a distinct item only for an unmet purpose. Create edits omit item_id. Append dependent edits after DMW returns the new ID, using change_set_id and expected_head.
```

Mechanical prevention: reject caller-supplied IDs on agent-facing creates; keep a separate trusted import path for seeds. Support local aliases later if needed. Generate the format reference and SDK envelope fixtures from the format models. Do not add a second hand-maintained schema. Evidence: RGC-2–4, `docs/demo/rg/campaign.md:138`.

### 2. Single-entry terms, wrong modules, and accidental core repairs

Target: artifact `Modelling conventions for the RG`, `C/artifacts/ba/01a15806-d722-75c5-a78e-28c8d9a4f8ba.md`, replace the first new-term rule and append the module guard.

> Each new term needs two distinct versioned source documents. Record their exact segment references and original supporting quotes. Several notices from one document count once. Record the closest core and reference candidates and why their definitions do not fit. Until change sets support descriptions, put this review evidence in the example's notes and a compact term evidence record; do not claim it was saved in a description field.

> Before editing a module, read the module owning the nearest fitting parent or superproperty. Put a refinement there unless independent questions, authority or curation justify a domain module. Preserve existing declarations. A repair to a core property's type, domain, range or hierarchy needs an explicit repair request and its own review evidence. Plain class names name the kind; do not append Matter or State just to avoid reuse.

Target: generic prompt `Propose the model change`, `C/prompts/e9/01a15806-d722-75c5-a78e-28aded45cfe9.md:37`.

```diff
- Use ontology-lookup and its bundled "Modelling conventions for the RG" before writing Turtle.
+ Use ontology-lookup and the project's bound ontology conventions before writing Turtle.
```

Mechanical prevention: add typed term-evidence records containing the term IRI, two source SegmentRefs, quotes, considered candidates, and target module. Validate quotes against original source versions and count distinct documents. Flag a new subclass outside its parent's module unless a reviewed exception explains the boundary. This needs content support; it is not implementable honestly as a regex over `skos:example`. Keep semantic fit as curator judgment. Past failures: saved runs `04-modelling-rg5-10500240.json:8693` and `06-modelling-rg9-10905046.json:7620`.

### 3. Expanded Latin and entry-specific triggers

Target: the same ontology conventions artifact, replace the trigger rule at line 45.

> A trigger is a reusable literal form found in original source text. Expanded readings are lookup aids only. For every new trigger, record an exact original-source occurrence with a versioned segment reference. Never use a person's name, a complete entry phrase or a date as a class trigger. If a proposed expanded form has no original-source occurrence, leave it out and report the missing evidence. Keep trigger properties independent of rdfs:label.

Target: tool `check_trigger_coverage`, `C/tools/bf/01a15806-d722-75c5-a78e-28c0aa64b7bf.mjs`.

> Validate a nonempty original corpus and at least one nonempty trigger role before testing. An empty scope or zero tested triggers returns cannot-run with a reason. Report original-text matches separately from expanded-reading matches. Only an original-text occurrence satisfies trigger evidence. Use the shared literal boundary matcher used by the guideline renderer. Preserve matched source references and spans.

Mechanical prevention: a trigger-evidence validation, then corpus-wide coverage once source scopes exist. Test bracket/comma punctuation, abbreviation periods, Unicode, expanded-only hits, and empty inputs. Reuse the two actual sent-back expanded-trigger proposals as negative cases. Evidence: `03-modelling-rg3-10300058.json:10843` and `04-modelling-rg5-10500240.json:8693` in the saved-run folder.

### 4. Person-specific questions and frozen model-wide answers

Target: prompt `Draft competency questions`, `C/prompts/d7/01a15806-d722-75c5-a78e-28ab6e4cccd7.md`, replace steps 2–3.

> Draft only the smallest set of questions the request needs, at most two by default. Each asks about a recurring research pattern, not a named person or entry. Use only read ontology terms and provide executable SPARQL. Put unanswerable gaps in the example's notes. A model-wide SELECT uses at_least_one_solution unless its purpose is to reject extra rows. Exact expected rows belong to a separately scoped regression fixture. State whether an ASK demonstrates one example or tests an invariant over all cases; use a counterexample query for the latter.

Target: prompt `Propose the model change`, same addition before proposing.

> Apply the competency-question rules above to every question in this change set. Do not generate a question merely to restate this entry's answer.

Mechanical prevention: reject query-less questions in this Workflow's output contract, without banning them platform-wide (FR-MODEL-3 allows optional SPARQL). Warn when a model-wide test freezes entry-instance IRIs in expected rows. Use query parsing, not a string regex, for fixed-instance warnings. Show the matched clause to the curator; names in a legitimate example answer are not a violation. Past failures: `03-modelling-rg3-10300058.json:10843`; `04-modelling-rg5-10500240.json:7172`.

### 5. Fictional examples, stale pins, and missing shape coverage

Target: prompt `Draft shapes`, `C/prompts/9c/01a15988-8571-7757-a5d5-d75fe150439c.md:25`, replace the cleanup instruction.

> Use a dedicated fixture scope when available. Until then, tag every temporary example fixture, including conforming baselines, with counterexample. In the cleanup commit remove every fixture created for this test. Retain no fictional baseline in the normal example pool. Check the final diff for all temporary IDs and tags before the final check. Record failing and passing check references and a matrix from each requested constraint to its source shape and observed result. Explain each deliberately omitted optional constraint. A node-shape count is not a coverage matrix.

Target: artifact `Starter examples: modelling`, `C/artifacts/aa/01a15930-b46f-7598-9c3c-80bea99ea2aa.json`, replacement schema paragraph.

> Each example records an exact example version, exact source document version and a compatible_model_version containing every nonstandard term it uses. review_merged_content_version remains the original review provenance. A rename updates the example and compatible_model_version together. Every pin must resolve. Validate source excerpts against the pinned original, and check term declarations against the compatible model. Include known limits. This is an evolving teaching set, not a fixed gold standard.

Mechanical prevention: a merge-time fixture exclusion rule and an example/model compatibility validator. Repair or separate the old RG 1 reference example before requiring sources on the real pool. Do not pretend a process shape can inspect opaque Turtle/JSON evidence without exporter support. Add a fixture kind or scope when supported. Remove redundant D2 shapes and add the missing C9 and C12 constraints through the separate Draft shapes Workflow.

### 6. Repeated stale proposals and invisible review feedback

Target: `dmw-authoring`, same skill, replace the final proposal instruction.

> Before revising, read the exact open change-set head and every unresolved review comment. Compare its base with current main. If main advanced, use the reviewed update mechanism and rerun lookup and checks; do not redeclare terms merged meanwhile. If the tools cannot read the head or comments, stop and name the missing read capability. Do not reconstruct an example from a summary. Put reviewer instructions in an explicit revision input so compaction cannot silently remove them.

Mechanical prevention: an update-before-merge check, a change-set read tool, and explicit revision inputs. A Thread message alone is insufficient while compaction can omit it. This addresses RGC-5, 9, 19, 22 and 23, rather than adding more repeated curator messages. Evidence: `docs/demo/rg/campaign.md:141`, `:145`, `:155`, `:158`, `:159`.

### 7. Make the generic conventions executable at authoring time

Target: artifact `Process modelling conventions`, `C/artifacts/dd/01a158a5-a008-7435-93ec-bfd724a218dd.md:49`.

```diff
- Where no description field exists, use the opening sentence of the artifact or prompt.
+ Put the one-sentence description in the item's description field or supported description header. Payload prose and opening sentences do not become process metadata. Validate definitions before proposing. Run the bound library's process checks on the proposed head and again after the final revision.
```

Target: the same artifact, after the binding rule at line 23.

> A library candidate must run unchanged with another project's role bindings. Keep project names, ontology conventions, namespaces, source paths and corpus artifacts in project data. Historical implementation references belong in provenance metadata, not operational instructions. Validate the complete pinned closure before promotion. A green model check is not evidence that process checks ran.

Mechanical prevention: mount the reviewed process shapes and questions through the library dependency. Enforce PS-1, PS-4 and PS-11, rather than duplicating them in a skill. Add PS-2 coverage for unused human choices and comments. Until branching exists, remove “revise” choices that cannot route and direct revision through the existing change-set review flow.

## Code quality and layering verdict

The campaign's code is small and mostly well typed. At their introducing commits, the largest changed production file is `ProcessItemService` at 492 lines; the MCP file is 392, saved-run code is 295 and 200, and Codex configuration is 31. The service is near the limit but does not need an audit-only split.

I found no new forbidden server import in the four commits. `1dbd7122` passes a kernel GitObjectId from API to content. `a2ab9972` continues to use the HTTP seeding client. It does not import review services or the database. The authoritative contracts are in `server/pyproject.toml:146`, especially content-only-kernel at `:165` and seeding-as-client at `:193`; there is no `server/.importlinter` file. Authored tools execute outside these server package contracts, so their rdflib use is not a server layering violation.

Keep the pure configuration function, the bound-version parameter, and the fresh scrapped-replay test. Strengthen them at the real boundaries described in A1, A13 and A14. Test interrupted state transitions and effective permissions, rather than only constructed values.

## Validation and limits

- Read-only Git inventory and pin checks passed. All four starter example blobs resolve. Two compatible-model mismatches were found after rename.
- A direct process-graph replay using the current exporter and shipped shapes produced the findings in A3. Curator data was fictional. No real project access assignments were inferred.
- Pure Node probes reproduced empty coverage success, punctuation misses, and substring snippet corruption. An in-memory fake API reproduced the open-replay early return. These probes changed no repository files.
- A combined full-model OWL 2 RL replay did not return promptly. I terminated only the two Python processes started for that probe. I do not claim a fresh full-model conformance result. The campaign's recorded passing checks and 32 warnings remain historical evidence, not independently reverified results.
- `just --no-dotenv verify` stopped before checks: `Set DMW_TEST_MONGO_URL to a disposable test MongoDB`. I used `--no-dotenv` to avoid reading secret configuration. I did not provision infrastructure or run live account turns for this read-only documentation task. Full `just verify` and `just check` therefore remain unrun.
- I reviewed this document's evidence, severity, and proposals before committing. No server, container, or durable scratch output was created. No disposable Docker resource needed removal; reclaimed space: 0 bytes. Existing caches and other agents' files were retained.

## Patterns worth keeping

Human annotation review before modelling worked. The curator repeatedly rejected entry-specific terms, expanded triggers, wrong modules, and stale duplicate proposals. The final terms carry second-entry evidence. Source dating stays distinct from event dating. The taxonomy remains reference-only.

Keep deterministic guideline generation, bounded SHA-checked reference lookup, exact version references, separate shape review, failing counterexamples followed by cleanup, and four-eyes tool review with owner consent. The findings log is unusually useful: it distinguishes fixes, workarounds, and missing infrastructure without pretending all of them are finished.
