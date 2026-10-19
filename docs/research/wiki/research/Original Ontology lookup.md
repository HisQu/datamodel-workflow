# Original Ontology lookup

[[00 Index]] · [[Ontology lookup]] · [[Gemini Ontology lookup]]

[Supplied original report](../../2026-10-20-gpt6-pro/ontology-lookup.md)

Checked 2026-10-19. The 2026-10-20 directory is a supplied source label. These authored audits independently resolve original attributions; opaque original citation markers do not recover an original browser snapshot.

## Conclusions

Bounded ontology discovery and exact reads are useful. KGQA results do not establish TBox annotation quality, a universal depth bound or the proposed DMW performance. Keep formal checks and provenance explicit.

## Audits and corrections

[Completed authored audit: kg-agents-and-ontology-retrieval](../../literature/kg-agents-and-ontology-retrieval.md)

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

## Counting and source provenance

26 original source records. Independent report-claim denominator: 47; yes 29, partly 9, no 1, not verifiable 8. The vector report combines 40 embedding/index claims and 16 normalization claims from its two non-overlapping audits. These claim units are separate from source-bundle verdicts.

[[sun2024thinkgraph|LIT-001]], [[jiang2023structgpt|LIT-002]], [[luo2024reasoninggraphs|LIT-003]], [[ma2025thinkgraph2|LIT-004]], [[tahmid2026graspmcp|LIT-005]], [[dobriy2026agenticsparql|LIT-006]], [[sibndsparqlmcp|LIT-007]], [[fatemi2024talkgraph|LIT-008]], [[khorshidi2025odke|LIT-009]], [[caufield2023spirescluster|LIT-010]], [[qin2024toolllm|LIT-011]], [[patil2023gorilla|LIT-012]], [[w3c2012owlprimer|LIT-013]], [[w3c2014turtle|LIT-014]], [[w3c2012manchester|LIT-015]], [[w3c2017shaclcluster|LIT-016]], [[w3c2013sparqlcluster|LIT-017]], [[w3c2014rdfs|LIT-018]], [[w3c2009skos|LIT-019]], [[w3c2014rdfconceptscluster|LIT-020]], [[mcp2025structuredtools|LIT-021]], [[reimers2019sbertcluster|LIT-022]], [[robertson2009bm25|LIT-023]], [[guo2024lightrag|LIT-024]], [[edge2024graphrag|LIT-025]], [[w3c2012directsemantics|LIT-026]]

Later claim attributions and corrections are preserved in the linked Gemini note and appended source-note sections. They do not replace these original claims.

[Research index](../../index.md) · [Implications for DMW](../../implications-for-dmw.md)
