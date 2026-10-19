---
key: "gem582-zylos-context-compaction-review"
aliases: ["LIT-582"]
lit_ids: ["LIT-582"]
status: "skimmed"
read: "Executive Summary and strategies; secondary review, not a DMW experiment."
evidence_scope: "Executive Summary and strategies; secondary review, not a DMW experiment.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["runtime"]
---
<!-- meta -->
# Agent Context Compaction for Long-Running Sessions: Techniques and Tradeoffs

**Zylos Research** | Zylos, 2026-04-21 | 2026

**Full citation:** Zylos Research. Agent Context Compaction for Long-Running Sessions: Techniques and Tradeoffs. Zylos, 2026-04-21. No individual byline established.

No local open-access PDF recorded; this may be a document or software source. | https://zylos.ai/research/2026-04-21-agent-context-compaction-long-running-sessions/

Key: `gem582-zylos-context-compaction-review` | Area: `runtime` | Type: `document`

LIT IDs: LIT-582

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2026-04-21",
  "identity_verified": true,
  "summary": "This secondary review surveys summarization, external memory and retrieval. Its quadratic-cost argument applies to repeated growing input. It does not establish a universal workload ratio or DMW latency.",
  "claims": "| GEM-CL-SESSION-46 | 100:1 input/output, quadratic replay growth and 96% file output routinely characterize long-running agents. | LIT-582/583 give secondary examples. O(N²) is conditional on repeated linearly growing context; no universal workload distribution verified. | partly |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Executive Summary and strategies; secondary review, not a DMW experiment.",
  "evidence_scope": "Executive Summary and strategies; secondary review, not a DMW experiment.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-582 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Zylos Research. Agent Context Compaction for Long-Running Sessions: Techniques and Tradeoffs. Zylos, 2026-04-21. No individual byline established.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

This secondary review surveys summarization, external memory and retrieval. Its quadratic-cost argument applies to repeated growing input. It does not establish a universal workload ratio or DMW latency.

### Checks, version and read scope

Executive Summary and strategies; secondary review, not a DMW experiment.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-46 | 100:1 input/output, quadratic replay growth and 96% file output routinely characterize long-running agents. | LIT-582/583 give secondary examples. O(N²) is conditional on repeated linearly growing context; no universal workload distribution verified. | partly |

### Numbers and setup limits

This secondary review surveys summarization, external memory and retrieval. Its quadratic-cost argument applies to repeated growing input. It does not establish a universal workload ratio or DMW latency.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Agent Context Compaction for Long-Running Sessions: Techniques and Tradeoffs evidence within [[Sessions caching and compaction]]. It does not establish a universal workload ratio or DMW latency.

### Ours vs theirs

It does not establish a universal workload ratio or DMW latency. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It does not establish a universal workload ratio or DMW latency.

Related source identities: [[gem583-context-engineering-production-advice|LIT-583]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
