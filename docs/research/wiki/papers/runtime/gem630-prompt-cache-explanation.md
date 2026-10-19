---
key: "gem630-prompt-cache-explanation"
aliases: ["LIT-630"]
lit_ids: ["LIT-630"]
status: "skimmed"
read: "Readable web full text, especially What Is Prompt Caching; direct HTTP 403."
evidence_scope: "Readable web full text, especially What Is Prompt Caching; direct HTTP 403.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["runtime"]
---
<!-- meta -->
# Prompt Caching Explained: What It Is, What It Isn't, and When to Use It

**Michael Hannecke** | Medium, 2026-02-10. | 2026

**Full citation:** Michael Hannecke. Prompt Caching Explained: What It Is, What It Isn't, and When to Use It. Medium, 2026-02-10.

No local open-access PDF recorded; this may be a document or software source. | https://medium.com/@michael.hannecke/prompt-caching-explained-what-it-is-what-it-isnt-and-when-to-use-it-9f5c6fce7bdb

Key: `gem630-prompt-cache-explanation` | Area: `runtime` | Type: `document`

LIT IDs: LIT-630

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2026-02-10",
  "identity_verified": true,
  "summary": "The article distinguishes prefix KV reuse from answer caching. It explains why repeated input processing affects TTFT. The bounded mechanism agrees with provider documentation; it supplies no DMW sub-second guarantee.",
  "claims": "| GEM-CL-SESSION-64 | Request-start→first-chunk directly measures prefill savings; first-chunk→stop is decode time. | Wall time includes network, queueing, harness/tool and reasoning delays; chunk type matters. LIT-615/630 explain TTFT, not this causal decomposition. | partly |",
  "support": "yes",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Readable web full text, especially What Is Prompt Caching; direct HTTP 403.",
  "evidence_scope": "Readable web full text, especially What Is Prompt Caching; direct HTTP 403.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-630 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Michael Hannecke. Prompt Caching Explained: What It Is, What It Isn't, and When to Use It. Medium, 2026-02-10.

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

The article distinguishes prefix KV reuse from answer caching. It explains why repeated input processing affects TTFT. The bounded mechanism agrees with provider documentation; it supplies no DMW sub-second guarantee.

### Checks, version and read scope

Readable web full text, especially What Is Prompt Caching; direct HTTP 403.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-64 | Request-start→first-chunk directly measures prefill savings; first-chunk→stop is decode time. | Wall time includes network, queueing, harness/tool and reasoning delays; chunk type matters. LIT-615/630 explain TTFT, not this causal decomposition. | partly |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Readable web full text, especially What Is Prompt Caching; direct HTTP 403.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Prompt Caching Explained: What It Is, What It Isn't, and When to Use It evidence within [[Sessions caching and compaction]]. The bounded mechanism agrees with provider documentation; it supplies no DMW sub-second guarantee.

### Ours vs theirs

The bounded mechanism agrees with provider documentation; it supplies no DMW sub-second guarantee. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? The bounded mechanism agrees with provider documentation; it supplies no DMW sub-second guarantee.

Related source identities: [[gem615-minio-prompt-cache-explanation|LIT-615]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
