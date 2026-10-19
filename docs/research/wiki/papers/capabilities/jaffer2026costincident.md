---
key: jaffer2026costincident
aliases: ["LIT-105"]
lit_ids: ["LIT-105"]
status: skimmed
relevance: useful
dmw: ["CAP-1", "CAP-2", "CAP-3", "CAP-4", "CAP-5"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: incident_report
tags: ["capabilities"]
---
<!-- meta -->
# Incident Report: Invalid model cost map on main

**Ishaan Jaffer** · Official publisher material; see fullcitation · 2026

**Full citation:** Ishaan Jaffer. *Incident Report: Invalid model cost map on main*. LiteLLM Engineering Blog. Published 2026-02-10; incident 2026-01-27; retrieved 2026-10-19.

Primary evidence: [source 1](https://docs.litellm.ai/blog/model-cost-map-incident)

Stable key: `jaffer2026costincident` · LIT aliases: LIT-105 · Area: `capabilities`
<!-- /meta -->

## Claims

Origin: [LIT-105 in the completed audit](../../../literature/provider-capability-apis-and-registries.md#lit-105--litellm-cost-map-incident). Report: [supplied original](../../../2026-10-20-gpt6-pro/capability-discovery.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Ishaan Jaffer. *Incident Report: Invalid model cost map on main*. LiteLLM Engineering Blog. Published 2026-02-10; incident 2026-01-27; retrieved 2026-10-19.

**C-105, attributed report claims:** The report describes a January 2026 invalid-map incident, stale fallback, missing newer-model costs, approximate duration and remediation. **Support: yes. Identity/URL: verified. Checked: 2026-10-19.** The report's stronger architectural lesson is an inference, not an experimental result.

## Numbers

First-party incident report: stale bundled-map fallback for about twenty minutes on 2026-01-27; no DMW incident measured.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

A malformed JSON change caused fallback to a stale bundled map for about twenty minutes. Newer models could lose cost tracking while inference continued. The author reports added validation, fallback warnings, integrity checks and resilience tests. This verifies the incident as a first-party account. It is evidence of pricing-data failure, not a measured incident in DMW's capability matching.

## For DMW

Design references: `CAP-1`, `CAP-2`, `CAP-3`, `CAP-4`, `CAP-5`. Topic: [[Provider capabilities]].

It is evidence of pricing-data failure, not a measured incident in DMW's capability matching.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-CAP-08 — Optional registry enrichment. Design differs (how).** CAP-1 names five sources and excludes shipped model tables; it has no registry source. The report adds Models.dev, LiteLLM and a preferred registry ranking. Suggestion: discuss an optional, revisioned, locally cached registry source as a later extension; do not make an online registry a new MVP dependency or silently treat its records as provider reports. Evidence: LIT-101–LIT-105; C-CAP-02 remains unverified.

- **REC-CAP-12 — Freshness and fallback. New idea not yet covered in full.** CAP-2 timestamps facts; P-15's immutable-content caches do not by themselves solve mutable discovery freshness. Suggestion: retain source revision/response digest, adapter version, fetched/observed times and fallback status, with bounded local last-known-good caching and visible staleness. Evidence: LIT-104–LIT-105, LIT-107. A fresh failed fetch must not erase good historical evidence or become current access proof.

- **REC-CAP-16 — Pricing by route and meter. New idea not yet covered in the capability spec.** The report proposes extensible meters and conditions rather than two fixed prices. Suggestion: keep prices scoped to provider path, currency, unit, tier and conditions; distinguish unknown cost from zero and flag skipped unknown pricing conditions rather than silently treating an estimate as complete. Evidence: LIT-103–LIT-105, LIT-107. OpenRouter says to skip unknown overrides; marking the estimate incomplete is a DMW recommendation.

## Open questions

Evidence gap: It is evidence of pricing-data failure, not a measured incident in DMW's capability matching.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-105 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Ishaan Jaffer. *Incident Report: Invalid model cost map on main | liteLLM*. Publisher/platform: docs.litellm.ai. LiteLLM Engineering Blog, published 2026-02-10; incident 2026-01-27. Retrieved/checked 2026-10-19. Citation IDs: 58.

**Source identity:** verified. **This report’s source-bundle support:** no.

### English source summary

The incident lasted about twenty minutes. Invalid JSON in commit 562f0a0 caused silent fallback and missing newer-model costs. The author explicitly says model calls and routing were unaffected. This directly rejects the report's global outage framing while supporting validated refresh and visible fallback.

### Checks, version and read scope

Summary, impact, background, root cause and remediation.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-45 | Commit 562f0a0 caused a global inference/routing outage. | no | LIT-105, LIT-529. The first-party incident explicitly says no LLM calls were blocked. Newer-model cost tracking was affected. |

### Numbers and setup limits

Invalid JSON in commit 562f0a0 caused silent fallback and missing newer-model costs.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Incident Report: Invalid model cost map on main evidence within [[Provider capabilities]]. The incident lasted about twenty minutes.

### Ours vs theirs

This directly rejects the report's global outage framing while supporting validated refresh and visible fallback. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? This directly rejects the report's global outage framing while supporting validated refresh and visible fallback.

Related source identities: [[gem529-bug-realtime-preview-model-prices-and-context-window-json-for-azu|LIT-529]].
