---
key: "gem511-feature-request-add-support-for-agent-client-protocol-acp-issue-6"
aliases: ["LIT-511"]
lit_ids: ["LIT-511"]
status: "skimmed"
read: "Issue body and adapter discussion. Primary resolution: LIT-109, LIT-516."
evidence_scope: "Issue body and adapter discussion. Primary resolution: LIT-109, LIT-516.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# Feature Request: Add support for Agent Client Protocol (ACP) · Issue #6686 · anthropics/claude-code · GitHub

**coygeek, public issue author; Claude Code contributors** | github.com | 2025

**Full citation:** coygeek, public issue author; Claude Code contributors. *Feature Request: Add support for Agent Client Protocol (ACP) · Issue #6686 · anthropics/claude-code · GitHub*. Publisher/platform: github.com. Claude Code issue 6686, opened 2025-08-27; closed as not planned. Retrieved/checked 2026-10-19. Citation IDs: 36.

No local open-access PDF recorded; this may be a document or software source. | https://github.com/anthropics/claude-code/issues/6686

Key: `gem511-feature-request-add-support-for-agent-client-protocol-acp-issue-6` | Area: `providers` | Type: `document`

LIT IDs: LIT-511

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2025-08-27",
  "identity_verified": true,
  "summary": "This is a feature request for native ACP, with discussion of adapters. Its proposed claude acp serve command is a request, not a shipped contract. Comments can document user failures but cannot establish universal context introspection or native protocol support.",
  "claims": "| GEM-CL-CAP-28 | ACP currently negotiates stable wire protocol 1, independently of schema/package release versions. | yes | LIT-516, LIT-109, LIT-517. README and v1 schema verify the distinction; unstable/v2 work is separately labelled. |\n| GEM-CL-CAP-38 | ACP cannot expose context capacity unless it exposes a model ID. | no | LIT-516. Optional usage_update directly supplies size and used. Neither model ID nor a model-name lookup is necessary for that evidence. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Issue body and adapter discussion. Primary resolution: LIT-109, LIT-516.",
  "evidence_scope": "Issue body and adapter discussion. Primary resolution: LIT-109, LIT-516.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-511 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** coygeek, public issue author; Claude Code contributors. *Feature Request: Add support for Agent Client Protocol (ACP) · Issue #6686 · anthropics/claude-code · GitHub*. Publisher/platform: github.com. Claude Code issue 6686, opened 2025-08-27; closed as not planned. Retrieved/checked 2026-10-19. Citation IDs: 36.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

This is a feature request for native ACP, with discussion of adapters. Its proposed claude acp serve command is a request, not a shipped contract. Comments can document user failures but cannot establish universal context introspection or native protocol support.

### Checks, version and read scope

Issue body and adapter discussion. Primary resolution: LIT-109, LIT-516.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-28 | ACP currently negotiates stable wire protocol 1, independently of schema/package release versions. | yes | LIT-516, LIT-109, LIT-517. README and v1 schema verify the distinction; unstable/v2 work is separately labelled. |
| GEM-CL-CAP-38 | ACP cannot expose context capacity unless it exposes a model ID. | no | LIT-516. Optional usage_update directly supplies size and used. Neither model ID nor a model-name lookup is necessary for that evidence. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Issue body and adapter discussion. Primary resolution: LIT-109, LIT-516.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Feature Request: Add support for Agent Client Protocol (ACP) · Issue #6686 · anthropics/claude-code · GitHub evidence within [[Provider capabilities]]. Comments can document user failures but cannot establish universal context introspection or native protocol support.

### Ours vs theirs

Its proposed claude acp serve command is a request, not a shipped contract. Comments can document user failures but cannot establish universal context introspection or native protocol support. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Its proposed claude acp serve command is a request, not a shipped contract. Comments can document user failures but cannot establish universal context introspection or native protocol support.

Related source identities: [[acpndinitialization|LIT-109]], [[gem516-github-agentclientprotocol-agent-client-protocol-a-protocol-for-c|LIT-516]], [[gem517-agent-client-protocol-changelog-md-at-main-agentclientprotocol-ag|LIT-517]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
