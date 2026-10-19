---
key: "gem540-streaming-mode-with-tool-call-parser-hermes-returns-raw-text-inst"
aliases: ["LIT-540"]
lit_ids: ["LIT-540"]
status: "skimmed"
read: "** Issue description, version comments, proposed fixes, maintainer closure and subsequent report."
evidence_scope: "** Issue description, version comments, proposed fixes, maintainer closure and subsequent report.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# Streaming mode with --tool-call-parser hermes returns raw text instead of parsed tool_calls

**Xingsandesu, public issue author; vLLM contributors** | github.com | 2026

**Full citation:** Xingsandesu, public issue author; vLLM contributors. *Streaming mode with --tool-call-parser hermes returns raw text instead of parsed tool_calls*. Publisher/platform: github.com. vLLM issue 31871, opened 2026-01-07; closed completed 2026-05-21. Retrieved/checked 2026-10-19.

No local open-access PDF recorded; this may be a document or software source. | https://github.com/vllm-project/vllm/issues/31871

Key: `gem540-streaming-mode-with-tool-call-parser-hermes-returns-raw-text-inst` | Area: `providers` | Type: `document`

LIT IDs: LIT-540

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The report accurately points to a real streaming symptom. The linked issue predates the comment reporting v0.15.1 and is now closed as fixed. Later users report similar symptoms on other versions/parsers. This rejects an always-open universal defect while leaving specific deployed versions in need of testing.",
  "claims": "| GEM-CL-CAP-20 | The Hermes streaming bug remains open since v0.15.1 and requires an XML fallback on every deployment. | no | LIT-487, LIT-540. Issue opened January 7 and closed fixed May 21. Later comments warrant version-specific investigation, not universal fallback. |",
  "support": "no",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "** Issue description, version comments, proposed fixes, maintainer closure and subsequent report.",
  "evidence_scope": "** Issue description, version comments, proposed fixes, maintainer closure and subsequent report.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-540 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Xingsandesu, public issue author; vLLM contributors. *Streaming mode with --tool-call-parser hermes returns raw text instead of parsed tool_calls*. Publisher/platform: github.com. vLLM issue 31871, opened 2026-01-07; closed completed 2026-05-21. Retrieved/checked 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** no.

### English source summary

The report accurately points to a real streaming symptom. The linked issue predates the comment reporting v0.15.1 and is now closed as fixed. Later users report similar symptoms on other versions/parsers. This rejects an always-open universal defect while leaving specific deployed versions in need of testing.

### Checks, version and read scope

** Issue description, version comments, proposed fixes, maintainer closure and subsequent report.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-20 | The Hermes streaming bug remains open since v0.15.1 and requires an XML fallback on every deployment. | no | LIT-487, LIT-540. Issue opened January 7 and closed fixed May 21. Later comments warrant version-specific investigation, not universal fallback. |

### Numbers and setup limits

The linked issue predates the comment reporting v0.15.1 and is now closed as fixed.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Streaming mode with --tool-call-parser hermes returns raw text instead of parsed tool_calls evidence within [[Provider capabilities]]. Later users report similar symptoms on other versions/parsers. This rejects an always-open universal defect while leaving specific deployed versions in need of testing.

### Ours vs theirs

This rejects an always-open universal defect while leaving specific deployed versions in need of testing. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? This rejects an always-open universal defect while leaving specific deployed versions in need of testing.

Related source identities: [[gem487-vllm-quirks-netclaw|LIT-487]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
