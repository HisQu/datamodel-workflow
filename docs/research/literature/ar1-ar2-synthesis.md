# AR-1/AR-2 synthesis: authorized execution and defensible ontology evaluation

Checked **2026-10-20**. Originals: [AR-1 and AR-2](../2026-10-20-audit-research/README.md). [Citation audit](ar1-ar2-audit-research-citation-audit.md) gives source identities, access failures, exact priority excerpts, all original inference tags and proposed owner corrections. The reports answer different questions. They do not constitute two independent replications or endorse an already approved DMW design.

## What agrees, what differs, what remains unknown

Both reports warn against substituting a convenient proxy for the real question. A local CLI, ACP adapter or hidden key does not establish authority to serve another user. A high CQ score, large graph or rich annotations does not establish a correct or useful ontology. DMW should record the relevant identity, source, version and evidence scope before drawing a conclusion.

AR-1 concerns product rights and credentials; AR-2 concerns empirical quality and effort. They do not directly disagree about an experimental result. Their practical tension is that inexpensive personal subscription workflows can be documented and useful while offering less experimental control than API runs. A permitted route can still be a weak basis for causal workflow claims. An experimentally convenient API can still require project authorization, budget and appropriate terms.

### Consumer access is product- and user-specific

**Anthropic:** LIT-894 explicitly prohibits routing requests for others using Free/Pro/Max credentials. Embedded unmodified Claude Code has its own conditions: Commercial Terms, each end user's authentication and direct billing. Ordinary individual Agent SDK usage appears in the limit statement, but developer products/services using the SDK are directed to API authentication. Therefore “own-user automation exists” is defensible; “any third-party SDK wrapper may reuse subscription OAuth” is not. LIT-910 describes different consumer and commercial data regimes without expanding account rights.

**OpenAI:** LIT-895/896/911 document subscription sign-in and local programmatic Codex work, including an advanced trusted-CI route. LIT-897/901 make plan use by an eligible app depend on the authenticated user's consent and scope. LIT-898 explicitly prohibits making the account available to another person. **[Inference]** A consumer-account bot independently processing colleagues' prompts is likely covered; this is not a quoted team-bot clause. LIT-902's Business/Enterprise automation credentials remain workspace identities. LIT-903 separately permits API Customer Applications for End Users. Account presence and secret storage do not resolve the end-user question.

**Google:** AR-1 accurately quotes Antigravity restrictions but leaves out a decisive separate product. LIT-921 maps a personal Gemini CLI Google login to Gemini Code Assist terms; Pro/Ultra adds Google One terms. Its explicit prohibition is direct third-party access to the backing service, such as OAuth reuse in another agent. LIT-922 documents the genuine CLI's programmatic ACP interface for editor clients. LIT-923 recommends personal login, including Pro/Ultra, and LIT-924 announces Google's Zed integration. **[Inference]** Own-user control through this official CLI interface is a documented permitted route, subject to service terms. No inspected source says Zed alone has an exception. Current instructions use `--acp`; LIT-927 still lists `--experimental-acp`. Check installed-version behavior separately.

Antigravity has its own warning (LIT-899), native headless scripting (LIT-915), API/Vertex SDK authentication (LIT-904/905), enterprise paths (LIT-906/907), and official personal-OAuth Zed integration (LIT-918). These do not authorize arbitrary wrappers. They also do not establish a Gemini CLI ACP ban. LIT-900's paid-service requirement for API Clients serving EEA/Swiss/UK users applies to the Gemini API, not automatically to personal CLI use. General Germany Google Terms and Google One terms remain relevant (LIT-925/926). No inspected CLI integration grants autonomous multi-user pooling of one personal plan.

**KISSKI/SAIA:** LIT-100 documents code access and key non-sharing. LIT-908 confirms the free-service request quotas; LIT-909 describes declared use and review at booking. Institutional delegation in LIT-100 is a separate commercial-model path. **[Inference]** A secret project bot should be declared and authorized; neither keeping the key hidden nor naming a research group proves the grant. LIT-919 restricts free pilot use to non-commercial research, with data and reporting obligations. LIT-920's privacy notice does not repeal that contract.

### Ontology results need separate endpoints and bounded comparisons

LIT-931 reports 0.91 strict CQ coverage for independent Memoryless CQbyCQ/GPT-4 and 0.84 for Ontogenia. Its incremental outputs still contain domain/range errors. The study supports separate functional and structural assessment; do not present these passages as measurements of the identical run. AR-2's Llama string should read `Llama-3.1-405B-instruct-bf16`, not its `405-Instruct-16b` form.

