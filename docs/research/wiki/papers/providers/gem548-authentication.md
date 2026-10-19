---
key: "gem548-authentication"
aliases: ["LIT-548"]
lit_ids: ["LIT-548"]
status: "skimmed"
read: "** Generate a long-lived token and restrictions."
evidence_scope: "** Generate a long-lived token and restrictions.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# Authentication

**Anthropic / Claude Code contributors** | code.claude.com | year not recorded

**Full citation:** Anthropic / Claude Code contributors. *Authentication*. Publisher/platform: code.claude.com. Undated living Claude Code documentation. Retrieved/checked 2026-10-19.

No local open-access PDF recorded; this may be a document or software source. | https://code.claude.com/docs/en/authentication

Key: `gem548-authentication` | Area: `providers` | Type: `document`

LIT IDs: LIT-548

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The official page documents claude setup-token as a one-year OAuth option for noninteractive environments and states its subscription and feature restrictions. This confirms the option. It does not establish that normal Claude Code/ACP sessions inevitably fail after eight hours or require this workaround.",
  "claims": "| GEM-CL-CAP-37 | Claude subscription ACP inevitably fails after eight hours unless a one-year token is configured. | partly | LIT-523, LIT-548. One application's copied-token bug is real; normal login can self-refresh. Official one-year option exists with restrictions. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "** Generate a long-lived token and restrictions.",
  "evidence_scope": "** Generate a long-lived token and restrictions.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-548 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Anthropic / Claude Code contributors. *Authentication*. Publisher/platform: code.claude.com. Undated living Claude Code documentation. Retrieved/checked 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The official page documents claude setup-token as a one-year OAuth option for noninteractive environments and states its subscription and feature restrictions. This confirms the option. It does not establish that normal Claude Code/ACP sessions inevitably fail after eight hours or require this workaround.

### Checks, version and read scope

** Generate a long-lived token and restrictions.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-37 | Claude subscription ACP inevitably fails after eight hours unless a one-year token is configured. | partly | LIT-523, LIT-548. One application's copied-token bug is real; normal login can self-refresh. Official one-year option exists with restrictions. |

### Numbers and setup limits

The official page documents claude setup-token as a one-year OAuth option for noninteractive environments and states its subscription and feature restrictions.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Authentication evidence within [[Provider capabilities]]. The official page documents claude setup-token as a one-year OAuth option for noninteractive environments and states its subscription and feature restrictions.

### Ours vs theirs

It does not establish that normal Claude Code/ACP sessions inevitably fail after eight hours or require this workaround. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It does not establish that normal Claude Code/ACP sessions inevitably fail after eight hours or require this workaround.

Related source identities: [[gem523-anthropic-subscription-ai-connections-expire-after-8h-only-the-ac|LIT-523]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
