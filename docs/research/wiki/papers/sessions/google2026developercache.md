---
key: google2026developercache
aliases: ["LIT-138"]
lit_ids: ["LIT-138"]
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
# Context caching

**Google** · Official publisher material; see fullcitation · 2026

**Full citation:** Google. *Context caching*. Google AI for Developers, page updated 2026-10-13 UTC. **URL:** [Gemini API guide](https://ai.google.dev/gemini-api/docs/caching).

Primary evidence: [source 1](https://ai.google.dev/gemini-api/docs/caching)

Stable key: `google2026developercache` · LIT aliases: LIT-138 · Area: `sessions`
<!-- /meta -->

## Claims

Origin: [LIT-138 in the completed audit](../../../literature/agent-sessions-caching-and-compaction.md#lit-138--gemini-developer-api-caching). Report: [supplied original](../../../2026-10-20-gpt6-pro/session-efficiency.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Google. *Context caching*. Google AI for Developers, page updated 2026-10-13 UTC. **URL:** [Gemini API guide](https://ai.google.dev/gemini-api/docs/caching).

**Report attribution:** SC-34. Its field name is correct for the documented current SDK, not a universal Gemini raw-response field. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

Related report-ledger rows (verbatim; claims retain their own verdicts):

| Claim ID | Report assertion | Evidence | Verdict |
|---|---|---|---|
| SC-34 | Gemini Developer API documents implicit caching from 2.5, current minimum table and `usage.total_cached_tokens`, but no implicit TTL guarantee. | LIT-138; current SDK/API scope matters | yes |

## Numbers

Documented minima: 2,048 for listed 2.5 models; 4,096 for listed newer models. No implicit TTL guarantee on this Developer API page.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Implicit caching is enabled by default on Gemini 2.5 and newer models and works in stateful and stateless modes. The page recommends large shared prefixes and nearby requests. It documents `usage.total_cached_tokens` for the current SDK surface and a model-specific minimum table: 2,048 for the listed 2.5 models and 4,096 for the listed newer models. It promises no specific implicit TTL here. The Interactions API and Gemini 4 Argon onward do not support explicit cache objects; supported older models use generateContent for that facility.

## For DMW

Design references: `T-4`, `T-5`, `CN-5`, `P-15`. Topic: [[Sessions caching and compaction]].

It promises no specific implicit TTL here. The Interactions API and Gemini 4 Argon onward do not support explicit cache objects; supported older models use generateContent for that facility.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SESSION-USAGE-01 — agrees with the design.** [T-12](../../../../components/threads.md#t-12--usage-fr-conn-7) records per-exchange usage and nulls for unknowns. **Suggestion:** retain provider-specific raw categories alongside normalized cache reads/writes, actual versus estimated costs, source, currency and a dated pricing reference; avoid double-counting cached input. Evidence: LIT-122, 134–139. Cumulative cost differences are reliable only across compatible observations with no reset or shared-session ambiguity.

## Open questions

Evidence gap: It promises no specific implicit TTL here. The Interactions API and Gemini 4 Argon onward do not support explicit cache objects; supported older models use generateContent for that facility.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-138 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** [Gemini Developer API caching](https://ai.google.dev/gemini-api/docs/caching)

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

The guide supports default implicit caching, model-specific minima and the current Interactions usage field. Explicit objects are excluded from Interactions and Argon onward.

### Checks, version and read scope

Implicit minimum table and explicit-cache API exclusion; page updated 2026-10-13.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-19 | KV prefix caching reduces repeated prefill and cached input cost; any arbitrary changed byte always destroys all cache reuse. | LIT-134/135/138 and 615 support the mechanism, but earlier reusable boundaries, provider rendering and request settings qualify the byte-level absolute. | partly |
| GEM-CL-SESSION-28 | Gemini implicit caching is default, has current model-specific minima, and Cloud durable entries last at most 24 hours. | LIT-138/139 support this. Report's blanket 6,144 for Argon/3.x hides exceptions and an Argon-guide discrepancy (LIT-622). | partly |
| GEM-CL-SESSION-29 | Gemini explicit caching uses manual resources with expiry and deletion; not supported for Argon/Interactions. | LIT-138/139/622–625; supported backend/model combinations remain required. | yes |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Implicit minimum table and explicit-cache API exclusion; page updated 2026-10-13.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Context caching evidence within [[Sessions caching and compaction]]. The guide supports default implicit caching, model-specific minima and the current Interactions usage field.

### Ours vs theirs

Explicit objects are excluded from Interactions and Argon onward. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Explicit objects are excluded from Interactions and Argon onward.

Related source identities: [[anthropicndpromptcache|LIT-134]], [[openaindpromptcache|LIT-135]], [[googlecloud2026cache|LIT-139]], [[gem622-gemini-4-argon-guide|LIT-622]], [[gem623-firebase-caching-guide|LIT-623]], [[gem624-historical-vertex-cache-tutorial|LIT-624]], [[gem625-google-cache-notebook|LIT-625]].