LIT-930 reports 59 OntoGenix versus 38 human pitfall occurrences across six CSV datasets and estimates 8.2–58.3% time saved by comparing human modelling with review plus conversion to the human target. These are not normalized error rates, randomized causal effects or measured DMW benefits. Richer annotations can coexist with conceptual defects and defensible modelling alternatives.

LIT-855 reports UMLS non-taxonomic relation F1 of 49.5 zero-shot and 53.1 fine-tuned. This is a 2023 true/false type-pair task, not an all-model ceiling through 2026. Its term-typing difficulty also prevents a universal claim that relations are always the weakest layer. LIT-856 compares constructs and stories, not one universal best prompt. LIT-212's Wine counts show granularity differences, not whole-graph accuracy. LIT-928's 87.7% derived F1 concerns one CQ-test step, not an automatically generated ontology. LIT-929's RAG term construction is also distinct from full-corpus ontology induction.

LIT-932 shows that prompt, labels and temperature can affect ontology population; its temperature subset does not cover every model/ontology combination. LIT-933 and LIT-224 provide shared-task evidence with hidden labels. This supports disciplined evaluation without proving absence of pretraining contamination. LIT-937 provides adjacent whole-ontology benchmarking. LIT-934 is ontology matching; LIT-938 extracts facts against an input ontology. They are relevant boundaries, not equivalent tasks.

LIT-935 and LIT-936 have verified bibliographic identities but blocked publisher bodies. The review's complete title and authors are recorded; its results and the agenda paper's characterization are not treated as audited body evidence. AR-2's opaque file/cite markers do not establish original supplementary revisions. The reconstructed public source routes are explicit in the audit.

## What DMW should conclude

Keep account authority and experimental validity as separate decisions. For Q-101, per-participant consumer execution has an explicit Anthropic basis and a qualified OpenAI basis. Check institutional/API rights independently. For Q-102, the evidence supports genuine own-user Gemini CLI ACP, with no direct backend OAuth reuse; it contradicts the audit's categorical ban. Johannes still owns both design decisions.

For workflow comparison, freeze the corpus, evidence offsets, reference version and CQs. Separate prompt-development examples from held-out evaluation. A fixed reference is useful; expert adjudication should distinguish errors, omissions and defensible alternatives. Measure parsing, logical consistency, task-specific precision/recall, strict and minor-fix CQ coverage, concrete pitfall checks, repair effort and resource usage separately. A local SHACL/SPARQL check must state its actual coverage rather than claiming equivalence to OOPS!.

Use a run manifest with workflow commit, exact model identifier/revision when exposed, parameters, prompt/skill versions, corpus/reference versions and cost/time records. Pair observations on the same evaluation units. Repeated runs quantify stochastic variation; they do not create independent corpora. If subscription agents hide sampling or revision details, report those controls as unknown and limit causal claims accordingly.

AR-2's suggested document counts, CQ counts, repeated-run counts and 10–15-point effect threshold are **protocol proposals**, not established literature or publication requirements. Choose primary endpoints and practical effects before evaluation, then estimate precision or power from a pilot. McNemar, paired resampling and ordinal expert analysis need the appropriate unit and assumptions; the report's recipe is not universally validated by its ontology citations.

Measure acceptance, edits, rejection and active repair time per version before promising a productivity gain. The inspected core studies do not jointly test the report's entire raw-corpus-to-OWL chain against one frozen reference. That bounded absence can motivate research; it cannot support a claim that no relevant benchmark exists anywhere. A novelty claim needs a dedicated current search.

## New implications, pending owner decisions

- [IMP-183](../implications-for-dmw.md#imp-183): product/user authority and per-participant consumer routing.
- [IMP-184](../implications-for-dmw.md#imp-184): Gemini CLI ACP distinct from Antigravity wrappers.
- [IMP-185](../implications-for-dmw.md#imp-185): declared SAIA project use and effective quotas.
- [IMP-186](../implications-for-dmw.md#imp-186): separate ontology quality endpoints and named local checks.
- [IMP-187](../implications-for-dmw.md#imp-187): held-out references with expert adjudication of alternatives.
- [IMP-188](../implications-for-dmw.md#imp-188): predeclared paired comparisons, manifests and pilot precision.
- [IMP-189](../implications-for-dmw.md#imp-189): measured repair effort and bounded novelty claims.
