---
key: "gem181-kg-agent"
aliases: ["LIT-181"]
lit_ids: ["LIT-181"]
status: "skimmed"
read: "Publisher PDF, abstract, method, efficiency analysis and result tables; arXiv identity record."
evidence_scope: "Publisher PDF, abstract, method, efficiency analysis and result tables; arXiv identity record.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "paper"
tags: ["ontology"]
---
<!-- meta -->
# KG-Agent: An Efficient Autonomous Agent Framework for Complex Reasoning over Knowledge Graph

**Jinhao Jiang, Kun Zhou, Wayne Xin Zhao, Yang Song, Chen Zhu, Hengshu Zhu, Ji-Rong Wen** | ACL 2025 | 2025

**Full citation:** Jinhao Jiang, Kun Zhou, Wayne Xin Zhao, Yang Song, Chen Zhu, Hengshu Zhu and Ji-Rong Wen. KG-Agent: An Efficient Autonomous Agent Framework for Complex Reasoning over Knowledge Graph. ACL 2025, volume 1, pp. 9505–9523; arXiv:2402.11163 first submitted 2024-02-17.

No local open-access PDF recorded; this may be a document or software source. | https://aclanthology.org/2025.acl-long.468.pdf

Key: `gem181-kg-agent` | Area: `ontology` | Type: `paper`

LIT IDs: LIT-181

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2024-02-17",
  "identity_verified": true,
  "summary": "A tuned LLaMA2-7B agent uses an executor, memory and extraction/filtering/logic tools. It reports threefold inference speed over StructGPT. Its 7.5% relative CWQ F1 gain is against ReasoningLM. This supports iterative interfaces; it does not isolate tool granularity as the cause of all gains.",
  "claims": "| <a id=\"gem-cl-onto-001\"></a>GEM-CL-ONTO-001 | **not verifiable** | §1’s three-generation, field-wide shift is not established by selected examples. No representative trend study was supplied. | [LIT-180](https://openreview.net/pdf?id=7MVoH9Y3mi), [LIT-181](https://aclanthology.org/2025.acl-long.468.pdf), [LIT-199](https://proceedings.neurips.cc/paper_files/paper/2025/file/b33ad9d46ab2a23b6783d954121d26e3-Paper-Conference.pdf), [LIT-249](https://jshun.csail.mit.edu/Reknos.pdf), [LIT-002](https://arxiv.org/abs/2305.09645), [LIT-003](https://arxiv.org/abs/2310.01061), [LIT-024](https://arxiv.org/abs/2410.05779), [LIT-025](https://arxiv.org/abs/2404.16130) |\n| <a id=\"gem-cl-onto-016\"></a>GEM-CL-ONTO-016 | **yes** | KG-Agent reports threefold inference speed over StructGPT in its tested setting; it tunes a 7B model. | [LIT-181](https://aclanthology.org/2025.acl-long.468.pdf) |\n| <a id=\"gem-cl-onto-017\"></a>GEM-CL-ONTO-017 | **partly** | KG-Agent’s 7.5% relative CWQ F1 comparison is against ReasoningLM. Attributing it solely to unified tool definitions overstates causality. | [LIT-181](https://aclanthology.org/2025.acl-long.468.pdf) |\n| <a id=\"gem-cl-onto-018\"></a>GEM-CL-ONTO-018 | **not verifiable** | The cited works do not establish tool granularity as the primary determinant of all agent stability, or prove overload from every multi-tool design. | [LIT-180](https://openreview.net/pdf?id=7MVoH9Y3mi), [LIT-181](https://aclanthology.org/2025.acl-long.468.pdf), [LIT-190](https://arxiv.org/html/2407.11417v2), [LIT-205](https://www.reddit.com/r/mcp/comments/1ooqeqy/mcp_tool_descriptions_best_practices/) |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Publisher PDF, abstract, method, efficiency analysis and result tables; arXiv identity record.",
  "evidence_scope": "Publisher PDF, abstract, method, efficiency analysis and result tables; arXiv identity record.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-181 · Ontology lookup

