---
key: googlecloud2026cache
aliases: ["LIT-139"]
lit_ids: ["LIT-139"]
status: skimmed
relevance: useful
dmw: ["T-4", "T-5", "CN-5", "P-15"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: documentation
tags: ["sessions"]
---
<!-- meta -->
# Context caching overview

**Google Cloud** · Official publisher material; see fullcitation · 2026

**Full citation:** Google Cloud. *Context caching overview*. Gemini Enterprise Agent Platform documentation, updated 2026-10-15 UTC. **URL:** [current overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/context-cache/context-cache-overview) (the Vertex AI URL redirects here).

Primary evidence: [source 1](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/context-cache/context-cache-overview)

Stable key: `googlecloud2026cache` · LIT aliases: LIT-139 · Area: `sessions`
<!-- /meta -->

## Claims

Origin: [LIT-139 in the completed audit](../../../literature/agent-sessions-caching-and-compaction.md#lit-139--google-cloud-caching). Report: [supplied original](../../../2026-10-20-gpt6-pro/session-efficiency.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Google Cloud. *Context caching overview*. Gemini Enterprise Agent Platform documentation, updated 2026-10-15 UTC. **URL:** [current overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/context-cache/context-cache-overview) (the Vertex AI URL redirects here).

**Report attribution:** SC-35 and the tariff assumption in SC-42. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

Related report-ledger rows (verbatim; claims retain their own verdicts):

| Claim ID | Report assertion | Evidence | Verdict |
|---|---|---|---|
| SC-35 | Google Cloud documents a 90% implicit-hit discount, cached-token reporting and at most 24-hour implicit prefix retention. | LIT-139 | yes |
| SC-42 | One normal request plus 19 Google Cloud hits at 0.1× gives 85.5% prefix savings. | Report arithmetic using LIT-139; 1−2.9/20 | yes |

## Numbers

90% implicit-hit input discount; prefixes expire within 24 hours, often earlier. Google Cloud platform scope differs from the Developer API.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The page documents implicit caching, explicit caches and `cachedContentTokenCount`. Implicit hits receive a 90% input discount. Implicit storage has memory and durable tiers; prefixes expire within 24 hours and often earlier. This upper bound is distinct from explicitly configured cache expiration. Platform/model availability and minimum sizes differ from the Developer API page. The documentation supports measuring caching benefits, not assuming the discount applies to every token or to every Google API surface.

## For DMW

Design references: `T-4`, `T-5`, `CN-5`, `P-15`. Topic: [[Sessions caching and compaction]].

The documentation supports measuring caching benefits, not assuming the discount applies to every token or to every Google API surface.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SESSION-USAGE-01 — agrees with the design.** [T-12](../../../../components/threads.md#t-12--usage-fr-conn-7) records per-exchange usage and nulls for unknowns. **Suggestion:** retain provider-specific raw categories alongside normalized cache reads/writes, actual versus estimated costs, source, currency and a dated pricing reference; avoid double-counting cached input. Evidence: LIT-122, 134–139. Cumulative cost differences are reliable only across compatible observations with no reset or shared-session ambiguity.

## Open questions

Evidence gap: The documentation supports measuring caching benefits, not assuming the discount applies to every token or to every Google API surface.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-139 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** [Google Cloud caching](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/context-cache/context-cache-overview)

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Implicit retention has a 24-hour upper bound and no storage rent. Explicit discounts and minima are model/API dependent; the report overgeneralizes both.

### Checks, version and read scope

Storage costs, model lists, limits and cache isolation; page updated 2026-10-15.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-28 | Gemini implicit caching is default, has current model-specific minima, and Cloud durable entries last at most 24 hours. | LIT-138/139 support this. Report's blanket 6,144 for Argon/3.x hides exceptions and an Argon-guide discrepancy (LIT-622). | partly |
| GEM-CL-SESSION-29 | Gemini explicit caching uses manual resources with expiry and deletion; not supported for Argon/Interactions. | LIT-138/139/622–625; supported backend/model combinations remain required. | yes |
| GEM-CL-SESSION-30 | A 0.25 read multiplier is a current 3.1 Pro explicit-cache tier. | LIT-634 lists 0.20/2.00 or 0.40/4.00: 0.10 in both tiers. Cloud LIT-139 assigns 75% discount to 2.0, not 3.1. | no |
| GEM-CL-SESSION-32 | An orphaned 1M cache costs $756 over a week because its default TTL has no upper ceiling. | 4.50*168=$756, but the default expires after 60 minutes (LIT-139/625). A week-long charge requires a deliberately longer or renewed resource lifetime. | partly |
| GEM-CL-SESSION-83 | Native head forks necessarily reuse 100% of the parent's provider cache. | Exact scope, routing, compatible settings, boundaries and cache availability are still required (LIT-134/135/139). A native session fork is not a cache-hit guarantee. | no |

### Numbers and setup limits

Implicit retention has a 24-hour upper bound and no storage rent.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Context caching overview evidence within [[Sessions caching and compaction]]. Implicit retention has a 24-hour upper bound and no storage rent.

### Ours vs theirs

Implicit retention has a 24-hour upper bound and no storage rent. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Implicit retention has a 24-hour upper bound and no storage rent.

Related source identities: [[anthropicndpromptcache|LIT-134]], [[openaindpromptcache|LIT-135]], [[google2026developercache|LIT-138]], [[gem622-gemini-4-argon-guide|LIT-622]], [[gem623-firebase-caching-guide|LIT-623]], [[gem624-historical-vertex-cache-tutorial|LIT-624]], [[gem625-google-cache-notebook|LIT-625]], [[gem634-official-gemini-pricing|LIT-634]].
