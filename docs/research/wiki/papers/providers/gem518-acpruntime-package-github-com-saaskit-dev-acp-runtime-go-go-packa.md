---
key: "gem518-acpruntime-package-github-com-saaskit-dev-acp-runtime-go-go-packa"
aliases: ["LIT-518"]
lit_ids: ["LIT-518"]
status: "skimmed"
read: "README protocol alignment, OpenAI gateway and discovery options. Primary resolution: LIT-109, LIT-110."
evidence_scope: "README protocol alignment, OpenAI gateway and discovery options. Primary resolution: LIT-109, LIT-110.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# acpruntime package - github.com/saaskit-dev/acp-runtime-go - Go Packages

**saaskit-dev/acp-runtime-go contributors** | pkg.go.dev | 2026

**Full citation:** saaskit-dev/acp-runtime-go contributors. *acpruntime package - github.com/saaskit-dev/acp-runtime-go - Go Packages*. Publisher/platform: pkg.go.dev. Displayed Go pseudo-version ends in 96f0e64; published 2026-10-04; MIT license. README alignment reference schema-v1.17.0, verified there on 2026-07-05. Retrieved/checked 2026-10-19. Citation IDs: 44.

No local open-access PDF recorded; this may be a document or software source. | https://pkg.go.dev/github.com/saaskit-dev/acp-runtime-go

Key: `gem518-acpruntime-package-github-com-saaskit-dev-acp-runtime-go-go-packa` | Area: `providers` | Type: `document`

LIT IDs: LIT-518

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The runtime documents an OpenAI-compatible façade, model discovery via temporary sessions and explicit fallback models. Its model ID prefixes are application-specific. Its default probing behavior and home-directory workspace are not ACP requirements and conflict with DMW's passive health-check rules.",
  "claims": "| GEM-CL-CAP-32 | ACP categories and session setup provide a universal model/effort control contract. | partly | LIT-110, LIT-514, LIT-518. Options are agent-provided, categories are optional UX metadata, and launch-time controls can differ. |\n| GEM-CL-CAP-55 | Bundled snapshots plus asynchronous refresh guarantee uninterrupted air-gapped operation. | partly | LIT-484, LIT-498, LIT-525, LIT-104. They can avoid network-dependent metadata startup. They cannot guarantee hosted inference, fresh access or model availability. |\n| GEM-CL-CAP-58 | Automatically probing unknowns or running optimistically with an assumption is the correct step gate. | not verifiable | LIT-488, LIT-498, LIT-518. Proposed policy, not demonstrated correctness. It differs from CAP-1/CAP-3 and P-15 E-6. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "README protocol alignment, OpenAI gateway and discovery options. Primary resolution: LIT-109, LIT-110.",
  "evidence_scope": "README protocol alignment, OpenAI gateway and discovery options. Primary resolution: LIT-109, LIT-110.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-518 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** saaskit-dev/acp-runtime-go contributors. *acpruntime package - github.com/saaskit-dev/acp-runtime-go - Go Packages*. Publisher/platform: pkg.go.dev. Displayed Go pseudo-version ends in 96f0e64; published 2026-10-04; MIT license. README alignment reference schema-v1.17.0, verified there on 2026-07-05. Retrieved/checked 2026-10-19. Citation IDs: 44.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The runtime documents an OpenAI-compatible façade, model discovery via temporary sessions and explicit fallback models. Its model ID prefixes are application-specific. Its default probing behavior and home-directory workspace are not ACP requirements and conflict with DMW's passive health-check rules.

### Checks, version and read scope

README protocol alignment, OpenAI gateway and discovery options. Primary resolution: LIT-109, LIT-110.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-32 | ACP categories and session setup provide a universal model/effort control contract. | partly | LIT-110, LIT-514, LIT-518. Options are agent-provided, categories are optional UX metadata, and launch-time controls can differ. |
| GEM-CL-CAP-55 | Bundled snapshots plus asynchronous refresh guarantee uninterrupted air-gapped operation. | partly | LIT-484, LIT-498, LIT-525, LIT-104. They can avoid network-dependent metadata startup. They cannot guarantee hosted inference, fresh access or model availability. |
| GEM-CL-CAP-58 | Automatically probing unknowns or running optimistically with an assumption is the correct step gate. | not verifiable | LIT-488, LIT-498, LIT-518. Proposed policy, not demonstrated correctness. It differs from CAP-1/CAP-3 and P-15 E-6. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is README protocol alignment, OpenAI gateway and discovery options. Primary resolution: LIT-109, LIT-110.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for acpruntime package - github.com/saaskit-dev/acp-runtime-go - Go Packages evidence within [[Provider capabilities]]. The runtime documents an OpenAI-compatible façade, model discovery via temporary sessions and explicit fallback models. Its default probing behavior and home-directory workspace are not ACP requirements and conflict with DMW's passive health-check rules.

### Ours vs theirs

Its default probing behavior and home-directory workspace are not ACP requirements and conflict with DMW's passive health-check rules. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Its default probing behavior and home-directory workspace are not ACP requirements and conflict with DMW's passive health-check rules.

Related source identities: [[litellmndloader|LIT-104]], [[acpndinitialization|LIT-109]], [[acpndsessionconfig|LIT-110]], [[gem484-raycast-store-models-dev|LIT-484]], [[gem488-models-dev-api-routing-pricing-and-capability-checks-wavespeed-bl|LIT-488]], [[gem498-pi-ollama-cloud-packages-pi|LIT-498]], [[gem514-copilot-cli-acp-server-github-docs|LIT-514]], [[gem525-auto-sync-new-models-day-0-launches-litellm|LIT-525]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
