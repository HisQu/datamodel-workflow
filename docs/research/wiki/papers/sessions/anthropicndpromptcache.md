---
key: anthropicndpromptcache
aliases: ["LIT-134"]
lit_ids: ["LIT-134"]
status: skimmed
relevance: core
dmw: ["T-4", "T-5", "CN-5", "P-15"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: documentation
tags: ["sessions"]
---
<!-- meta -->
# Prompt caching

**Anthropic** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Anthropic. *Prompt caching*. Claude Platform documentation, undated living document, retrieved 2026-10-19. **URL:** [official guide](https://platform.claude.com/docs/en/build-with-claude/prompt-caching).

Primary evidence: [source 1](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)

Stable key: `anthropicndpromptcache` · LIT aliases: LIT-134 · Area: `sessions`
<!-- /meta -->

## Claims

Origin: [LIT-134 in the completed audit](../../../literature/agent-sessions-caching-and-compaction.md#lit-134--anthropic-prompt-caching). Report: [supplied original](../../../2026-10-20-gpt6-pro/session-efficiency.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Anthropic. *Prompt caching*. Claude Platform documentation, undated living document, retrieved 2026-10-19. **URL:** [official guide](https://platform.claude.com/docs/en/build-with-claude/prompt-caching).

**Report attribution:** SC-27–SC-30 and rate assumptions in SC-40–SC-41. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

Related report-ledger rows (verbatim; claims retain their own verdicts):

| Claim ID | Report assertion | Evidence | Verdict |
|---|---|---|---|
| SC-27 | Shared stable content should precede volatile content for reusable prefixes. | LIT-134–135, 138 | yes |
| SC-28 | Anthropic supports automatic/explicit breakpoints, four slots, 20-block lookup and five-minute/one-hour TTLs. | LIT-134 | yes |
| SC-29 | The report's Sonnet 5.5 tariffs and 1.25×/2× write, 0.05× read multipliers match the checked table. | LIT-134, dated model-specific facts | yes |
| SC-30 | Anthropic append-only automatic caching and placing a boundary before volatile content preserve reusable prefixes. | LIT-134 | yes |
| SC-40 | Twenty perfect-hit turns over a 20k prefix cost $0.088 versus $0.80 under the stated Sonnet five-minute rates: 89% less. | Report arithmetic using LIT-134; 0.020×(2.5+19×0.1)=0.088 | yes |
| SC-41 | One-hour writes give about 85.3% prefix savings in that example. | Report arithmetic using LIT-134; 1−(2+19×0.05)/20=85.25% | yes |

## Numbers

Four breakpoints, 20-block lookup, five-minute/one-hour writes. Checked Sonnet 5.5 tariffs $2/$2.50/$4/$0.10 per million ordinary/write/write/read tokens. Conditions remain dated.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Caching follows the tools/system/messages prefix. Automatic caching requires a request setting; explicit block breakpoints are also available. The documented limit is four breakpoints with a 20-block lookup window. Five-minute entries refresh on reuse; one-hour entries cost more to write. Changed tools invalidate downstream prefixes. Usage distinguishes ordinary input, cache creation and reads. The checked Sonnet 5.5 row lists $2, $2.50, $4 and $0.10 per million tokens for ordinary input, five-minute writes, one-hour writes and reads respectively. These are dated facts, not universal model constants.

## For DMW

Design references: `T-4`, `T-5`, `CN-5`, `P-15`. Topic: [[Sessions caching and compaction]].

These are dated facts, not universal model constants.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SESSION-PREFIX-01 — agrees with the design.** [P-15 E-4](../../../../components/processes.md#p-15--local-first-lazy-and-memoised) already places stable context first. **Suggestion:** extend deterministic rendering checks to tool ordering, schema versions and volatile suffix placement, with model/API-specific cache controls represented as route facts. Evidence: LIT-134–135, 138. Do not hardcode the checked tariffs or model minimums.

- **REC-SESSION-USAGE-01 — agrees with the design.** [T-12](../../../../components/threads.md#t-12--usage-fr-conn-7) records per-exchange usage and nulls for unknowns. **Suggestion:** retain provider-specific raw categories alongside normalized cache reads/writes, actual versus estimated costs, source, currency and a dated pricing reference; avoid double-counting cached input. Evidence: LIT-122, 134–139. Cumulative cost differences are reliable only across compatible observations with no reset or shared-session ambiguity.

## Open questions

Evidence gap: These are dated facts, not universal model constants.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-134 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** [Claude prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The guide confirms four breakpoints, current TTLs, prewarm and model-specific minimums. The report misstates several older-model minimums and overstates guaranteed hits.

### Checks, version and read scope

Price table, minimums, TTL start, cache availability, prewarm and usage.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-19 | KV prefix caching reduces repeated prefill and cached input cost; any arbitrary changed byte always destroys all cache reuse. | LIT-134/135/138 and 615 support the mechanism, but earlier reusable boundaries, provider rendering and request settings qualify the byte-level absolute. | partly |
| GEM-CL-SESSION-21 | Anthropic supports auto caching, up to four explicit breakpoints and tools/system/messages prefix order. | LIT-134. | yes |
| GEM-CL-SESSION-22 | Five-minute hits refresh TTL from request start; 1.25x pays back after one reuse, 2x after two against uncached processing. | LIT-134/588; arithmetic conditional on the same prefix and eligible hits. | yes |
| GEM-CL-SESSION-23 | Opus 4.8 and Sonnet 4.6 minimum is 2,048; Haiku 4.5 minimum is 1,024. | LIT-134 instead lists 1,024 for the first two and 4,096 for Haiku 4.5. | no |
| GEM-CL-SESSION-24 | Anthropic on Bedrock has a 30-minute TTL; batch discounts can stack with caching. | LIT-618/619 put the cited 30-minute discussion on GPT-5.6. Batch stacking is separately supported by LIT-134; the Claude TTL attribution fails. | partly |
| GEM-CL-SESSION-58 | Append a new version/diff instead of rewriting old history to retain eligible stable prefixes. | LIT-134/135 support stable-prefix reuse. Correct authority and current version must remain explicit; net benefit is workload-dependent. | partly |
| GEM-CL-SESSION-62 | Normalize uncached input by subtracting cache reads/writes from every provider's input_tokens. | LIT-134 uses disjoint input/read/write counters; OpenAI LIT-135 input totals include cached/write components. One formula can undercount or go negative. | no |
| GEM-CL-SESSION-81 | Both Anthropic and OpenAI prewarm through max_tokens: 0. | LIT-134 supports that Anthropic syntax; LIT-135 uses prompt_cache_options.prewarm. They are not interchangeable. | partly |
| GEM-CL-SESSION-83 | Native head forks necessarily reuse 100% of the parent's provider cache. | Exact scope, routing, compatible settings, boundaries and cache availability are still required (LIT-134/135/139). A native session fork is not a cache-hit guarantee. | no |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Price table, minimums, TTL start, cache availability, prewarm and usage.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Prompt caching evidence within [[Sessions caching and compaction]]. The guide confirms four breakpoints, current TTLs, prewarm and model-specific minimums.

### Ours vs theirs

The report misstates several older-model minimums and overstates guaranteed hits. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? The report misstates several older-model minimums and overstates guaranteed hits.

Related source identities: [[openaindpromptcache|LIT-135]], [[google2026developercache|LIT-138]], [[googlecloud2026cache|LIT-139]], [[gem588-respan-claude-caching-guide|LIT-588]], [[gem618-aws-bedrock-cache-guide|LIT-618]], [[gem619-tensormesh-cache-pricing-guide|LIT-619]].
