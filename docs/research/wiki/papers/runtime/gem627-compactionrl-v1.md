---
key: "gem627-compactionrl-v1"
aliases: ["LIT-627"]
lit_ids: ["LIT-627"]
status: "skimmed"
read: "Exact v1 HTML and abstract; Hugging Face still presents v1 figures."
evidence_scope: "Exact v1 HTML and abstract; Hugging Face still presents v1 figures.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "paper"
tags: ["runtime"]
---
<!-- meta -->
# CompactionRL: Reinforcement Learning with Context Compaction for Long-Horizon Agents

**Yujiang Li, Zhenyu Hou, Yi Jing, Jie Tang, Yuxiao Dong** | arXiv preprint | 2026

**Full citation:** Yujiang Li, Zhenyu Hou, Yi Jing, Jie Tang, Yuxiao Dong. CompactionRL: Reinforcement Learning with Context Compaction for Long-Horizon Agents. arXiv:2607.05378v1, 2026-07-06. Preprint; no reviewed venue established.

No local open-access PDF recorded; this may be a document or software source. | https://huggingface.co/papers/2607.05378 | https://arxiv.org/html/2607.05378v1 | https://arxiv.org/abs/2607.05378v1

Key: `gem627-compactionrl-v1` | Area: `runtime` | Type: `paper`

LIT IDs: LIT-627

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2026-07-06",
  "identity_verified": true,
  "summary": "Version 1 jointly trains execution and summary generation. Its abstract reports 66.8% for GLM-4.5-Air and 56.0% for GLM-4.7-Flash on SWE-bench Verified. These are trained-policy results, not an inference-only DMW gain.",
  "claims": "| GEM-CL-SESSION-45 | The linked CompactionRL v2 reports Air 66.8%/+7.0 and Flash 56.0%/+5.5. | LIT-627/628 support v1; LIT-629 v2 Air is 66.4%/+6.6. Flash SWE result matches both. Training gains do not transfer automatically. | partly |",
  "support": "yes",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Exact v1 HTML and abstract; Hugging Face still presents v1 figures.",
  "evidence_scope": "Exact v1 HTML and abstract; Hugging Face still presents v1 figures.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-627 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Yujiang Li, Zhenyu Hou, Yi Jing, Jie Tang, Yuxiao Dong. CompactionRL: Reinforcement Learning with Context Compaction for Long-Horizon Agents. arXiv:2607.05378v1, 2026-07-06. Preprint; no reviewed venue established.

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

Version 1 jointly trains execution and summary generation. Its abstract reports 66.8% for GLM-4.5-Air and 56.0% for GLM-4.7-Flash on SWE-bench Verified. These are trained-policy results, not an inference-only DMW gain.

### Checks, version and read scope

Exact v1 HTML and abstract; Hugging Face still presents v1 figures.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-45 | The linked CompactionRL v2 reports Air 66.8%/+7.0 and Flash 56.0%/+5.5. | LIT-627/628 support v1; LIT-629 v2 Air is 66.4%/+6.6. Flash SWE result matches both. Training gains do not transfer automatically. | partly |

### Numbers and setup limits

Version 1 jointly trains execution and summary generation. Its abstract reports 66.8% for GLM-4.5-Air and 56.0% for GLM-4.7-Flash on SWE-bench Verified.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for CompactionRL: Reinforcement Learning with Context Compaction for Long-Horizon Agents evidence within [[Sessions caching and compaction]]. These are trained-policy results, not an inference-only DMW gain.

### Ours vs theirs

These are trained-policy results, not an inference-only DMW gain. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? These are trained-policy results, not an inference-only DMW gain.

Related source identities: [[gem628-compactionrl-commentary|LIT-628]], [[gem629-compactionrl-v2|LIT-629]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