[[Gemini Ontology lookup]] · [Completed source audit](../../../literature/gemini/ontology-lookup.md) · [Captured report](../../../2026-10-20-gemini/agentic-ontology-lookup.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Jinhao Jiang, Kun Zhou, Wayne Xin Zhao, Yang Song, Chen Zhu, Hengshu Zhu and Ji-Rong Wen. KG-Agent: An Efficient Autonomous Agent Framework for Complex Reasoning over Knowledge Graph. ACL 2025, volume 1, pp. 9505–9523; arXiv:2402.11163 first submitted 2024-02-17.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

A tuned LLaMA2-7B agent uses an executor, memory and extraction/filtering/logic tools. It reports threefold inference speed over StructGPT. Its 7.5% relative CWQ F1 gain is against ReasoningLM. This supports iterative interfaces; it does not isolate tool granularity as the cause of all gains.

### Checks, version and read scope

Publisher PDF, abstract, method, efficiency analysis and result tables; arXiv identity record.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Verdict | Correction / evidence limit | Sources |
|---|---|---|---|
| <a id="gem-cl-onto-001"></a>GEM-CL-ONTO-001 | **not verifiable** | §1’s three-generation, field-wide shift is not established by selected examples. No representative trend study was supplied. | [LIT-180](https://openreview.net/pdf?id=7MVoH9Y3mi), [LIT-181](https://aclanthology.org/2025.acl-long.468.pdf), [LIT-199](https://proceedings.neurips.cc/paper_files/paper/2025/file/b33ad9d46ab2a23b6783d954121d26e3-Paper-Conference.pdf), [LIT-249](https://jshun.csail.mit.edu/Reknos.pdf), [LIT-002](https://arxiv.org/abs/2305.09645), [LIT-003](https://arxiv.org/abs/2310.01061), [LIT-024](https://arxiv.org/abs/2410.05779), [LIT-025](https://arxiv.org/abs/2404.16130) |
| <a id="gem-cl-onto-016"></a>GEM-CL-ONTO-016 | **yes** | KG-Agent reports threefold inference speed over StructGPT in its tested setting; it tunes a 7B model. | [LIT-181](https://aclanthology.org/2025.acl-long.468.pdf) |
| <a id="gem-cl-onto-017"></a>GEM-CL-ONTO-017 | **partly** | KG-Agent’s 7.5% relative CWQ F1 comparison is against ReasoningLM. Attributing it solely to unified tool definitions overstates causality. | [LIT-181](https://aclanthology.org/2025.acl-long.468.pdf) |
| <a id="gem-cl-onto-018"></a>GEM-CL-ONTO-018 | **not verifiable** | The cited works do not establish tool granularity as the primary determinant of all agent stability, or prove overload from every multi-tool design. | [LIT-180](https://openreview.net/pdf?id=7MVoH9Y3mi), [LIT-181](https://aclanthology.org/2025.acl-long.468.pdf), [LIT-190](https://arxiv.org/html/2407.11417v2), [LIT-205](https://www.reddit.com/r/mcp/comments/1ooqeqy/mcp_tool_descriptions_best_practices/) |

### Numbers and setup limits

A tuned LLaMA2-7B agent uses an executor, memory and extraction/filtering/logic tools. Its 7.5% relative CWQ F1 gain is against ReasoningLM.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for KG-Agent: An Efficient Autonomous Agent Framework for Complex Reasoning over Knowledge Graph evidence within [[Ontology lookup]]. A tuned LLaMA2-7B agent uses an executor, memory and extraction/filtering/logic tools.

### Ours vs theirs

This supports iterative interfaces; it does not isolate tool granularity as the cause of all gains. The report-level comparison and advisory recommendations are in [[Gemini Ontology lookup]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? This supports iterative interfaces; it does not isolate tool granularity as the cause of all gains.

Related source identities: [[jiang2023structgpt|LIT-002]], [[luo2024reasoninggraphs|LIT-003]], [[guo2024lightrag|LIT-024]], [[edge2024graphrag|LIT-025]], [[gem180-agentic-tool-knowledge-graphs|LIT-180]], [[gem190-spinach|LIT-190]], [[gem199-deliberation-on-priors|LIT-199]], [[gem205-tool-description-forum-post|LIT-205]], [[gem249-reknos-misidentified-as-a-different-framework|LIT-249]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
