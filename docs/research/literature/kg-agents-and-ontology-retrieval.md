# Knowledge graph agents and ontology retrieval

Verification date: **2026-10-19**. Clock checked at 10:38 UTC / 12:38 Europe/Berlin (UTC+02:00). The assigned report and several repository documents are labelled 2026-10-20. Those labels are supplied document metadata, not evidence that future events have happened.

Scope: the complete [ontology lookup report](../2026-10-20-gpt6-pro/ontology-lookup.md). Original reports are unchanged. This file contains research advice only. It changes no requirements, component spec or ADR. Sources were opened at their exact primary URLs. Full text was read for the detailed experimental claims. Search snippets were not used as evidence.

Counting rule: LIT entries count source identities or explicitly described source clusters. CL-ONTO IDs count distinct audited claim units. A claim gets exactly one verdict: **yes** (supported as stated within the study), **partly** (qualification or correction needed), **no** (contradicted), or **not verifiable** (insufficient evidence). Source-level verdicts summarize the attributed claim bundle and are counted separately. A verified source identity does not imply verified DMW effectiveness. All entries below were checked on 2026-10-19. LIT-027 through LIT-029 remain unused.

## Verified literature and standards

### LIT-001 — Think-on-Graph

**Citation:** Jiashuo Sun, Chengjin Xu, Lumingyuan Tang, Saizhuo Wang, Chen Lin, Yeyun Gong, Lionel M. Ni, Heung-Yeung Shum and Jian Guo. *Think-on-Graph: Deep and Responsible Reasoning of Large Language Model on Knowledge Graph*. ICLR 2024; arXiv first submitted 2023-07-15, v6 dated 2024-03-24. [Identity](https://arxiv.org/abs/2307.07697); [full text](https://arxiv.org/html/2307.07697v6). Identity/URLs: verified. Claim-support verdict: **yes**.

The paper treats an LLM as an agent that searches relations and entities through a bounded beam search. It checks whether retrieved paths suffice after each round. Its KG question-answering experiments support iterative access and show a cost–accuracy tradeoff. These are experiments over factual KGs, not OWL TBox annotation tests. Relevant evidence: §2.1.3, §3.2.3, Tables 4–5 and Appendix B.2.1.

- CL-ONTO-001 — **yes**: the report attributes iterative exploration and an evidence-sufficiency stop to ToG.
- CL-ONTO-002 — **yes**: Table 4 gives WebQSP triples/sequences/sentences 76.2/73.2/73.0 and CWQ 58.8/57.2/58.6.
- CL-ONTO-003 — **yes**: maximum calls are `2ND+D+1`; width/depth three gives 22; reported means span 7.6–14.3.
- CL-ONTO-004 — **yes**: gains diminish beyond depth three in these datasets; BM25/SentenceBERT pruning reduces calls and accuracy. Neither finding sets a universal ontology depth.

### LIT-002 — StructGPT

**Citation:** Jinhao Jiang, Kun Zhou, Zican Dong, Keming Ye, Wayne Xin Zhao and Ji-Rong Wen. *StructGPT: A General Framework for Large Language Model to Reason over Structured Data*. EMNLP 2023; arXiv v2, 2023-10-23, first submitted 2023-05-16. [Identity](https://arxiv.org/abs/2305.09645); [full text](https://arxiv.org/html/2305.09645v2). Identity/URLs: verified. Claim-support verdict: **yes**.

StructGPT separates specialized data-reading interfaces from language-model reasoning. Its iterative reading-then-reasoning procedure covers KGs, tables and databases. The KG procedure reads candidate relations before collecting relevant triples. The study supports task-specific interfaces and better selection, but does not establish the exact tool count or API names DMW should use. Relevant evidence: interfaces/method sections and §4.5 error analysis.

- CL-ONTO-005 — **yes**: the report attributes improved structured-data reasoning and iterative interfaces to StructGPT.
- CL-ONTO-006 — **yes**: 74% of the analyzed WebQSP errors are selection errors. This is an error-analysis proportion, not the failure rate of all WebQSP questions or a DMW estimate.

### LIT-003 — Reasoning on Graphs

**Citation:** Linhao Luo, Yuan-Fang Li, Gholamreza Haffari and Shirui Pan. *Reasoning on Graphs: Faithful and Interpretable Large Language Model Reasoning*. ICLR 2024; arXiv v2, 2024-02-24, first submitted 2023-10-02. [Identity](https://arxiv.org/abs/2310.01061); [full text](https://arxiv.org/html/2310.01061v2). Identity/URLs: verified. Claim-support verdict: **yes**.

RoG generates relation-path plans, retrieves valid graph paths and uses those paths for answer generation. Its approach includes training with KG-derived information. It supports separating planning, retrieval and reasoning. It is not evidence that a training-free DMW ontology skill will reproduce RoG's results, or that graph grounding makes every final interpretation correct.

- CL-ONTO-007 — **yes**: the report's planning–retrieval–reasoning description and KG-grounded relation-path attribution match the paper.

### LIT-004 — Think-on-Graph 2.0

**Citation:** Shengjie Ma, Chengjin Xu, Xuhui Jiang, Muzhi Li, Huaren Qu, Cehao Yang, Jiaxin Mao and Jian Guo. *Think-on-Graph 2.0: Deep and Faithful Large Language Model Reasoning with Knowledge-guided Retrieval Augmented Generation*. ICLR 2025; arXiv first submitted 2024-07-15, v7 dated 2025-02-10. [Identity](https://arxiv.org/abs/2407.10805); [full text](https://arxiv.org/html/2407.10805v7); [conference paper](https://proceedings.iclr.cc/paper_files/paper/2025/file/830b1abc6d2da85f23d41169fa44d185-Paper-Conference.pdf). Identity/URLs: verified. Claim-support verdict: **yes**.

ToG-2 alternates graph and document retrieval. Retrieved documents help select graph entities, while graph entities guide document retrieval. It also batches relation selection across topic entities to reduce API calls. This supports testing a hybrid when text contains needed evidence beyond the graph. Its coupled retrieval is more elaborate than the report's proposed small term-metadata index.

- CL-ONTO-008 — **yes**: the report correctly attributes coupled retrieval, sufficiency checking and six-of-seven reported best results with GPT-3.5 to ToG-2.
- CL-ONTO-009 — **yes**: §3.2's joint relation pruning reduces API calls; batching can also enlarge the prompt. The report's claim that batching is DMW's most important optimization remains an inference.

### LIT-005 — GraSP-MCP

**Citation:** Talha Tahmid, Humera Sabir and Ashraf Aboulnaga. *From Transport to Grounding: Designing MCP Connectors for Reliable SPARQL Querying by LLMs*. VLDB 2026 Workshop: Tabular Data Analysis (TaDA), nine-page workshop paper. No revision number or exact publication day is stated in the opened PDF. [Paper](https://tabular-data-analysis.github.io/tada2026/papers/TaDA26_10.pdf). Identity/URL: verified. Claim-support verdict: **partly**.

GraSP-MCP decomposes SPARQL work into entity search, property search, schema inspection, validated execution and error repair. It rejects identifiers that were not grounded in the session. Its QAWiki experiments support this connector design; the Rhea comparison uses an LLM judge rather than gold answer sets. It still exposes SPARQL execution. Its results support grounding before execution, rather than a universal ban on query tools. Relevant evidence: §§3–5 and Tables 2–3.

- CL-ONTO-010 — **yes**: execution-only MCP underperforms no MCP on QAWiki; the designed connector reports a 15-percentage-point exact-match gain for its main model configuration.
- CL-ONTO-011 — **yes**: the GPT-5 experiment reports 94.6% execution success and 37.4% exact match. Technical success is not semantic accuracy.
- CL-ONTO-012 — **partly**: the report uses this to argue against free SPARQL as a normal annotation tool. That is reasonable DMW advice, but the paper tests grounded SPARQL tools, not the report's six ontology tools or an OWL annotator.

### LIT-006 — Agentic SPARQL

**Citation:** Daniel Dobriy, Frederik Bauer, Amr Azzam, Debayan Banerjee and Axel Polleres. *Agentic SPARQL: Evaluating SPARQL-MCP-powered Intelligent Agents on the Federated KGQA Benchmark*. arXiv:2603.06582, v2 dated 2026-04-09. The opened record lists initial submission 2026-01-20; retain that displayed metadata rather than infer a submission date from the identifier. No conference venue was verified. [Identity](https://arxiv.org/abs/2603.06582); [full text](https://arxiv.org/html/2603.06582v2). Identity/URLs: verified. Claim-support verdict: **yes**.

The study evaluates agents that discover endpoints, inspect schemas and formulate federated queries. It reports 5,814 runs. Detailed schema metadata did not consistently improve accuracy over higher-level descriptions. This supports selective metadata exposure in this benchmark. It does not show that detailed ontology axioms are unnecessary for DMW. The paper's protocol description is not a substitute for the MCP specification in LIT-021.

- CL-ONTO-013 — **yes**: endpoint discovery, schema exploration, federated querying, 5,814 runs and the non-monotonic benefit of schema detail are supported by §§3, 5–6 and the conclusion.

### LIT-007 — SIB SPARQL MCP implementation

**Citation:** SIB Swiss Institute of Bioinformatics / `sib-swiss` contributors. *SPARQL MCP server*. Official repository; undated living documentation, retrieved 2026-10-19. No release was pinned in the report or verified here. [Repository and README](https://github.com/sib-swiss/sparql-mcp). Identity/URL: verified. Claim-support verdict: **yes**.

The README documents resource access, endpoint information and query execution as separate tools. This is implementation evidence that discovery and schema assistance can accompany SPARQL execution. It is not a controlled benchmark of tool granularity, nor evidence of DMW performance or authorization behavior.

- CL-ONTO-014 — **yes**: `access_sparql_resources`, `get_resources_info` and `execute_sparql` have the roles described in the report, including examples and class-schema assistance.

### LIT-008 — Talk like a Graph

**Citation:** Bahare Fatemi, Jonathan Halcrow and Bryan Perozzi. *Talk like a Graph: Encoding Graphs for Large Language Models*. ICLR 2024; arXiv v1 dated 2023-10-06. [Identity](https://arxiv.org/abs/2310.04560); [full text](https://arxiv.org/html/2310.04560v1); [conference record](https://proceedings.iclr.cc/paper_files/paper/2024/hash/bf72f65f30eedf5d48da6980ee02b589-Abstract-Conference.html). Identity/URLs: verified. Claim-support verdict: **yes**.

The authors vary graph-to-text encodings, graph tasks and graph structures. Results show that representation affects graph reasoning and interacts with the task. These experiments concern GraphQA graph tasks. They do not compare JSON ontology cards, Turtle and Manchester representations of equivalent OWL axioms.

- CL-ONTO-015 — **yes**: the report's 4.8%–61.8% range appears in the abstract and conclusion. Preserve the authors' percentage wording; do not relabel the whole range as percentage points or as an OWL result.

### LIT-009 — ODKE+

**Citation:** Samira Khorshidi, Azadeh Nikfarjam, Suprita Shankar, Yisi Sang, Yash Govind, Hyun Jang, Ali Kasgari, Alexis McClimans, Mohamed Soliman, Vishnu Konda, Ahmed Fakhry and Xiaoguang Qi. *ODKE+: Ontology-Guided Open-Domain Knowledge Extraction with LLMs*. arXiv:2509.04696, v1 dated 2025-09-04. No later venue verified. [Identity](https://arxiv.org/abs/2509.04696); [full text](https://arxiv.org/html/2509.04696v1). Identity/URLs: verified. Claim-support verdict: **partly**.

ODKE+ generates entity-type-specific ontology snippets and combines extraction with grounding, corroboration and ranking. The paper reports deployment over more than nine million Wikipedia pages and 19 million high-confidence facts at 98.8% precision. These are system-level reported results. They do not isolate the causal effect of snippets or establish precision on historical Latin/German documents. Relevant evidence: abstract and deployment evaluation.

- CL-ONTO-016 — **yes**: the report accurately reproduces the dynamic-snippet method and the stated scale and precision.
- CL-ONTO-017 — **partly**: these results motivate selective schema context, but do not prove snippets outperform full-schema prompts in DMW. Grounding and post-processing also contribute.

### LIT-010 — SPIRES and OntoGPT source cluster

**Citation:** J. Harry Caufield, Harshad Hegde, Vincent Emonet, Nomi L. Harris, Marcin P. Joachimiak, Nicolas Matentzoglu, HyeongSik Kim, Sierra A. T. Moxon, Justin T. Reese, Melissa A. Haendel, Peter N. Robinson and Christopher J. Mungall. *Structured prompt interrogation and recursive extraction of semantics (SPIRES): A method for populating knowledge bases using zero-shot learning*. arXiv:2304.02711, v2 dated 2023-12-22, first submitted 2023-04-05. [Identity](https://arxiv.org/abs/2304.02711); [full text](https://arxiv.org/html/2304.02711v2). Implementation: Monarch Initiative contributors, [OntoGPT repository](https://github.com/monarch-initiative/ontogpt), undated living README retrieved 2026-10-19. Identity/URLs: verified. Claim-support verdict: **yes**.

SPIRES uses a schema to generate extraction prompts, recursively fills nested structures and grounds named entities to vocabulary or ontology identifiers. OntoGPT implements this family of methods. It is useful evidence for separating extraction and identifier grounding. Its biomedical examples do not establish DMW accuracy or make every extracted relation logically valid.

- CL-ONTO-018 — **yes**: the report's schema-oriented prompts and subsequent mapping to ontology IDs match the method and implementation.

### LIT-011 — ToolLLM

**Citation:** Yujia Qin, Shihao Liang, Yining Ye, Kunlun Zhu, Lan Yan, Yaxi Lu, Yankai Lin, Xin Cong, Xiangru Tang, Bill Qian, Sihan Zhao, Lauren Hong, Runchu Tian, Ruobing Xie, Jie Zhou, Mark Gerstein, Dahai Li, Zhiyuan Liu and Maosong Sun. *ToolLLM: Facilitating Large Language Models to Master 16000+ Real-world APIs*. ICLR 2024; arXiv v2 dated 2023-10-03, first submitted 2023-07-31. [Identity](https://arxiv.org/abs/2307.16789); [conference paper](https://openreview.net/notes/edits/attachment?id=vBiFw5SoQe&name=pdf). Identity/URLs: verified. Claim-support verdict: **yes**.

ToolLLM constructs tool-use data, trains a model and includes retrieval to select APIs. The API collection contains 16,464 REST APIs. This supports considering retrieval when the tool catalogue is large. It does not show that a small ontology skill requires a tool retriever or that its API-selection results transfer to term selection.

- CL-ONTO-019 — **yes**: the report's API count and retrieval/selection attribution are supported by the data-collection and retrieval sections.

### LIT-012 — Gorilla

**Citation:** Shishir G. Patil, Tianjun Zhang, Xin Wang and Joseph E. Gonzalez. *Gorilla: Large Language Model Connected with Massive APIs*. arXiv:2305.15334, v1 dated 2023-05-24. This entry cites the opened preprint, not an unverified later publication. [Identity](https://arxiv.org/abs/2305.15334); [full text](https://arxiv.org/html/2305.15334v1). Identity/URLs: verified. Claim-support verdict: **yes**.

Gorilla trains for API invocation with retrieved documentation and evaluates generated API calls. Retrieval-aware training improves adaptation to changing documentation and reduces erroneous API use in the tested setting. This is adjacent evidence for consulting current definitions. It does not make embedding matches authoritative ontology semantics.

- CL-ONTO-020 — **yes**: the report's documentation-grounding, API-update adaptation and hallucination-reduction attribution match the preprint's experiments and discussion.

### LIT-013 — OWL 2 Primer

**Citation:** Pascal Hitzler, Markus Krötzsch, Bijan Parsia, Peter F. Patel-Schneider and Sebastian Rudolph, editors. *OWL 2 Web Ontology Language Primer (Second Edition)*. W3C Recommendation, 2012-12-11; the document itself is informative. [Official text](https://www.w3.org/TR/owl2-primer/). Identity/URL: verified. Claim-support verdict: **partly**.

The Primer explains classes, restrictions, domain/range, open-world reasoning and ontology management. It shows multiple syntaxes for the same examples. In particular, using a property can imply class membership through its domain and range. Missing explicit values need not violate OWL existential restrictions. Normative semantic definitions come from LIT-026, not from the Primer alone.

- CL-ONTO-021 — **yes**: domain/range infer types rather than form a closed list of permitted subjects/objects; the syntax examples support the report's distinction.
- CL-ONTO-022 — **partly**: describing the Primer as the authoritative semantics specification overstates its role. It is a Recommendation with informative content; cite Direct Semantics for normative reasoning definitions.

### LIT-014 — RDF Turtle

**Citation:** David Beckett, Tim Berners-Lee, Eric Prud'hommeaux and Gavin Carothers, authors; Eric Prud'hommeaux and Gavin Carothers, editors. *RDF 1.1 Turtle: Terse RDF Triple Language*. W3C Recommendation, 2014-02-25. [Official text](https://www.w3.org/TR/turtle/); [dated version](https://www.w3.org/TR/2014/REC-turtle-20140225/). Identity/URLs: verified. Claim-support verdict: **yes**.

Turtle is a compact textual RDF graph syntax. It preserves triples, IRIs, literals, blank nodes and lists when parsed correctly. It is appropriate for exact RDF exchange and auditing. Its standard does not prescribe a model-facing format or compare token counts. The report's choice to request Turtle only when needed is a design preference, compatible with retaining it as DMW's canonical stored representation.

- CL-ONTO-023 — **yes**: the report's description of Turtle as a compact serialization capable of expressing a complete RDF graph matches the specification.

### LIT-015 — OWL Manchester syntax

**Citation:** Matthew Horridge and Peter F. Patel-Schneider, editors. *OWL 2 Web Ontology Language Manchester Syntax (Second Edition)*. W3C Working Group Note, 2012-12-11. [Official text](https://www.w3.org/TR/owl2-manchester-syntax/). Identity/URL: verified. Claim-support verdict: **partly**.

Manchester provides a readable frame-based syntax for OWL expressions. Its grammar and mappings make it useful as an additional rendering of restrictions. The document is a Working Group Note, not a W3C Recommendation. It also has representational limits; displaying an expression in Manchester does not establish a lossless rendering of every possible OWL ontology.

- CL-ONTO-024 — **partly**: calling it an official alternative OWL syntax is fair, but should preserve its Note status and avoid implying universal coverage or proven LLM/token superiority.

### LIT-016 — SHACL source cluster

**Citation:** Holger Knublauch and Dimitris Kontokostas, editors. *Shapes Constraint Language (SHACL)*. W3C Recommendation, 2017-07-20. [Official text](https://www.w3.org/TR/shacl/); [dated version](https://www.w3.org/TR/2017/REC-shacl-20170720/). Current-development comparison: Holger Knublauch, Thomas Bergwinkl, Yousouf Taghzouti and Jesse Wright, editors, *SHACL 1.2 Core*, W3C Working Draft, 2026-10-14. [Draft](https://www.w3.org/TR/shacl12-core/). Identity/URLs: verified. Claim-support verdict: **partly**.

SHACL validates a data graph against a shapes graph and returns a validation report. Targets select focus nodes. Constraints then test those nodes and their values. OWL consistency and SHACL conformance are different questions. The opened SHACL 1.2 document is a draft and names the 2017 text as the latest Recommendation. Relevant evidence: SHACL §§2.1.3, 3 and constraint components.

- CL-ONTO-025 — **yes**: the report correctly recommends separate SHACL conformance and OWL consistency checks.
- CL-ONTO-026 — **no**: its natural-language-card discussion treats a SHACL target as a validation condition. A target alone does not demand a property, reject a value or establish a violation. Constraints do that after target selection.

### LIT-017 — SPARQL source cluster

**Citation:** Steve Harris and Andy Seaborne, editors; Eric Prud'hommeaux, previous editor. *SPARQL 1.1 Query Language*. W3C Recommendation, 2013-03-21. [Official text](https://www.w3.org/TR/sparql11-query/). Current-development comparison: Olaf Hartig, Andy Seaborne, Ruben Taelman, Gregory Williams and Thomas Pellissier Tanon, editors. *SPARQL 1.2 Query Language*. W3C Working Draft, 2026-10-11. [Draft](https://www.w3.org/TR/sparql12-query/). Identity/URLs: verified. Claim-support verdict: **yes**.

SPARQL defines querying RDF through graph patterns and result forms such as SELECT and ASK. It can implement bounded ontology reads. A syntactically valid query does not ensure the intended entity, relation or completeness of evidence. LIMIT restricts returned solutions; it alone does not guarantee bounded query execution work. The opened 1.2 text remains a draft and identifies 1.1 as the latest Recommendation.

- CL-ONTO-027 — **yes**: SPARQL can serve as an internal query mechanism while the LLM uses narrower tools. Nothing in its standard requires exposing arbitrary queries to annotation agents.

### LIT-018 — RDF Schema

**Citation:** Dan Brickley and R. V. Guha, editors. *RDF Schema 1.1*. W3C Recommendation, 2014-02-25; document-status correction 2023-12-01. [Official text](https://www.w3.org/TR/rdf-schema/); [dated version](https://www.w3.org/TR/2014/REC-rdf-schema-20140225/). Identity/URLs: verified. Claim-support verdict: **yes**.

RDFS defines class, property, subclass, subproperty, domain, range, label and comment vocabulary. Domain and range statements have inferential meaning. Multiple domains do not create a union of alternatives. RDFS labels provide human-readable strings rather than globally unique term identity. These details matter when an ontology card lists several domains or when lexical matching selects a candidate.

- CL-ONTO-028 — **yes**: the report's use of `rdfs:label`, subclass links, domain and range is grounded in this vocabulary. A list of relevant properties must not be presented as an exhaustive permission list.

### LIT-019 — SKOS

**Citation:** Alistair Miles and Sean Bechhofer, editors. *SKOS Simple Knowledge Organization System Reference*. W3C Recommendation, 2009-08-18. [Official text](https://www.w3.org/TR/skos-reference/); [dated version](https://www.w3.org/TR/2009/REC-skos-reference-20090818/). Identity/URLs: verified. Claim-support verdict: **yes**.

SKOS specifies preferred, alternative and hidden labels, documentation properties including definitions, and semantic relations. Language tags allow multilingual lexical labels. These fields can support candidate discovery, but sharing a label does not establish that two IRIs are equivalent. SKOS broader/narrower relations must not silently become OWL subclass axioms.

- CL-ONTO-029 — **yes**: `skos:prefLabel`, `skos:altLabel` and definitions are appropriate fields for the report's lexical search. Search behavior and ranking still require an application contract.

### LIT-020 — RDF concepts source cluster

**Citation:** Richard Cyganiak, David Wood and Markus Lanthaler, editors. *RDF 1.1 Concepts and Abstract Syntax*. W3C Recommendation, 2014-02-25. [Official text](https://www.w3.org/TR/rdf11-concepts/). Current-development comparison: Olaf Hartig, Pierre-Antoine Champin and Andy Seaborne, editors; Gregg Kellogg, editor until 2025-09-06. *RDF 1.2 Concepts and Abstract Data Model*. W3C Candidate Recommendation Snapshot, 2026-04-07. [Snapshot](https://www.w3.org/TR/rdf12-concepts/). Identity/URLs: verified. Claim-support verdict: **yes**.

RDF defines graphs as triples whose terms include IRIs, literals and blank nodes. Serialization choices do not replace that abstract data model. The opened RDF 1.2 snapshot remains a Candidate Recommendation and lists RDF 1.1 as the latest Recommendation. This supports retaining explicit version support rather than silently interpreting new RDF features in an existing parser.

- CL-ONTO-030 — **yes**: the report's canonical RDF graph and directed triple-array distinction is sound if application cards preserve term types and references. Versioning and authority are DMW policies, not consequences of RDF syntax alone.

### LIT-021 — MCP structured tools

**Citation:** Model Context Protocol maintainers. *Model Context Protocol specification: Tools*, protocol version 2025-11-25. Official versioned specification; no individual author list stated. [Tools specification](https://modelcontextprotocol.io/specification/2025-11-25/server/tools). Identity/URL: verified. Claim-support verdict: **partly**.

MCP tools have declared input schemas and may declare output schemas. Structured results use `structuredContent`; for compatibility, a serialized text copy is recommended. Server-produced structured data is distinct from model-generated structured output. The protocol enables typed JSON cards, but does not determine ontology semantics or prove their superiority. This is the protocol reference to use over simplified descriptions in research papers.

- CL-ONTO-031 — **yes**: compact typed JSON responses fit MCP's structured-result mechanism and DMW's existing endpoint contract.
- CL-ONTO-032 — **partly**: the report's framing of JSON as the best default is implementation advice, not an empirical consequence of MCP or a demonstrated ranking of formats.

### LIT-022 — Sentence-BERT and sentence-transformers source cluster

**Citation:** Nils Reimers and Iryna Gurevych. *Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks*. EMNLP-IJCNLP 2019, Association for Computational Linguistics, November 2019. [Publisher record and abstract](https://aclanthology.org/D19-1410/). Implementation documentation: Sentence Transformers contributors, [usage documentation](https://sbert.net/docs/sentence_transformer/usage/usage.html), undated living docs retrieved 2026-10-19. Identity/URLs: verified. Claim-support verdict: **partly**.

Sentence-BERT produces sentence embeddings usable for similarity comparison. Sentence Transformers documents the local encoding flow. This establishes the method's identity and practical availability. It does not establish historical-language accuracy, suitable DMW model settings or a fixed hardware requirement. ToG's weaker SentenceBERT pruning result is a different experiment from v1's few-shot embedding flow.

- CL-ONTO-033 — **yes**: SentenceBERT is a real lightweight similarity alternative in the report's pruning discussion; ToG supplies the comparative numbers.
- CL-ONTO-034 — **partly**: CPU feasibility for a small term index is plausible, but depends on the selected checkpoint, workload and hardware. No latency or capacity measurement for DMW was supplied.

### LIT-023 — BM25

**Citation:** Stephen Robertson and Hugo Zaragoza. *The Probabilistic Relevance Framework: BM25 and Beyond*. *Foundations and Trends in Information Retrieval*, 2009; DOI 10.1561/1500000019. [Verified DOI and publisher abstract](https://doi.org/10.1561/1500000019). The current DOI landing page has inconsistent volume/page and copyright metadata; exact pagination is deliberately not asserted. Identity/URL: verified. Claim-support verdict: **yes**.

The publisher abstract identifies BM25 as a document-retrieval model derived from the probabilistic relevance framework. It discusses ranking, metadata and parameter optimization. This supports the named lexical-retrieval family, not an ontology entailment score. ToG, rather than this general review, supplies the report's BM25 pruning results. Only the publisher abstract was accessible; the original publisher full-text routes failed as recorded below.

- CL-ONTO-035 — **yes**: BM25 can rank lexical candidates; it does not itself determine OWL compatibility or substitute for validation.

### LIT-024 — LightRAG

**Citation:** Zirui Guo, Lianghao Xia, Yanhua Yu, Tu Ao and Chao Huang. *LightRAG: Simple and Fast Retrieval-Augmented Generation*. arXiv:2410.05779, first submitted 2024-10-08, v3 dated 2025-04-28. This entry cites the verified preprint. [Primary record and abstract](https://arxiv.org/abs/2410.05779). Identity/URL: verified. Claim-support verdict: **partly**.

LightRAG combines graph structures with retrieval and uses low- and high-level retrieval for different information needs. It is a real comparison family for graph-enhanced text retrieval. Its existence does not establish that the local haiu implementation is equivalent to this paper, that DMW already has a reproducible LightRAG baseline, or that a term-lookup skill will dominate it.

- CL-ONTO-036 — **partly**: the report's “existing Graph-RAG / LightRAG-like baseline” is a proposed evaluation arm. The paper's identity is verified; correspondence to DMW's actual baseline was not established.

### LIT-025 — Graph RAG

**Citation:** Darren Edge, Ha Trinh, Newman Cheng, Joshua Bradley, Alex Chao, Apurva Mody, Steven Truitt, Dasha Metropolitansky, Robert Osazuwa Ness and Jonathan Larson. *From Local to Global: A Graph RAG Approach to Query-Focused Summarization*. arXiv:2404.16130, first submitted 2024-04-24, v2 dated 2025-02-19. [Primary record and abstract](https://arxiv.org/abs/2404.16130). Identity/URL: verified. Claim-support verdict: **partly**.

This Graph RAG approach builds a graph and community summaries from source text to answer questions spanning a corpus. Its primary use case differs from checking a term against a canonical OWL TBox. “Graph-RAG” can also name a broader family. The report should distinguish this paper, LightRAG and the local implementation when defining baselines or discussing infrastructure cost.

- CL-ONTO-037 — **partly**: the report's architectural comparison is useful, but does not establish that all graph retrieval eagerly sends a large ontology subgraph or has worse evidence utilization.

### LIT-026 — OWL 2 Direct Semantics

**Citation:** Boris Motik, Peter F. Patel-Schneider and Bernardo Cuenca Grau, editors; Ian Horrocks, Bijan Parsia and Uli Sattler, contributors. *OWL 2 Web Ontology Language Direct Semantics (Second Edition)*. W3C Recommendation, 2012-12-11. [Official text](https://www.w3.org/TR/owl2-direct-semantics/); [dated version](https://www.w3.org/TR/2012/REC-owl2-direct-semantics-20121211/). Identity/URLs: verified. Claim-support verdict: **partly**.

Direct Semantics defines OWL 2 consistency, entailment and class-expression satisfiability. An ontology is consistent if it has a model; a class expression is satisfiable if some model gives it a nonempty extension. A consistent ontology can contain an unsatisfiable named class. These distinctions constrain what a deterministic validation endpoint may claim. Relevant evidence: §2.5, Inference Problems.

- CL-ONTO-038 — **yes**: separate consistency and newly unsatisfiable-class checks are justified; unknown explicit values do not automatically mean inconsistency.
- CL-ONTO-039 — **partly**: the report's flat `entailed / compatible / owl_inconsistent / shacl_violation / unknown_due_to_open_world` status list mixes independent dimensions. A result may be OWL-consistent and SHACL-nonconformant. Open-world semantics and engine timeout/unsupported features also need different reasons.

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

## Report conclusions and DMW comparison notes

The report recommends a small ontology lookup service. An agent searches terms, inspects exact cards, expands only needed relations, checks its proposal and stops when it has enough evidence or exhausts a budget. It prefers JSON envelopes, triples for small graph fragments and optional Manchester expressions. It separates canonical ontology reads from candidate retrieval and corpus evidence. It proposes task-specific evaluation against exact lookup, a small hybrid, eager slices and a graph-retrieval baseline.

The literature supports this direction as a design hypothesis. It does not select exact DMW budgets, tools or model settings. The strongest evidence is the repeated separation of discovery, evidence reading and reasoning; the strongest semantic requirement is to keep OWL inference separate from SHACL validation. GraSP-MCP adds direct tool-surface evidence, but remains a workshop study of SPARQL QA. All DMW performance and cost benefits remain untested.

Comparison references: [Johannes's supplied intent](../../sources/johannes-intent-2026-10-20.md), [processes P-8–P-15](../../components/processes.md), [vector search V-1–V-8](../../components/vector-search.md), [capabilities](../../components/capabilities.md), [threads T-4/T-5/T-14](../../components/threads.md), [connector CN-4/CN-5](../../components/connector.md), [MCP endpoint](../../components/mcp-endpoint.md), and [content D-9/D-15](../../components/content.md). ADR context: [0007 accepted](../../adr/0007-thread-log-and-agent-sessions.md); [0008 proposed](../../adr/0008-steps-and-workflows-as-pinned-definitions.md); [0015](../../adr/0015-tools-run-on-the-hosts-connector.md), [0016](../../adr/0016-skills-as-versioned-agent-skills.md), [0017](../../adr/0017-capabilities-as-discovered-facts.md) and [0018](../../adr/0018-curated-artifacts-and-local-derived-data.md), all marked proposed in the files read. Their supplied dates do not establish future approval. This comparison is with written design, not a verification of implementation.

### Lookup surface and representation

- **REC-ONTO-01 — agrees with the design.** Processes P-11 already defines iterative lookup as a versioned skill using search, term cards, bounded slices and usage reads. **Suggestion:** test and refine that skill before adding a separate ontology-agent subsystem (LIT-001–007).
- **REC-ONTO-02 — design differs (tool names and granularity).** The report proposes six tools; P-11 uses `search_ontology_terms`, `read_term_cards`, `read_ontology_slice` and `find_term_usage`, with existing checks. **Suggestion:** map report operations onto those contracts first; propose extra property-selection or validation tools only for measured gaps.
- **REC-ONTO-03 — new idea not yet covered.** Search should expose language, matched text/field, term kind and match type, with configurable annotation properties. D-15 currently names labels/IRIs and a smaller set of fields. **Suggestion:** assess alt-label, language and definition coverage while keeping scores explicitly retrieval scores (LIT-018–019).
- **REC-ONTO-04 — agrees with the design.** Batched `read_term_cards` already fits P-11 and the report's candidate comparison. **Suggestion:** expose selective detail and configurable batch/result limits; measure end-to-end savings rather than freeze the report's eight-card and token estimates (LIT-004, CL-ONTO-041).
- **REC-ONTO-05 — new idea not yet covered.** Relation and direction filters are more precise than the existing depth-based slice. **Suggestion:** evaluate optional filters while preserving complete restriction/list structures and explicit truncation (content D-15; LIT-001, LIT-020).
- **REC-ONTO-06 — new idea not yet covered.** Property cards can explain relevance through explicit domain, inherited axioms, restrictions and shape paths. **Suggestion:** report the basis and asserted/inferred provenance; never describe the list as a closed list of allowed properties (LIT-013, LIT-016, LIT-018).
- **REC-ONTO-07 — agrees with the design.** Typed JSON envelopes fit the MCP endpoint, and Turtle remains canonical storage in D-9. **Suggestion:** compare equivalent card/triple/Turtle renderings locally; offer Manchester as an optional supported rendering, retaining the source axioms (LIT-008, LIT-014–015, LIT-021).
- **REC-ONTO-08 — agrees with the design.** The report's bounded expert/debug SPARQL channel is compatible with the normal MCP surface omitting arbitrary execution. **Suggestion:** retain narrow annotation reads and internal checks; any broader read-only query channel needs a separate reviewed scope and resource bounds (LIT-005, LIT-017).

### Validation and provenance

- **REC-ONTO-09 — agrees with the design.** Johannes wants inconsistency blocked, while processes P-3 already puts SHACL, consistency, competency questions and unsatisfiable classes behind built-in checks. **Suggestion:** reuse that engine for proposed assertions and change sets instead of implementing reasoning inside an LLM (LIT-016, LIT-026).
- **REC-ONTO-10 — new idea not yet covered.** The sample `subject_class + property + object_class` input cannot validate arbitrary ABox shapes or datatype/value/cardinality constraints. **Suggestion:** distinguish schema-level compatibility from validation of concrete candidate triples with pinned data, shapes, imports and inference configuration.
- **REC-ONTO-11 — new idea not yet covered.** The report's single status loses independent results. **Suggestion:** return separate identifier, entailment, consistency, class-satisfiability and SHACL fields, plus `not_run`, timeout and unsupported-feature reasons; target selection must be explicit (LIT-016, LIT-026).
- **REC-ONTO-12 — agrees with the design.** Content versions, module references and tool calls already give provenance in content D-15, threads T-14 and ADR-0007. **Suggestion:** include the exact bound version, modules, renderer/check configuration and asserted/inferred origin in every lookup/check result.
- **REC-ONTO-13 — new idea not yet covered.** The report proposes opaque cursors with graph versions. **Suggestion:** bind cursors to stable ordering, filters and rendering/tool versions, and distinguish a paged result from a truncated axiom or a rejected oversized response (CL-ONTO-047).

### Controller, local work and retrieval

- **REC-ONTO-14 — agrees with the design.** Processes P-9/P-11 and the MCP endpoint already bound rounds, calls, results and slice depth. **Suggestion:** add a visible coverage checklist and explicit `needs_human` or budget-exhausted result; calibrate task-specific limits instead of adopting paper call counts as model facts.
- **REC-ONTO-15 — new idea not yet covered.** Normalized repeated-call detection, no-gain tracking and pagination-runaway detection add controller signals. **Suggestion:** make thresholds workflow configuration, count changed cursors and evidence, and allow a justified retry rather than treating every repeated call as a loop.
- **REC-ONTO-16 — design differs (where work runs).** The report puts deterministic work generally on the server; P-4/P-15 and ADR-0015 put reviewed item tools on the host while built-in checks remain server-owned. **Suggestion:** keep canonical reads/checks with their owning modules, but run embeddings and derived preprocessing locally and memoize immutable reads.
- **REC-ONTO-17 — agrees with the design.** Read caching by exact version, batching and lazy bodies fit P-15, ADR-0007 and ADR-0018. **Suggestion:** include tool/renderer versions in cache identities and record cache-served calls so local reuse preserves the full evidence log.
- **REC-ONTO-18 — design differs (rollout priority).** The report postpones embeddings until lexical lookup fails. Johannes explicitly requests retaining the v1 sentence-transformers embedding flow first. Vector-search V-4 currently emphasizes compatible embedding API routes. **Suggestion:** preserve and record the existing checkpoint, preprocessing and index behavior through a local adapter before testing an optional lexical-only ontology arm; do not silently replace it with an API model (LIT-022).
- **REC-ONTO-19 — agrees with the design.** Vector-search V-1/V-8 already supports term scopes and candidate equivalence ranking; LIT-022–023 support discovery, not semantic authority. **Suggestion:** keep a term-metadata index versioned by its source/renderer manifest, record any configured exact/lexical/hybrid fallback, and fetch exact axioms before accepting a candidate.
- **REC-ONTO-20 — agrees with the design.** Separate corpus evidence and ontology evidence fit typed scopes, versioned artifacts and exact document references. **Suggestion:** use corpus-example retrieval to support proposals, with original-text spans and source maps after abbreviation expansion; keep the ontology snapshot as the modelling reference.
- **REC-ONTO-21 — agrees with the design.** Capabilities and ADR-0017 reject hardcoded model facts. **Suggestion:** discover or explicitly assert model capabilities, dimension and route identity; record tokenizer and model observations for cost evaluation instead of shipping fixed paper-era model assumptions.

### Evaluation, proposals and decisions

- **REC-ONTO-22 — new idea not yet covered.** The report proposes a lookup gold evidence set and quality/cost experiment. **Suggestion:** compare preserved v1 retrieval, current lookup, optional hybrid and eager slices on frozen versions and the same actual route; include GraphRAG/LightRAG only as reproducible, clearly identified baselines (LIT-024–025).
- **REC-ONTO-23 — new idea not yet covered.** Proposed lookup measures are Recall@5/@10, MRR, needed-term recall, utilization, first-correct/sufficiency calls, redundancy, result tokens, latency and cost. **Suggestion:** report these with p50/p95 calls and latency, uncertainty and stratification by language, rarity, ambiguity and genuine ontology gaps; allow alternative valid evidence sets.
- **REC-ONTO-24 — agrees with the design.** Annotation grounding and quote checks complement existing `submit_annotations` anchoring and the separate modelling/extraction workflows Johannes requests. **Suggestion:** measure class/property IRI precision/recall/F1, relation direction, exact-version grounding, SHACL and OWL results separately, plus missing-term recall and false-new-term rate; verify every quoted span exists.
- **REC-ONTO-25 — agrees with the design.** Usage inspection, duplicate search and human review fit `find_term_usage`, change sets and Johannes's modelling intent. **Suggestion:** check affected axioms, consistency and newly unsatisfiable classes, then measure accept/minor-edit/major-edit/reject with reasons such as duplicate, wrong parent, scope or weak corpus evidence; lexical/dense near-duplicate detection remains a candidate signal.
- **REC-ONTO-26 — new idea not yet covered.** The report's adoption rule trades quality against context and infrastructure cost. **Suggestion:** predeclare acceptable annotation/proposal quality, gap recall and cost changes, then choose from the measured Pareto frontier; treat any larger Graph-RAG restoration as a separate proposal, never an automatic spec change.

These recommendations leave decisions with Johannes. The original reports and all component specifications remain unchanged. No container, image or build output was created; reclaimed scratch space is 0 bytes.
