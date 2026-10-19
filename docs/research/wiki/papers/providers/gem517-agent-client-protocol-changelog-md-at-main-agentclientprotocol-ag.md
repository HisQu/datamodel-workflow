---
key: "gem517-agent-client-protocol-changelog-md-at-main-agentclientprotocol-ag"
aliases: ["LIT-517"]
lit_ids: ["LIT-517"]
status: "skimmed"
read: "1.12.0, 1.11.0, 1.7.0 and labelled change categories. Primary resolution: LIT-109, LIT-522."
evidence_scope: "1.12.0, 1.11.0, 1.7.0 and labelled change categories. Primary resolution: LIT-109, LIT-522.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# agent-client-protocol/CHANGELOG.md at main · agentclientprotocol/agent-client-protocol · GitHub

**Agent Client Protocol contributors** | github.com | 2026

**Full citation:** Agent Client Protocol contributors. *agent-client-protocol/CHANGELOG.md at main · agentclientprotocol/agent-client-protocol · GitHub*. Publisher/platform: github.com. CHANGELOG on main; inspected releases through 1.12.0 dated 2026-10-16. Retrieved/checked 2026-10-19. Citation IDs: 43.

No local open-access PDF recorded; this may be a document or software source. | https://github.com/agentclientprotocol/agent-client-protocol/blob/main/CHANGELOG.md

Key: `gem517-agent-client-protocol-changelog-md-at-main-agentclientprotocol-ag` | Area: `providers` | Type: `document`

LIT IDs: LIT-517

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2026-10-16",
  "identity_verified": true,
  "summary": "The changelog labels stable, unstable and v2 work separately. Version 1.7.0 on 2026-08-20 stabilized terminal authentication. Recent changes include compaction and schema compatibility work. A package release number must not substitute for protocol negotiation or feature advertisement.",
  "claims": "| GEM-CL-CAP-28 | ACP currently negotiates stable wire protocol 1, independently of schema/package release versions. | yes | LIT-516, LIT-109, LIT-517. README and v1 schema verify the distinction; unstable/v2 work is separately labelled. |\n| GEM-CL-CAP-32 | ACP categories and session setup provide a universal model/effort control contract. | partly | LIT-110, LIT-514, LIT-518. Options are agent-provided, categories are optional UX metadata, and launch-time controls can differ. |\n| GEM-CL-CAP-36 | Terminal authentication was stabilized on 2026-08-20 and launches the configured agent with supplied args/env. | yes | LIT-522, LIT-517. Opt-in, out-of-band flow verified; it cannot substitute an arbitrary executable. |",
  "support": "yes",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "1.12.0, 1.11.0, 1.7.0 and labelled change categories. Primary resolution: LIT-109, LIT-522.",
  "evidence_scope": "1.12.0, 1.11.0, 1.7.0 and labelled change categories. Primary resolution: LIT-109, LIT-522.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-517 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Agent Client Protocol contributors. *agent-client-protocol/CHANGELOG.md at main · agentclientprotocol/agent-client-protocol · GitHub*. Publisher/platform: github.com. CHANGELOG on main; inspected releases through 1.12.0 dated 2026-10-16. Retrieved/checked 2026-10-19. Citation IDs: 43.

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

The changelog labels stable, unstable and v2 work separately. Version 1.7.0 on 2026-08-20 stabilized terminal authentication. Recent changes include compaction and schema compatibility work. A package release number must not substitute for protocol negotiation or feature advertisement.

### Checks, version and read scope

1.12.0, 1.11.0, 1.7.0 and labelled change categories. Primary resolution: LIT-109, LIT-522.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-28 | ACP currently negotiates stable wire protocol 1, independently of schema/package release versions. | yes | LIT-516, LIT-109, LIT-517. README and v1 schema verify the distinction; unstable/v2 work is separately labelled. |
| GEM-CL-CAP-32 | ACP categories and session setup provide a universal model/effort control contract. | partly | LIT-110, LIT-514, LIT-518. Options are agent-provided, categories are optional UX metadata, and launch-time controls can differ. |
| GEM-CL-CAP-36 | Terminal authentication was stabilized on 2026-08-20 and launches the configured agent with supplied args/env. | yes | LIT-522, LIT-517. Opt-in, out-of-band flow verified; it cannot substitute an arbitrary executable. |

### Numbers and setup limits

The changelog labels stable, unstable and v2 work separately. Version 1.7.0 on 2026-08-20 stabilized terminal authentication.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for agent-client-protocol/CHANGELOG.md at main · agentclientprotocol/agent-client-protocol · GitHub evidence within [[Provider capabilities]]. A package release number must not substitute for protocol negotiation or feature advertisement.

### Ours vs theirs

A package release number must not substitute for protocol negotiation or feature advertisement. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? A package release number must not substitute for protocol negotiation or feature advertisement.

Related source identities: [[acpndinitialization|LIT-109]], [[acpndsessionconfig|LIT-110]], [[gem514-copilot-cli-acp-server-github-docs|LIT-514]], [[gem516-github-agentclientprotocol-agent-client-protocol-a-protocol-for-c|LIT-516]], [[gem518-acpruntime-package-github-com-saaskit-dev-acp-runtime-go-go-packa|LIT-518]], [[gem522-agent-client-protocol-docs-rfds-auth-methods-mdx-at-main-agentcli|LIT-522]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
