# Ontology lookup

26 LIT source records; 26 verified identities; 0 unresolved. Source support: 10 partly, 16 yes.

Audit checked **2026-10-19**. Source clusters count once as sources. They are not unique-paper counts. All resolved notes are conservatively skimmed; no complete-paper study is asserted.

[Completed literature audit](../../literature/kg-agents-and-ontology-retrieval.md) · [Original supplied report](../../2026-10-20-gpt6-pro/ontology-lookup.md) · [Research index](../../index.md) · [Implications](../../implications-for-dmw.md) · [[00 Index]]

## Report summary and DMW comparison

The report recommends a small ontology lookup service. An agent searches terms, inspects exact cards, expands only needed relations, checks its proposal and stops when it has enough evidence or exhausts a budget. It prefers JSON envelopes, triples for small graph fragments and optional Manchester expressions. It separates canonical ontology reads from candidate retrieval and corpus evidence. It proposes task-specific evaluation against exact lookup, a small hybrid, eager slices and a graph-retrieval baseline.

The literature supports this direction as a design hypothesis. It does not select exact DMW budgets, tools or model settings. The strongest evidence is the repeated separation of discovery, evidence reading and reasoning; the strongest semantic requirement is to keep OWL inference separate from SHACL validation. GraSP-MCP adds direct tool-surface evidence, but remains a workshop study of SPARQL QA. All DMW performance and cost benefits remain untested.

