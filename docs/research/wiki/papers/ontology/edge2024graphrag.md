---
key: edge2024graphrag
aliases: ["LIT-025"]
lit_ids: ["LIT-025"]
status: skimmed
relevance: useful
dmw: ["P-11", "D-9", "D-15", "V-8"]
read: "Primary record and abstract only"
evidence_scope: "Primary record and abstract only; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: paper
tags: ["ontology"]
---
<!-- meta -->
# From Local to Global: A Graph RAG Approach to Query-Focused Summarization

**Darren Edge, Ha Trinh, Newman Cheng, Joshua Bradley, Alex Chao, Apurva Mody, Steven Truitt, Dasha Metropolitansky, Robert Osazuwa Ness, Jonathan Larson** · arXiv preprint · 2024

**Full citation:** Darren Edge, Ha Trinh, Newman Cheng, Joshua Bradley, Alex Chao, Apurva Mody, Steven Truitt, Dasha Metropolitansky, Robert Osazuwa Ness and Jonathan Larson. *From Local to Global: A Graph RAG Approach to Query-Focused Summarization*. arXiv:2404.16130, first submitted 2024-04-24, v2 dated 2025-02-19. [Primary record and abstract](https://arxiv.org/abs/2404.16130). Identity/URL: verified. Claim-support verdict: **partly**.

Primary evidence: [source 1](https://arxiv.org/abs/2404.16130)

Stable key: `edge2024graphrag` · LIT aliases: LIT-025 · Area: `ontology`
<!-- /meta -->

## Claims

Origin: [LIT-025 in the completed audit](../../../literature/kg-agents-and-ontology-retrieval.md#lit-025--graph-rag). Report: [supplied original](../../../2026-10-20-gpt6-pro/ontology-lookup.md). Identity: verified. Source-bundle support: **partly**. Audit checked: **2026-10-19**.

**Audit citation:** Darren Edge, Ha Trinh, Newman Cheng, Joshua Bradley, Alex Chao, Apurva Mody, Steven Truitt, Dasha Metropolitansky, Robert Osazuwa Ness and Jonathan Larson. *From Local to Global: A Graph RAG Approach to Query-Focused Summarization*. arXiv:2404.16130, first submitted 2024-04-24, v2 dated 2025-02-19. [Primary record and abstract](https://arxiv.org/abs/2404.16130). Identity/URL: verified. Claim-support verdict: **partly**.

- CL-ONTO-037 — **partly**: the report's architectural comparison is useful, but does not establish that all graph retrieval eagerly sends a large ontology subgraph or has worse evidence utilization.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

This Graph RAG approach builds a graph and community summaries from source text to answer questions spanning a corpus. Its primary use case differs from checking a term against a canonical OWL TBox. “Graph-RAG” can also name a broader family. The report should distinguish this paper, LightRAG and the local implementation when defining baselines or discussing infrastructure cost.

## For DMW

Design references: `P-11`, `D-9`, `D-15`, `V-8`. Topic: [[Ontology lookup]].

This Graph RAG approach builds a graph and community summaries from source text to answer questions spanning a corpus. Its primary use case differs from checking a term against a canonical OWL TBox. “Graph-RAG” can also name a broader family. The report should distinguish this paper, LightRAG and the local implementation when defining baselines or discussing infrastructure cost.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-ONTO-22 — new idea not yet covered.** The report proposes a lookup gold evidence set and quality/cost experiment. **Suggestion:** compare preserved v1 retrieval, current lookup, optional hybrid and eager slices on frozen versions and the same actual route; include GraphRAG/LightRAG only as reproducible, clearly identified baselines (LIT-024–025).

## Open questions

Evidence gap: This Graph RAG approach builds a graph and community summaries from source text to answer questions spanning a corpus. Its primary use case differs from checking a term against a canonical OWL TBox. “Graph-RAG” can also name a broader family. The report should distinguish this paper, LightRAG and the local implementation when defining baselines or discussing infrastructure cost.

Reading status: **skimmed**. Coverage: Primary record and abstract only. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-025 · Ontology lookup

[[Gemini Ontology lookup]] · [Completed source audit](../../../literature/gemini/ontology-lookup.md) · [Captured report](../../../2026-10-20-gemini/agentic-ontology-lookup.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Reuse LIT-025: Darren Edge, Ha Trinh, Newman Cheng, Joshua Bradley, Alex Chao, Apurva Mody, Steven Truitt, Dasha Metropolitansky, Robert Osazuwa Ness and Jonathan Larson. From Local to Global: A Graph RAG Approach to Query-Focused Summarization. arXiv:2404.16130v2, 2025-02-19.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The paper builds entity graphs and community summaries for corpus-wide questions. That differs from authoritative OWL-term lookup. A DMW cost/quality comparison requires a named reproducible baseline, not a blanket GraphRAG label.

### Checks, version and read scope

Primary abstract reopened.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Verdict | Correction / evidence limit | Sources |
|---|---|---|---|
| <a id="gem-cl-onto-001"></a>GEM-CL-ONTO-001 | **not verifiable** | §1’s three-generation, field-wide shift is not established by selected examples. No representative trend study was supplied. | [LIT-180](https://openreview.net/pdf?id=7MVoH9Y3mi), [LIT-181](https://aclanthology.org/2025.acl-long.468.pdf), [LIT-199](https://proceedings.neurips.cc/paper_files/paper/2025/file/b33ad9d46ab2a23b6783d954121d26e3-Paper-Conference.pdf), [LIT-249](https://jshun.csail.mit.edu/Reknos.pdf), [LIT-002](https://arxiv.org/abs/2305.09645), [LIT-003](https://arxiv.org/abs/2310.01061), [LIT-024](https://arxiv.org/abs/2410.05779), [LIT-025](https://arxiv.org/abs/2404.16130) |
| <a id="gem-cl-onto-081"></a>GEM-CL-ONTO-081 | **no** | Agentic lookup does not itself eliminate index synchronization drift, guarantee proofs for every annotation or remove all hardware constraints. The proposed hybrid still has derived indexes. | [LIT-228](https://github.com/fabio-rovai/open-ontologies), [LIT-024](https://arxiv.org/abs/2410.05779), [LIT-025](https://arxiv.org/abs/2404.16130) |
| <a id="gem-cl-onto-100"></a>GEM-CL-ONTO-100 | **not verifiable** | At most 3.5 calls/4,000 tokens per document and 60–80% savings against GraphRAG were not tested on a shared DMW baseline. | [LIT-193](https://arxiv.org/html/2501.14300v1), [LIT-227](https://www.cambridge.org/core/journals/knowledge-engineering-review/article/automating-agentic-collaborative-ontology-engineering-with-roleplaying-simulation-of-llmpowered-agents-and-rag-technology/C4DFC9BD18020226B4CC763BE7056659), [LIT-024](https://arxiv.org/abs/2410.05779), [LIT-025](https://arxiv.org/abs/2404.16130) |

### Numbers and setup limits

A DMW cost/quality comparison requires a named reproducible baseline, not a blanket GraphRAG label.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for From Local to Global: A Graph RAG Approach to Query-Focused Summarization evidence within [[Ontology lookup]]. A DMW cost/quality comparison requires a named reproducible baseline, not a blanket GraphRAG label.

### Ours vs theirs

A DMW cost/quality comparison requires a named reproducible baseline, not a blanket GraphRAG label. The report-level comparison and advisory recommendations are in [[Gemini Ontology lookup]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? A DMW cost/quality comparison requires a named reproducible baseline, not a blanket GraphRAG label.

Related source identities: [[jiang2023structgpt|LIT-002]], [[luo2024reasoninggraphs|LIT-003]], [[guo2024lightrag|LIT-024]], [[gem180-agentic-tool-knowledge-graphs|LIT-180]], [[gem181-kg-agent|LIT-181]], [[gem193-fasttog-paper-and-repository-cluster|LIT-193]], [[gem199-deliberation-on-priors|LIT-199]], [[gem227-collaborative-role-playing-ontology-engineering|LIT-227]], [[gem228-open-ontologies-official-implementation|LIT-228]], [[gem249-reknos-misidentified-as-a-different-framework|LIT-249]].
