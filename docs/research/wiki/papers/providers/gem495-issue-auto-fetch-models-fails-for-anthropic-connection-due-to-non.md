---
key: "gem495-issue-auto-fetch-models-fails-for-anthropic-connection-due-to-non"
aliases: ["LIT-495"]
lit_ids: ["LIT-495"]
status: "skimmed"
read: "Environment, reproduction and actual/expected results. Primary resolution: LIT-094."
evidence_scope: "Environment, reproduction and actual/expected results. Primary resolution: LIT-094.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# issue: Auto-fetch models fails for Anthropic connection due to non-standard API response · Issue #18929 · open-webui/open-webui · GitHub

**esauvisky, public issue author; Open WebUI contributors** | github.com | 2025

**Full citation:** esauvisky, public issue author; Open WebUI contributors. *issue: Auto-fetch models fails for Anthropic connection due to non-standard API response · Issue #18929 · open-webui/open-webui · GitHub*. Publisher/platform: github.com. Open WebUI issue 18929, opened 2025-11-04; v0.6.34; closed as not planned. Retrieved/checked 2026-10-19. Citation IDs: 20.

No local open-access PDF recorded; this may be a document or software source. | https://github.com/open-webui/open-webui/issues/18929

Key: `gem495-issue-auto-fetch-models-fails-for-anthropic-connection-due-to-non` | Area: `providers` | Type: `document`

LIT IDs: LIT-495

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2025-11-04",
  "identity_verified": true,
  "summary": "The reporter describes Anthropic model auto-fetch failure in one Open WebUI setup. Anthropic's type field differs from OpenAI's object field. The issue supports testing response shapes. It does not prove all rigid parsers fail for that reason, or that native Anthropic model discovery is broken.",
  "claims": "| GEM-CL-CAP-07 | Anthropic ModelInfo supplies limits, line, capability and lifecycle structures exactly as summarized. | partly | LIT-094, LIT-495. Fields exist, but parent capabilities and limits can be null; some substructures have more than one supported flag. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Environment, reproduction and actual/expected results. Primary resolution: LIT-094.",
  "evidence_scope": "Environment, reproduction and actual/expected results. Primary resolution: LIT-094.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-495 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** esauvisky, public issue author; Open WebUI contributors. *issue: Auto-fetch models fails for Anthropic connection due to non-standard API response · Issue #18929 · open-webui/open-webui · GitHub*. Publisher/platform: github.com. Open WebUI issue 18929, opened 2025-11-04; v0.6.34; closed as not planned. Retrieved/checked 2026-10-19. Citation IDs: 20.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The reporter describes Anthropic model auto-fetch failure in one Open WebUI setup. Anthropic's type field differs from OpenAI's object field. The issue supports testing response shapes. It does not prove all rigid parsers fail for that reason, or that native Anthropic model discovery is broken.

### Checks, version and read scope

Environment, reproduction and actual/expected results. Primary resolution: LIT-094.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-07 | Anthropic ModelInfo supplies limits, line, capability and lifecycle structures exactly as summarized. | partly | LIT-094, LIT-495. Fields exist, but parent capabilities and limits can be null; some substructures have more than one supported flag. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Environment, reproduction and actual/expected results. Primary resolution: LIT-094.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for issue: Auto-fetch models fails for Anthropic connection due to non-standard API response · Issue #18929 · open-webui/open-webui · GitHub evidence within [[Provider capabilities]]. The reporter describes Anthropic model auto-fetch failure in one Open WebUI setup.

### Ours vs theirs

It does not prove all rigid parsers fail for that reason, or that native Anthropic model discovery is broken. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It does not prove all rigid parsers fail for that reason, or that native Anthropic model discovery is broken.

Related source identities: [[anthropicndmodels|LIT-094]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