Comparison references: [Johannes's supplied intent](../../../sources/johannes-intent-2026-10-20.md), [processes P-8–P-15](../../../components/processes.md), [vector search V-1–V-8](../../../components/vector-search.md), [capabilities](../../../components/capabilities.md), [threads T-4/T-5/T-14](../../../components/threads.md), [connector CN-4/CN-5](../../../components/connector.md), [MCP endpoint](../../../components/mcp-endpoint.md), and [content D-9/D-15](../../../components/content.md). ADR context: [0007 accepted](../../../adr/0007-thread-log-and-agent-sessions.md); [0008 proposed](../../../adr/0008-steps-and-workflows-as-pinned-definitions.md); [0015](../../../adr/0015-tools-run-on-the-hosts-connector.md), [0016](../../../adr/0016-skills-as-versioned-agent-skills.md), [0017](../../../adr/0017-capabilities-as-discovered-facts.md) and [0018](../../../adr/0018-curated-artifacts-and-local-derived-data.md), all marked proposed in the files read. Their supplied dates do not establish future approval. This comparison is with written design, not a verification of implementation.

## Sources

- [[sun2024thinkgraph|LIT-001 — Think-on-Graph: Deep and Responsible Reasoning of Large Language Model on Knowledge Graph]] — paper; skimmed; support yes.
- [[jiang2023structgpt|LIT-002 — StructGPT: A General Framework for Large Language Model to Reason over Structured Data]] — paper; skimmed; support yes.
- [[luo2024reasoninggraphs|LIT-003 — Reasoning on Graphs: Faithful and Interpretable Large Language Model Reasoning]] — paper; skimmed; support yes.
- [[ma2025thinkgraph2|LIT-004 — Think-on-Graph 2.0: Deep and Faithful Large Language Model Reasoning with Knowledge-guided Retrieval Augmented Generation]] — paper; skimmed; support yes.
- [[tahmid2026graspmcp|LIT-005 — From Transport to Grounding: Designing MCP Connectors for Reliable SPARQL Querying by LLMs]] — paper; skimmed; support partly.
- [[dobriy2026agenticsparql|LIT-006 — Agentic SPARQL: Evaluating SPARQL-MCP-powered Intelligent Agents on the Federated KGQA Benchmark]] — paper; skimmed; support yes.
- [[sibndsparqlmcp|LIT-007 — SPARQL MCP server]] — software_documentation; skimmed; support yes.
- [[fatemi2024talkgraph|LIT-008 — Talk like a Graph: Encoding Graphs for Large Language Models]] — paper; skimmed; support yes.
- [[khorshidi2025odke|LIT-009 — ODKE+: Ontology-Guided Open-Domain Knowledge Extraction with LLMs]] — paper; skimmed; support partly.
- [[caufield2023spirescluster|LIT-010 — Structured prompt interrogation and recursive extraction of semantics (SPIRES): A method for populating knowledge bases using zero-shot learning / OntoGPT]] — mixed_source_cluster; skimmed; support yes.
- [[qin2024toolllm|LIT-011 — ToolLLM: Facilitating Large Language Models to Master 16000+ Real-world APIs]] — paper; skimmed; support yes.
- [[patil2023gorilla|LIT-012 — Gorilla: Large Language Model Connected with Massive APIs]] — paper; skimmed; support yes.
- [[w3c2012owlprimer|LIT-013 — OWL 2 Web Ontology Language Primer (Second Edition)]] — standard; skimmed; support partly.
- [[w3c2014turtle|LIT-014 — RDF 1.1 Turtle: Terse RDF Triple Language]] — standard; skimmed; support yes.
- [[w3c2012manchester|LIT-015 — OWL 2 Web Ontology Language Manchester Syntax (Second Edition)]] — standard; skimmed; support partly.
- [[w3c2017shaclcluster|LIT-016 — Shapes Constraint Language (SHACL) / SHACL 1.2 Core]] — standard_cluster; skimmed; support partly.
- [[w3c2013sparqlcluster|LIT-017 — SPARQL 1.1 Query Language / SPARQL 1.2 Query Language]] — standard_cluster; skimmed; support yes.
- [[w3c2014rdfs|LIT-018 — RDF Schema 1.1]] — standard; skimmed; support yes.
- [[w3c2009skos|LIT-019 — SKOS Simple Knowledge Organization System Reference]] — standard; skimmed; support yes.
- [[w3c2014rdfconceptscluster|LIT-020 — RDF 1.1 Concepts and Abstract Syntax / RDF 1.2 Concepts and Abstract Data Model]] — standard_cluster; skimmed; support yes.
- [[mcp2025structuredtools|LIT-021 — Model Context Protocol specification: Tools]] — standard; skimmed; support partly.
- [[reimers2019sbertcluster|LIT-022 — Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks / Sentence Transformers usage]] — mixed_source_cluster; skimmed; support partly.
- [[robertson2009bm25|LIT-023 — The Probabilistic Relevance Framework: BM25 and Beyond]] — paper; skimmed; support yes.
- [[guo2024lightrag|LIT-024 — LightRAG: Simple and Fast Retrieval-Augmented Generation]] — paper; skimmed; support partly.
- [[edge2024graphrag|LIT-025 — From Local to Global: A Graph RAG Approach to Query-Focused Summarization]] — paper; skimmed; support partly.
- [[w3c2012directsemantics|LIT-026 — OWL 2 Web Ontology Language Direct Semantics (Second Edition)]] — standard; skimmed; support partly.

## Report-wide claims and evidence limits

These remain in the completed audit. Source notes retain their own exact summary and bounded claim content. The following audit section preserves the additional claim limits and failed-route evidence:

## Could not verify and evidence limits

No named paper or implementation in the assigned report remained unidentified. None is flagged as suspected invention: exact primary records or repositories were found. This verifies identity, not independent replication of reported results. All numeric results above remain authors' reported findings. No DMW experiment was run, and no private records, real threads or secrets were read.

Failed routes and bounded checks:

- LIT-023: opening `https://www.microsoft.com/en-us/research/publication/the-probabilistic-relevance-framework-bm25-and-beyond/` yielded no usable text. `https://www.nowpublishers.com/article/Details/INR-019` and `https://www.nowpublishers.com/article/DownloadEBook/INR-019` returned tool “Internal Error” and HTTP 403 via direct retrieval. The DOI route succeeded and exposed the publisher abstract. A title search resolved the identity, but search snippets were not treated as read evidence. The DOI page's pagination conflict remains unresolved.
- LIT-004: an exact phrase lookup for “Examine and Reason” in v7 did not find that heading. The paper's method and conference text do support the sufficiency-and-repeat behavior. Treat the report's phrase as a paraphrase, not a verified section name.
- LIT-013: an exact phrase lookup for “not constraints” did not find that wording. The domain/range explanation and LIT-018 support the underlying distinction. It must not be presented as a direct quotation.
- The original report's internal `turn...view...` citation tokens have no recoverable source mapping in this task. The named primary sources above replace them for verification; the tokens are not citations in this file.

The following report-level claims have no attributable controlled DMW evidence. These claim IDs keep evidence gaps separate from source identities:

- CL-ONTO-040 — **not verifiable**: JSON cards beat Turtle, Manchester or natural-language cards for DMW. The report appropriately says no convincing direct benchmark was found. This audit found adjacent evidence, not a systematic proof that no such benchmark exists.
- CL-ONTO-041 — **not verifiable**: eight search hits, eight-card batches, 300–800 tokens per card, depth one/two, four/seven annotation calls, six/twelve proposal calls and 2–4k/4–8k context tokens are suitable DMW defaults. They are explicitly proposed start values, not published results.
- CL-ONTO-042 — **not verifiable**: two no-gain lookups or two unproductive pages are optimal stopping thresholds. Repeated-call detection and explicit exhaustion states are sensible controller proposals, not established thresholds.
- CL-ONTO-043 — **not verifiable**: a small term index will be sufficiently cheap, and lexical lookup will fail on particular Latin/German variants at a predictable rate. No measured term inventory, hardware run or historical-language retrieval study was supplied.
- CL-ONTO-044 — **not verifiable**: a minimal hybrid will outperform exact lookup or Graph-RAG in DMW, or batching will be the dominant cost saving. These are testable predictions.
- CL-ONTO-045 — **not verifiable**: the report's selected papers establish an overall 2023–2026 field-wide shift away from preloaded context. They establish examples, not a representative trend analysis.
- CL-ONTO-046 — **not verifiable**: the proposed evidence-utilization formula or its Pareto go/no-go rule is a validated universal evaluation criterion. It is a useful proposed local measure; the gold evidence set can have several valid alternatives.
- CL-ONTO-047 — **not verifiable**: cursor plus graph version alone ensures reproducible pagination. It also needs a stable ordering, filter identity, renderer/tool version and cursor validation. These requirements are an engineering inference, not an experiment in the cited sources.

Counts are exhaustive for the audited units, not for every sentence in the original report:

- **Sources:** 26 entries; 26 verified identities with at least one working primary URL. Source-bundle verdicts: **yes 16; partly 10; no 0; not verifiable 0**. Clusters count once; all constituent pages are named and linked.
- **Claims:** 47 distinct CL-ONTO units; **yes 29; partly 9; no 1; not verifiable 8**. The sums are 26 and 47 respectively. Recommendations below are advice and are not additional empirical claims.

## Open questions

Use the unverified claim units above to define any later experiment. No source-level yes verdict proves DMW effectiveness, safety, speed or cost. Decisions remain with Johannes.

## Completed Gemini supplement

[[Gemini Ontology lookup]] records the later report’s conclusions, corrections, complete citation map and advisory comparisons. [Authoritative source audit](../../literature/gemini/ontology-lookup.md), checked 2026-10-19. Earlier cluster claims above retain their original scope and verdicts.

New audited source aliases: [[gem180-agentic-tool-knowledge-graphs|LIT-180]], [[gem181-kg-agent|LIT-181]], [[gem182-open-ontologies-preprint|LIT-182]], [[gem183-ontoaxiom|LIT-183]], [[gem184-sign-whitepaper|LIT-184]], [[gem185-medieval-entity-linking-corpus-project|LIT-185]], [[gem186-lobehub-listing|LIT-186]], [[gem187-open-ontologies-launch-post|LIT-187]], [[gem188-tencent-ontology-survey|LIT-188]], [[gem189-knowledge-graph-navigator-shacl-guide|LIT-189]], [[gem190-spinach|LIT-190]], [[gem191-aruqula-paper-and-official-implementation-cluster|LIT-191]], [[gem192-sparql-llm-challenge-paper-and-repository-cluster|LIT-192]], [[gem193-fasttog-paper-and-repository-cluster|LIT-193]], [[gem194-semtog-thesis|LIT-194]], [[gem195-proto-okn-official-repository|LIT-195]], [[gem196-ontosphere-official-repository|LIT-196]], [[gem197-rigor|LIT-197]], [[gem198-og-nsd|LIT-198]], [[gem199-deliberation-on-priors|LIT-199]], [[gem200-gu-publication-profile|LIT-200]], [[gem201-skillsllm-listing|LIT-201]], [[gem202-meyer-and-colleagues-chatgpt-experiments|LIT-202]], [[gem203-ekzhu-sparql-mcp|LIT-203]], [[gem204-rareba-sparql-mcp|LIT-204]], [[gem205-tool-description-forum-post|LIT-205]], [[gem206-xpshacl|LIT-206]], [[gem207-dl-reasonsuite|LIT-207]], [[gem208-keet-blog-page|LIT-208]], [[gem209-description-logic-concept-learning|LIT-209]], [[gem210-early-active-ontology-learning|LIT-210]], [[gem211-ontology-guided-kg-construction-comparison|LIT-211]], [[gem212-neon-gpt|LIT-212]], [[gem213-daily-dev-c-link|LIT-213]], [[gem214-ontoextend|LIT-214]], [[gem215-ontology-driven-software-engineering|LIT-215]], [[gem216-military-kg-system-comparison|LIT-216]], [[gem217-active-learning-of-el-terminologies|LIT-217]], [[gem218-oxidowl|LIT-218]], [[gem219-policykg|LIT-219]], [[gem220-c3po|LIT-220]], [[gem221-graph-structure-thesis|LIT-221]], [[gem222-latin-to-german-entity-linking|LIT-222]], [[gem223-aber-owl-2|LIT-223]], [[gem224-llms4ol-2025-overview|LIT-224]], [[gem225-institutional-kg-practitioner-report|LIT-225]], [[gem226-capability-ontology-generation|LIT-226]], [[gem227-collaborative-role-playing-ontology-engineering|LIT-227]], [[gem228-open-ontologies-official-implementation|LIT-228]], [[gem229-sqlite-fts5|LIT-229]], [[gem230-bge-m3|LIT-230]], [[gem231-multilingual-minilm-checkpoint|LIT-231]], [[gem232-reciprocal-rank-fusion|LIT-232]], [[gem233-all-minilm-l6-v2-checkpoint|LIT-233]], [[gem234-onnx-runtime-quantization|LIT-234]], [[gem235-rust-ort|LIT-235]], [[gem236-oxigraph|LIT-236]], [[gem237-apache-jena-tdb2|LIT-237]], [[gem238-pyshacl|LIT-238]], [[gem239-oops|LIT-239]], [[gem240-logmap|LIT-240]], [[gem241-bertmap|LIT-241]], [[gem242-hermit|LIT-242]], [[gem243-konclude|LIT-243]], [[gem244-robot-conversion|LIT-244]], [[gem245-owlready2-format-support|LIT-245]], [[gem246-rdflib|LIT-246]], [[gem247-langsmith|LIT-247]], [[gem248-opencheir-ecosystem-reference|LIT-248]], [[gem249-reknos-misidentified-as-a-different-framework|LIT-249]], [[gem250-connected-data-promotion|LIT-250]], [[gem251-owl-2-profiles|LIT-251]], [[gem252-rigor-revised-preprint|LIT-252]], [[gem253-think-on-graph-2-0-original-revision|LIT-253]], [[gem254-llms4ol-original-official-repository|LIT-254]]
