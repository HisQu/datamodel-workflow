---
key: anthropicndratelimits
aliases: ["LIT-095"]
lit_ids: ["LIT-095"]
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

**Anthropic** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Anthropic. *Rate limits*. Claude API documentation. Undated living documentation, retrieved 2026-10-19.

Primary evidence: [source 1](https://platform.claude.com/docs/en/api/rate-limits)

Stable key: `anthropicndratelimits` · LIT aliases: LIT-095 · Area: `capabilities`
<!-- /meta -->

## Claims

Origin: [LIT-095 in the completed audit](../../../literature/provider-capability-apis-and-registries.md#lit-095--anthropic-organization-and-workspace-limits). Report: [supplied original](../../../2026-10-20-gpt6-pro/capability-discovery.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Anthropic. *Rate limits*. Claude API documentation. Undated living documentation, retrieved 2026-10-19.

**C-095, attributed report claims:** The proposed `deployment.account_scope_hash` and per-account cache separation reflect real account-specific constraints. **Support: yes. Identity/URL: verified. Checked: 2026-10-19.** The suggested hash field is an implementation proposal, not an Anthropic requirement.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Organization and workspace limits are separately relevant. The page exposes ways to inspect current limits and identifies workspace response metadata. This supports retaining the account/workspace scope and treating rate-limit failure as an operational constraint. A rate-limit error is not evidence that a model lacks tools or images.

## For DMW

Design references: `CAP-1`, `CAP-2`, `CAP-3`, `CAP-4`, `CAP-5`. Topic: [[Provider capabilities]].

A rate-limit error is not evidence that a model lacks tools or images.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-CAP-03 — Account and endpoint identity. Design differs (how).** CAP subjects and cross-route reuse use route kind and base URL host; the report proposes richer account/region/operation scope. Suggestion: include base path, API version, deployment, account/project/workspace scope and operation in evidence/cache identity, using opaque local IDs and never credentials or credential hashes. Evidence: LIT-093, LIT-095, LIT-097, LIT-108.

- **REC-CAP-10 — Resolution precedence. Design differs (how).** CAP-3 fixes project override, host override, reported, probed, observed. The report proposes scope/field-aware precedence and sometimes ranks observations above reports. Suggestion: ask Johannes whether same-scope operational failures should constrain advertised support; preserve competing evidence and explicit overrides, without replacing the current order automatically. Evidence: LIT-093–LIT-099, LIT-108; no source mandates one universal resolver.

- **REC-CAP-13 — Bounded explicit probes. Agrees with the design.** CAP-1 and P-15 E-6 require user-started probes; the report pipeline could otherwise suggest automatic probing. Suggestion: keep probes explicit, synthetic, capability-specific, versioned and budgeted; treat ambiguous results as unknown and avoid huge context-search probes. Evidence: LIT-093, LIT-095, LIT-097, LIT-106; C-CAP-05 is untested.

## Open questions

Evidence gap: A rate-limit error is not evidence that a model lacks tools or images.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
