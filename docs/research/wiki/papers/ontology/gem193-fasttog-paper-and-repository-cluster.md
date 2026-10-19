---
key: "gem193-fasttog-paper-and-repository-cluster"
aliases: ["LIT-193"]
lit_ids: ["LIT-193"]
status: "skimmed"
read: "Method, temperature settings and accuracy Tables 1–2; abstract and repository opened."
evidence_scope: "Method, temperature settings and accuracy Tables 1–2; abstract and repository opened.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "mixed_source_cluster"
tags: ["ontology"]
---
<!-- meta -->
# Fast Think-on-Graph: Wider, Deeper and Faster Reasoning of Large Language Model on Knowledge Graph

**Xujian Liang, Zhaoquan Gu** | arXiv preprint | 2025

**Full citation:** Xujian Liang and Zhaoquan Gu. Fast Think-on-Graph: Wider, Deeper and Faster Reasoning of Large Language Model on Knowledge Graph. arXiv:2501.14300v1, 2025-01-24. Official linked code, retrieved 2026-10-19; old dosonleung URL redirects to sherlockl01/FastToG.

No local open-access PDF recorded; this may be a document or software source. | https://arxiv.org/html/2501.14300v1

Key: `gem193-fasttog-paper-and-repository-cluster` | Area: `ontology` | Type: `mixed_source_cluster`

LIT IDs: LIT-193

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2025-01-24",
  "identity_verified": true,
  "summary": "FastToG performs local community search with coarse and language-model pruning. It reports better efficiency in KGQA. Its CWQ table gives 45.0 versus 42.9 for the small-model configuration; the prose’s 4.4% statement is not that CWQ difference. A community-to-text component also uses a trained T5 model.",
  "claims": "| <a id=\"gem-cl-onto-030\"></a>GEM-CL-ONTO-030 | **no** | FastToG’s small-model CWQ table is 45.0 versus 42.9, a 2.1-point gap. Its prose’s 4.4% must not be relabeled a CWQ result. | [LIT-193](https://arxiv.org/html/2501.14300v1) |\n| <a id=\"gem-cl-onto-032\"></a>GEM-CL-ONTO-032 | **yes** | FastToG uses coarse/fine pruning and temperatures 0.4/0.1 for pruning/reasoning. These are experiment settings, not DMW defaults. | [LIT-193](https://arxiv.org/html/2501.14300v1) |\n| <a id=\"gem-cl-onto-100\"></a>GEM-CL-ONTO-100 | **not verifiable** | At most 3.5 calls/4,000 tokens per document and 60–80% savings against GraphRAG were not tested on a shared DMW baseline. | [LIT-193](https://arxiv.org/html/2501.14300v1), [LIT-227](https://www.cambridge.org/core/journals/knowledge-engineering-review/article/automating-agentic-collaborative-ontology-engineering-with-roleplaying-simulation-of-llmpowered-agents-and-rag-technology/C4DFC9BD18020226B4CC763BE7056659), [LIT-024](https://arxiv.org/abs/2410.05779), [LIT-025](https://arxiv.org/abs/2404.16130) |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Method, temperature settings and accuracy Tables 1–2; abstract and repository opened.",
  "evidence_scope": "Method, temperature settings and accuracy Tables 1–2; abstract and repository opened.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-193 · Ontology lookup

[[Gemini Ontology lookup]] · [Completed source audit](../../../literature/gemini/ontology-lookup.md) · [Captured report](../../../2026-10-20-gemini/agentic-ontology-lookup.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Xujian Liang and Zhaoquan Gu. Fast Think-on-Graph: Wider, Deeper and Faster Reasoning of Large Language Model on Knowledge Graph. arXiv:2501.14300v1, 2025-01-24. Official linked code, retrieved 2026-10-19; old dosonleung URL redirects to sherlockl01/FastToG.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

FastToG performs local community search with coarse and language-model pruning. It reports better efficiency in KGQA. Its CWQ table gives 45.0 versus 42.9 for the small-model configuration; the prose’s 4.4% statement is not that CWQ difference. A community-to-text component also uses a trained T5 model.

### Checks, version and read scope

Method, temperature settings and accuracy Tables 1–2; abstract and repository opened.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Verdict | Correction / evidence limit | Sources |
|---|---|---|---|
| <a id="gem-cl-onto-030"></a>GEM-CL-ONTO-030 | **no** | FastToG’s small-model CWQ table is 45.0 versus 42.9, a 2.1-point gap. Its prose’s 4.4% must not be relabeled a CWQ result. | [LIT-193](https://arxiv.org/html/2501.14300v1) |
| <a id="gem-cl-onto-032"></a>GEM-CL-ONTO-032 | **yes** | FastToG uses coarse/fine pruning and temperatures 0.4/0.1 for pruning/reasoning. These are experiment settings, not DMW defaults. | [LIT-193](https://arxiv.org/html/2501.14300v1) |
| <a id="gem-cl-onto-100"></a>GEM-CL-ONTO-100 | **not verifiable** | At most 3.5 calls/4,000 tokens per document and 60–80% savings against GraphRAG were not tested on a shared DMW baseline. | [LIT-193](https://arxiv.org/html/2501.14300v1), [LIT-227](https://www.cambridge.org/core/journals/knowledge-engineering-review/article/automating-agentic-collaborative-ontology-engineering-with-roleplaying-simulation-of-llmpowered-agents-and-rag-technology/C4DFC9BD18020226B4CC763BE7056659), [LIT-024](https://arxiv.org/abs/2410.05779), [LIT-025](https://arxiv.org/abs/2404.16130) |

### Numbers and setup limits

Its CWQ table gives 45.0 versus 42.9 for the small-model configuration; the prose’s 4.4% statement is not that CWQ difference. A community-to-text component also uses a trained T5 model.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Fast Think-on-Graph: Wider, Deeper and Faster Reasoning of Large Language Model on Knowledge Graph evidence within [[Ontology lookup]]. Its CWQ table gives 45.0 versus 42.9 for the small-model configuration; the prose’s 4.4% statement is not that CWQ difference.

### Ours vs theirs

Its CWQ table gives 45.0 versus 42.9 for the small-model configuration; the prose’s 4.4% statement is not that CWQ difference. The report-level comparison and advisory recommendations are in [[Gemini Ontology lookup]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Its CWQ table gives 45.0 versus 42.9 for the small-model configuration; the prose’s 4.4% statement is not that CWQ difference.

Related source identities: [[guo2024lightrag|LIT-024]], [[edge2024graphrag|LIT-025]], [[gem227-collaborative-role-playing-ontology-engineering|LIT-227]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
