---
key: "gem615-minio-prompt-cache-explanation"
aliases: ["LIT-615"]
lit_ids: ["LIT-615"]
status: "skimmed"
read: "Prefill, TTFT and distributed cache explanation."
evidence_scope: "Prefill, TTFT and distributed cache explanation.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["runtime"]
---
<!-- meta -->
# Prompt Caching: Stop Paying GPUs to Read the Same Prompt Twice

**Dileeshvar Radhakrishnan** | MinIO blog, 2026-08-27 | 2026

**Full citation:** Dileeshvar Radhakrishnan. Prompt Caching: Stop Paying GPUs to Read the Same Prompt Twice. MinIO blog, 2026-08-27. Page title also says Prompt Caching, Explained: KV Cache Reuse at Fleet Scale.

No local open-access PDF recorded; this may be a document or software source. | https://www.min.io/blog/prompt-caching-stop-paying-gpus-to-read-the-same-prompt-twice

Key: `gem615-minio-prompt-cache-explanation` | Area: `runtime` | Type: `document`

LIT IDs: LIT-615

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2026-08-27",
  "identity_verified": true,
  "summary": "The article explains prefill, KV reuse and fleet-level cache infrastructure. Reduced repeated prefill can improve TTFT. It gives no guarantee that a DMW cold handoff completes prefill in less than one second.",
  "claims": "| GEM-CL-SESSION-64 | Request-start→first-chunk directly measures prefill savings; first-chunk→stop is decode time. | Wall time includes network, queueing, harness/tool and reasoning delays; chunk type matters. LIT-615/630 explain TTFT, not this causal decomposition. | partly |\n| GEM-CL-SESSION-78 | The DMW hybrid guarantees sub-second TTFT and matches/exceeds full-context quality. | LIT-581 tests a different harness/model; LIT-615 is explanatory. No DMW or commercial-provider benchmark supports this forecast. | not verifiable |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Prefill, TTFT and distributed cache explanation.",
  "evidence_scope": "Prefill, TTFT and distributed cache explanation.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-615 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Dileeshvar Radhakrishnan. Prompt Caching: Stop Paying GPUs to Read the Same Prompt Twice. MinIO blog, 2026-08-27. Page title also says Prompt Caching, Explained: KV Cache Reuse at Fleet Scale.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The article explains prefill, KV reuse and fleet-level cache infrastructure. Reduced repeated prefill can improve TTFT. It gives no guarantee that a DMW cold handoff completes prefill in less than one second.

### Checks, version and read scope

Prefill, TTFT and distributed cache explanation.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-64 | Request-start→first-chunk directly measures prefill savings; first-chunk→stop is decode time. | Wall time includes network, queueing, harness/tool and reasoning delays; chunk type matters. LIT-615/630 explain TTFT, not this causal decomposition. | partly |
| GEM-CL-SESSION-78 | The DMW hybrid guarantees sub-second TTFT and matches/exceeds full-context quality. | LIT-581 tests a different harness/model; LIT-615 is explanatory. No DMW or commercial-provider benchmark supports this forecast. | not verifiable |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Prefill, TTFT and distributed cache explanation.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Prompt Caching: Stop Paying GPUs to Read the Same Prompt Twice evidence within [[Sessions caching and compaction]]. It gives no guarantee that a DMW cold handoff completes prefill in less than one second.

### Ours vs theirs

It gives no guarantee that a DMW cold handoff completes prefill in less than one second. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It gives no guarantee that a DMW cold handoff completes prefill in less than one second.

Related source identities: [[gem581-beyond-token-savings-v1|LIT-581]], [[gem630-prompt-cache-explanation|LIT-630]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
