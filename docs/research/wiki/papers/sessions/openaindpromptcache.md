---
key: openaindpromptcache
aliases: ["LIT-135"]
lit_ids: ["LIT-135"]
status: skimmed
relevance: core
dmw: ["T-4", "T-5", "CN-5", "P-15"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: documentation_cluster
tags: ["sessions"]
---
<!-- meta -->
# Prompt caching / API deployment checklist

**OpenAI** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** OpenAI. *Prompt caching* and *API deployment checklist*. Official API documentation cluster, undated living documents, retrieved 2026-10-19. **URLs:** [cache guide](https://developers.openai.com/api/docs/guides/prompt-caching), [deployment checklist](https://developers.openai.com/api/docs/guides/deployment-checklist).

Primary evidence: [source 1](https://developers.openai.com/api/docs/guides/prompt-caching) · [source 2](https://developers.openai.com/api/docs/guides/deployment-checklist)

Stable key: `openaindpromptcache` · LIT aliases: LIT-135 · Area: `sessions`
<!-- /meta -->

## Claims

Origin: [LIT-135 in the completed audit](../../../literature/agent-sessions-caching-and-compaction.md#lit-135--openai-prompt-caching-and-deployment-guidance). Report: [supplied original](../../../2026-10-20-gpt6-pro/session-efficiency.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** OpenAI. *Prompt caching* and *API deployment checklist*. Official API documentation cluster, undated living documents, retrieved 2026-10-19. **URLs:** [cache guide](https://developers.openai.com/api/docs/guides/prompt-caching), [deployment checklist](https://developers.openai.com/api/docs/guides/deployment-checklist).

**Report attribution:** SC-27 and SC-31–SC-33. Prefix changes can reduce reuse; they do not prove every compaction increases total cost. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

Related report-ledger rows (verbatim; claims retain their own verdicts):

| Claim ID | Report assertion | Evidence | Verdict |
|---|---|---|---|
| SC-26 | Canonical thread state, native sessions and prompt caches have distinct semantics; session reuse alone does not ensure a hit. | LIT-120, 127, 135–137 | yes |
| SC-27 | Shared stable content should precede volatile content for reusable prefixes. | LIT-134–135, 138 | yes |
| SC-31 | OpenAI GPT-5.6+ documents implicit/explicit boundaries and at least 30-minute reuse eligibility; older models differ. | LIT-135 | yes |
| SC-32 | OpenAI cache reuse is machine-local and depends on matching rendered context/settings. | LIT-135 | yes |
| SC-33 | OpenAI documents stable tools with call restrictions, prewarming and cached/write token reporting. | LIT-135 | yes |
| SC-47 | Deliberate compaction epochs are cheaper than repeatedly rewriting summaries. | LIT-135 supports prefix stability; net cost also depends on reduced input and write charges | partly |

## Numbers

Default minimum 30-minute lifetime in the documented newer-model path; settings are API/model-specific and do not guarantee a cache hit.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The cache guide documents exact prefix matching, machine-local availability, GPT-5.6-and-later explicit breakpoints, a default minimum 30-minute lifetime, prewarming, and separate cached/read and write usage. Earlier families have different retention settings. It recommends stable tools with request-level call restrictions. The deployment checklist separately advises stable content first, appended history, unchanged tool schemas, and model-specific cache controls. A session ID alone establishes neither cache identity nor a cache hit. These controls are API- and model-dependent.

## For DMW

Design references: `T-4`, `T-5`, `CN-5`, `P-15`. Topic: [[Sessions caching and compaction]].

Earlier families have different retention settings.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SESSION-PREFIX-01 — agrees with the design.** [P-15 E-4](../../../../components/processes.md#p-15--local-first-lazy-and-memoised) already places stable context first. **Suggestion:** extend deterministic rendering checks to tool ordering, schema versions and volatile suffix placement, with model/API-specific cache controls represented as route facts. Evidence: LIT-134–135, 138. Do not hardcode the checked tariffs or model minimums.

- **REC-SESSION-TOOLS-01 — agrees with the design.** [MCP tools/list](../../../../components/mcp-endpoint.md#transport) already lists a session-wide union while calls enforce per-turn allowances; [P-10](../../../../components/processes.md#p-10--how-skills-reach-the-agent-a-synced-folder-and-dmws-mcp) fixes skills for a session. **Suggestion:** preserve these stable definitions and enforce current permissions at call time; use supported deferred loading or call restrictions where available. Evidence: LIT-125, 135. Cache reuse never grants permission.

- **REC-SESSION-COMPACT-02 — new idea not yet covered.** The report recommends stable compaction epochs. **Suggestion:** compare total token cost and quality before choosing an epoch policy; a reduced context can save money despite a cache miss. [T-4](../../../../components/threads.md#t-4--turns-and-frozen-input) can record the selected method/version. Evidence: LIT-135–136; SC-47 remains conditional.

- **REC-SESSION-USAGE-01 — agrees with the design.** [T-12](../../../../components/threads.md#t-12--usage-fr-conn-7) records per-exchange usage and nulls for unknowns. **Suggestion:** retain provider-specific raw categories alongside normalized cache reads/writes, actual versus estimated costs, source, currency and a dated pricing reference; avoid double-counting cached input. Evidence: LIT-122, 134–139. Cumulative cost differences are reliable only across compatible observations with no reset or shared-session ambiguity.

## Open questions

Evidence gap: Earlier families have different retention settings.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-135 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** [OpenAI prompt caching](https://developers.openai.com/api/docs/guides/prompt-caching)

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Current GPT-5.6+ cache features are documented. Prewarm uses prompt_cache_options.prewarm, not max_tokens: 0. Model-dependent older pricing and route availability remain material.

### Checks, version and read scope

Current/earlier model table, writes/reads, lifetime, routing, prewarm and usage.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-19 | KV prefix caching reduces repeated prefill and cached input cost; any arbitrary changed byte always destroys all cache reuse. | LIT-134/135/138 and 615 support the mechanism, but earlier reusable boundaries, provider rendering and request settings qualify the byte-level absolute. | partly |
| GEM-CL-SESSION-25 | OpenAI GPT-5.6+ has implicit/explicit boundaries, 1,024 visible-token minimum, 1.25x writes and at least 30-minute eligible retention. | LIT-135; retention is not indefinite durability or a guarantee of a hit on every request. | yes |
| GEM-CL-SESSION-27 | All pre-GPT-5.6 models have a flat 50% cached discount and one universal 1,024–2,048 minimum. | LIT-135/635 show model/settings-dependent minimums and varying older tariffs; LIT-621 is overbroad. | no |
| GEM-CL-SESSION-58 | Append a new version/diff instead of rewriting old history to retain eligible stable prefixes. | LIT-134/135 support stable-prefix reuse. Correct authority and current version must remain explicit; net benefit is workload-dependent. | partly |
| GEM-CL-SESSION-62 | Normalize uncached input by subtracting cache reads/writes from every provider's input_tokens. | LIT-134 uses disjoint input/read/write counters; OpenAI LIT-135 input totals include cached/write components. One formula can undercount or go negative. | no |
| GEM-CL-SESSION-81 | Both Anthropic and OpenAI prewarm through max_tokens: 0. | LIT-134 supports that Anthropic syntax; LIT-135 uses prompt_cache_options.prewarm. They are not interchangeable. | partly |
| GEM-CL-SESSION-83 | Native head forks necessarily reuse 100% of the parent's provider cache. | Exact scope, routing, compatible settings, boundaries and cache availability are still required (LIT-134/135/139). A native session fork is not a cache-hit guarantee. | no |

### Numbers and setup limits

Current GPT-5.6+ cache features are documented. Prewarm uses prompt_cache_options.prewarm, not max_tokens: 0.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Prompt caching / API deployment checklist evidence within [[Sessions caching and compaction]]. Current GPT-5.6+ cache features are documented.

### Ours vs theirs

Prewarm uses prompt_cache_options.prewarm, not max_tokens: 0. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Prewarm uses prompt_cache_options.prewarm, not max_tokens: 0.

Related source identities: [[anthropicndpromptcache|LIT-134]], [[google2026developercache|LIT-138]], [[googlecloud2026cache|LIT-139]], [[gem621-packet-ai-cache-savings-guide|LIT-621]], [[gem635-official-openai-pricing|LIT-635]].
