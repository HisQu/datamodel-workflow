---
key: googlendquotas
aliases: ["LIT-097"]
lit_ids: ["LIT-097"]
status: skimmed
relevance: useful
dmw: ["CAP-1", "CAP-2", "CAP-3", "CAP-4", "CAP-5"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: documentation
tags: ["capabilities"]
---
<!-- meta -->
# Rate limits

**Google** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Google. *Rate limits*. Gemini API documentation, Google AI for Developers. Undated living documentation for this audit, retrieved 2026-10-19.

Primary evidence: [source 1](https://ai.google.dev/gemini-api/docs/rate-limits)

Stable key: `googlendquotas` · LIT aliases: LIT-097 · Area: `capabilities`
<!-- /meta -->

## Claims

Origin: [LIT-097 in the completed audit](../../../literature/provider-capability-apis-and-registries.md#lit-097--gemini-project-quotas). Report: [supplied original](../../../2026-10-20-gpt6-pro/capability-discovery.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Google. *Rate limits*. Gemini API documentation, Google AI for Developers. Undated living documentation for this audit, retrieved 2026-10-19.

**C-097, attributed report claims:** Availability and practical constraints need an account/tenant scope, rather than just a model name. **Support: yes. Identity/URL: verified. Checked: 2026-10-19.** A local opaque scope identifier should describe the actual quota boundary without containing a credential.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Quotas apply per project rather than per API key. Several dimensions and usage tiers affect execution. Two keys for the same project must not be assumed to provide independent capacity. Conversely, one catalogue record is not evidence of all project entitlements or remaining capacity.

## For DMW

Design references: `CAP-1`, `CAP-2`, `CAP-3`, `CAP-4`, `CAP-5`. Topic: [[Provider capabilities]].

Quotas apply per project rather than per API key. Two keys for the same project must not be assumed to provide independent capacity. Conversely, one catalogue record is not evidence of all project entitlements or remaining capacity.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-CAP-03 — Account and endpoint identity. Design differs (how).** CAP subjects and cross-route reuse use route kind and base URL host; the report proposes richer account/region/operation scope. Suggestion: include base path, API version, deployment, account/project/workspace scope and operation in evidence/cache identity, using opaque local IDs and never credentials or credential hashes. Evidence: LIT-093, LIT-095, LIT-097, LIT-108.

- **REC-CAP-10 — Resolution precedence. Design differs (how).** CAP-3 fixes project override, host override, reported, probed, observed. The report proposes scope/field-aware precedence and sometimes ranks observations above reports. Suggestion: ask Johannes whether same-scope operational failures should constrain advertised support; preserve competing evidence and explicit overrides, without replacing the current order automatically. Evidence: LIT-093–LIT-099, LIT-108; no source mandates one universal resolver.

- **REC-CAP-13 — Bounded explicit probes. Agrees with the design.** CAP-1 and P-15 E-6 require user-started probes; the report pipeline could otherwise suggest automatic probing. Suggestion: keep probes explicit, synthetic, capability-specific, versioned and budgeted; treat ambiguous results as unknown and avoid huge context-search probes. Evidence: LIT-093, LIT-095, LIT-097, LIT-106; C-CAP-05 is untested.

## Open questions

Evidence gap: Quotas apply per project rather than per API key. Two keys for the same project must not be assumed to provide independent capacity. Conversely, one catalogue record is not evidence of all project entitlements or remaining capacity.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
