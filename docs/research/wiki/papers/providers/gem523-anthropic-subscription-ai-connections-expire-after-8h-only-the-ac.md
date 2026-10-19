---
key: "gem523-anthropic-subscription-ai-connections-expire-after-8h-only-the-ac"
aliases: ["LIT-523"]
lit_ids: ["LIT-523"]
status: "skimmed"
read: "Root cause, reproduction, normal-login distinction and workaround comments. Primary resolution: LIT-548."
evidence_scope: "Root cause, reproduction, normal-login distinction and workaround comments. Primary resolution: LIT-548.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# Anthropic subscription AI connections expire after ~8h: only the access token is stored, env-injected, never refreshed · Issue #14182 · paperclipai/paperclip · GitHub

**alvarobolanos, public issue author; Paperclip contributors** | github.com | 2026

**Full citation:** alvarobolanos, public issue author; Paperclip contributors. *Anthropic subscription AI connections expire after ~8h: only the access token is stored, env-injected, never refreshed · Issue #14182 · paperclipai/paperclip · GitHub*. Publisher/platform: github.com. Paperclip issue 14182, opened 2026-09-26; traced application release 2026.916.1. Retrieved/checked 2026-10-19. Citation IDs: 49.

No local open-access PDF recorded; this may be a document or software source. | https://github.com/paperclipai/paperclip/issues/14182

Key: `gem523-anthropic-subscription-ai-connections-expire-after-8h-only-the-ac` | Area: `providers` | Type: `document`

LIT IDs: LIT-523

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2026-09-26",
  "identity_verified": true,
  "summary": "The reporter identifies copied access tokens that Paperclip fails to refresh. The report explicitly contrasts normal live Claude login, which self-refreshes. A one-year setup token is an available official option, not a universal prerequisite for ACP. No user's credentials or files were accessed.",
  "claims": "| GEM-CL-CAP-37 | Claude subscription ACP inevitably fails after eight hours unless a one-year token is configured. | partly | LIT-523, LIT-548. One application's copied-token bug is real; normal login can self-refresh. Official one-year option exists with restrictions. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Root cause, reproduction, normal-login distinction and workaround comments. Primary resolution: LIT-548.",
  "evidence_scope": "Root cause, reproduction, normal-login distinction and workaround comments. Primary resolution: LIT-548.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-523 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** alvarobolanos, public issue author; Paperclip contributors. *Anthropic subscription AI connections expire after ~8h: only the access token is stored, env-injected, never refreshed · Issue #14182 · paperclipai/paperclip · GitHub*. Publisher/platform: github.com. Paperclip issue 14182, opened 2026-09-26; traced application release 2026.916.1. Retrieved/checked 2026-10-19. Citation IDs: 49.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The reporter identifies copied access tokens that Paperclip fails to refresh. The report explicitly contrasts normal live Claude login, which self-refreshes. A one-year setup token is an available official option, not a universal prerequisite for ACP. No user's credentials or files were accessed.

### Checks, version and read scope

Root cause, reproduction, normal-login distinction and workaround comments. Primary resolution: LIT-548.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-37 | Claude subscription ACP inevitably fails after eight hours unless a one-year token is configured. | partly | LIT-523, LIT-548. One application's copied-token bug is real; normal login can self-refresh. Official one-year option exists with restrictions. |

### Numbers and setup limits

The reporter identifies copied access tokens that Paperclip fails to refresh. A one-year setup token is an available official option, not a universal prerequisite for ACP.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Anthropic subscription AI connections expire after ~8h: only the access token is stored, env-injected, never refreshed · Issue #14182 · paperclipai/paperclip · GitHub evidence within [[Provider capabilities]]. The reporter identifies copied access tokens that Paperclip fails to refresh.

### Ours vs theirs

A one-year setup token is an available official option, not a universal prerequisite for ACP. No user's credentials or files were accessed. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? A one-year setup token is an available official option, not a universal prerequisite for ACP. No user's credentials or files were accessed.

Related source identities: [[gem548-authentication|LIT-548]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
