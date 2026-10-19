---
key: litellmndstructured
aliases: ["LIT-106"]
lit_ids: ["LIT-106"]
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
# Structured Outputs (JSON Mode)

**LiteLLM contributors / Berri AI** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** LiteLLM contributors / Berri AI. *Structured Outputs (JSON Mode)*. LiteLLM documentation. Undated living documentation, retrieved 2026-10-19.

Primary evidence: [source 1](https://docs.litellm.ai/docs/completion/json_mode)

Stable key: `litellmndstructured` · LIT aliases: LIT-106 · Area: `capabilities`
<!-- /meta -->

## Claims

Origin: [LIT-106 in the completed audit](../../../literature/provider-capability-apis-and-registries.md#lit-106--litellm-native-schema-support-versus-validation). Report: [supplied original](../../../2026-10-20-gpt6-pro/capability-discovery.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** LiteLLM contributors / Berri AI. *Structured Outputs (JSON Mode)*. LiteLLM documentation. Undated living documentation, retrieved 2026-10-19.

**C-106, attributed report claims:** The structured-output and probe subsections say native schema support and post-generation validation are different, and one conforming response cannot prove a generation guarantee. **Support: yes. Identity/URL: verified. Checked: 2026-10-19.** The latter conclusion is a logical inference from those mechanisms.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The documentation distinguishes models accepting native JSON Schema from optional client-side validation through `enable_json_schema_validation`. Validation can detect a failure after generation; it does not turn the model into a constrained decoder. This is a direct basis for retaining the mechanism instead of collapsing every schema feature into one flag.

## For DMW

Design references: `CAP-1`, `CAP-2`, `CAP-3`, `CAP-4`, `CAP-5`. Topic: [[Provider capabilities]].

Validation can detect a failure after generation; it does not turn the model into a constrained decoder.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-CAP-07 — Richer feature semantics. Design differs (how).** CAP-5 uses scalar equality/minimum requirements, and its generic `tools` rule does not express provider tools, native schema guarantees, parallel calls, reasoning control or conditional API support. Suggestion: add only the namespaced distinctions needed by real steps, preserving operation and constraints rather than adopting the report's entire nested schema at once. Evidence: LIT-092, LIT-094, LIT-106–LIT-110.

- **REC-CAP-13 — Bounded explicit probes. Agrees with the design.** CAP-1 and P-15 E-6 require user-started probes; the report pipeline could otherwise suggest automatic probing. Suggestion: keep probes explicit, synthetic, capability-specific, versioned and budgeted; treat ambiguous results as unknown and avoid huge context-search probes. Evidence: LIT-093, LIT-095, LIT-097, LIT-106; C-CAP-05 is untested.

## Open questions

Evidence gap: Validation can detect a failure after generation; it does not turn the model into a constrained decoder.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
