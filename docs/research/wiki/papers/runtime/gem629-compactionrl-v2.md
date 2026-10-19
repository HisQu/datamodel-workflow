---
key: "gem629-compactionrl-v2"
aliases: ["LIT-629"]
lit_ids: ["LIT-629"]
status: "skimmed"
read: "Exact v2 abstract, §3 reconstruction and results; metadata confirms revision date."
evidence_scope: "Exact v2 abstract, §3 reconstruction and results; metadata confirms revision date.; imported from the completed Gemini audit; no new primary reading by this integration."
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

**Full citation:** Yujiang Li, Zhenyu Hou, Yi Jing, Jie Tang, Yuxiao Dong. CompactionRL: Reinforcement Learning with Context Compaction for Long-Horizon Agents. arXiv:2607.05378v2, revised 2026-10-01; first submitted 2026-07-06. Preprint.

No local open-access PDF recorded; this may be a document or software source. | https://arxiv.org/html/2607.05378v2 | https://arxiv.org/abs/2607.05378v2

Key: `gem629-compactionrl-v2` | Area: `runtime` | Type: `paper`

LIT IDs: LIT-629

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2026-10-01",
  "identity_verified": true,
  "summary": "Version 2 revises GLM-4.5-Air to 66.4% with a 6.6-point gain. GLM-4.7-Flash remains 56.0% on SWE-bench Verified. The paper studies training with compacted rollouts and preserves a short recent tail.",
  "claims": "| GEM-CL-SESSION-45 | The linked CompactionRL v2 reports Air 66.8%/+7.0 and Flash 56.0%/+5.5. | LIT-627/628 support v1; LIT-629 v2 Air is 66.4%/+6.6. Flash SWE result matches both. Training gains do not transfer automatically. | partly |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Exact v2 abstract, §3 reconstruction and results; metadata confirms revision date.",
  "evidence_scope": "Exact v2 abstract, §3 reconstruction and results; metadata confirms revision date.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-629 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Yujiang Li, Zhenyu Hou, Yi Jing, Jie Tang, Yuxiao Dong. CompactionRL: Reinforcement Learning with Context Compaction for Long-Horizon Agents. arXiv:2607.05378v2, revised 2026-10-01; first submitted 2026-07-06. Preprint.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Version 2 revises GLM-4.5-Air to 66.4% with a 6.6-point gain. GLM-4.7-Flash remains 56.0% on SWE-bench Verified. The paper studies training with compacted rollouts and preserves a short recent tail.

### Checks, version and read scope

Exact v2 abstract, §3 reconstruction and results; metadata confirms revision date.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-45 | The linked CompactionRL v2 reports Air 66.8%/+7.0 and Flash 56.0%/+5.5. | LIT-627/628 support v1; LIT-629 v2 Air is 66.4%/+6.6. Flash SWE result matches both. Training gains do not transfer automatically. | partly |

### Numbers and setup limits

Version 2 revises GLM-4.5-Air to 66.4% with a 6.6-point gain. GLM-4.7-Flash remains 56.0% on SWE-bench Verified.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for CompactionRL: Reinforcement Learning with Context Compaction for Long-Horizon Agents evidence within [[Sessions caching and compaction]]. Version 2 revises GLM-4.5-Air to 66.4% with a 6.6-point gain.

### Ours vs theirs

The paper studies training with compacted rollouts and preserves a short recent tail. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? The paper studies training with compacted rollouts and preserves a short recent tail.

Related source identities: [[gem627-compactionrl-v1|LIT-627]], [[gem628-compactionrl-commentary|LIT-628]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
