---
key: "gem515-tracking-serve-acp-streamable-http-transport-implementation-statu"
aliases: ["LIT-515"]
lit_ids: ["LIT-515"]
status: "skimmed"
read: "TL;DR, implementation status and RFD caveat. Primary resolution: LIT-547."
evidence_scope: "TL;DR, implementation status and RFD caveat. Primary resolution: LIT-547.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# tracking(serve): ACP Streamable HTTP transport — implementation status, RFD alignment & upgrade plan · Issue #4782 · QwenLM/qwen-code · GitHub

**chiga0, public issue author; Qwen Code contributors** | github.com | 2026

**Full citation:** chiga0, public issue author; Qwen Code contributors. *tracking(serve): ACP Streamable HTTP transport — implementation status, RFD alignment & upgrade plan · Issue #4782 · QwenLM/qwen-code · GitHub*. Publisher/platform: github.com. Qwen Code tracking issue 4782, opened 2026-06-04; open when checked. Retrieved/checked 2026-10-19. Citation IDs: 40.

No local open-access PDF recorded; this may be a document or software source. | https://github.com/QwenLM/qwen-code/issues/4782

Key: `gem515-tracking-serve-acp-streamable-http-transport-implementation-statu` | Area: `providers` | Type: `document`

LIT IDs: LIT-515

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2026-06-04",
  "identity_verified": true,
  "summary": "The issue describes Qwen's /acp remote implementation and its transport alignment plan. It explicitly says it did not wait for a stable transport RFD. It verifies that implementation's claims, not completed standardization across ACP agents or clients.",
  "claims": "| GEM-CL-CAP-31 | ACP universally standardizes remote /acp POST/GET/DELETE, SSE and WebSockets today. | partly | LIT-514, LIT-515, LIT-524, LIT-547. Real proposal and implementations exist; remote work is still qualified. Copilot documents NDJSON TCP. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "TL;DR, implementation status and RFD caveat. Primary resolution: LIT-547.",
  "evidence_scope": "TL;DR, implementation status and RFD caveat. Primary resolution: LIT-547.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-515 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** chiga0, public issue author; Qwen Code contributors. *tracking(serve): ACP Streamable HTTP transport — implementation status, RFD alignment & upgrade plan · Issue #4782 · QwenLM/qwen-code · GitHub*. Publisher/platform: github.com. Qwen Code tracking issue 4782, opened 2026-06-04; open when checked. Retrieved/checked 2026-10-19. Citation IDs: 40.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The issue describes Qwen's /acp remote implementation and its transport alignment plan. It explicitly says it did not wait for a stable transport RFD. It verifies that implementation's claims, not completed standardization across ACP agents or clients.

### Checks, version and read scope

TL;DR, implementation status and RFD caveat. Primary resolution: LIT-547.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-31 | ACP universally standardizes remote /acp POST/GET/DELETE, SSE and WebSockets today. | partly | LIT-514, LIT-515, LIT-524, LIT-547. Real proposal and implementations exist; remote work is still qualified. Copilot documents NDJSON TCP. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is TL;DR, implementation status and RFD caveat. Primary resolution: LIT-547.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for tracking(serve): ACP Streamable HTTP transport — implementation status, RFD alignment & upgrade plan · Issue #4782 · QwenLM/qwen-code · GitHub evidence within [[Provider capabilities]]. The issue describes Qwen's /acp remote implementation and its transport alignment plan.

### Ours vs theirs

It explicitly says it did not wait for a stable transport RFD. It verifies that implementation's claims, not completed standardization across ACP agents or clients. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It explicitly says it did not wait for a stable transport RFD. It verifies that implementation's claims, not completed standardization across ACP agents or clients.

Related source identities: [[gem514-copilot-cli-acp-server-github-docs|LIT-514]], [[gem524-introduction-agent-client-protocol|LIT-524]], [[gem547-streamable-http-websocket-transport|LIT-547]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
