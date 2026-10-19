# Forkable session efficiency: secondary-claim audit

Checked **2026-10-19**, starting at **11:09 UTC / 13:09 Europe/Berlin (CEST, UTC+02:00)**. The report folder is labelled 2026-10-20. That is not the check date. No future implementation or publication was assumed verified.

Scope: the complete body and citation map of [Efficient Forkable Agent Sessions](../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Source provenance: captured Gemini report. This audits its new secondary claims. It does not replace [the completed original audit](../agent-sessions-caching-and-compaction.md), whose LIT-120–142 and SC-01–50 were read. Other existing literature registers were searched for exact source reuse. LIT-110 is reused from [the capability audit](../provider-capability-apis-and-registries.md). LLMLingua is distinct from the original audit's LongLLMLingua; CompactionRL v1 and v2 remain separate identities.

Only this audit file is written. No specification, original report, index, metadata, wiki or implementation is changed. No private records, secrets, local agent transcripts or databases were accessed. No model experiment was run. No containers or downloaded corpus files were created; there is no reclaimed scratch space to report.

## Takeaway

The useful advice remains: canonical evidence first, compatible native-session reuse, stable prompt rendering, bounded local reads, and measured costs. The report adds a plausible clearing-plus-summary experiment. It does **not** establish an optimal portable reconstruction policy, guaranteed exact-reference retention, sub-second TTFT or 92% DMW savings.

Material corrections include the archived OpenCode identity, OTRC's actual mechanism, estimated versus invoiced benchmark cost, mixed CompactionRL revisions, older Claude minimums, the misplaced Bedrock TTL, model-specific OpenAI discounts, API-specific prewarm syntax and inclusive reasoning accounting. Several new provider features really are documented on the check date. They must not be dismissed solely because their names are recent, nor compiled into permanent model facts.

## Counts and method

- **Citation coverage: 69/69 IDs**, 1–69, covered below. They contain **68 actual HTTP(S) URLs plus one placeholder**. All 68 actual URLs were attempted directly.
- **Supplied-URL reachability: 65/68** returned a matching source or readable web representation. **64/68 supplied URLs yielded relevant readable body evidence**. Citation 22 yielded only a matching video title/shell. Supplied URLs 25 and 31 were blocked; 63 was missing. The official source for 25 was recovered elsewhere.
- **Source register: 71 distinct entries**, comprising **61 new IDs, LIT-580–640**, and **10 reused IDs**. Of these, **61 entries resolve the citation map** and **10 are supplementary primary checks or separately named methods/evidence**. Exact paper mirrors and related official-page clusters are counted once as documented below.
- **Verified source identity with at least one working URL: 68/71**. **Unresolved identities: 3/71**, LIT-591, 603 and 626. A working title-only video identifies a page but does not verify its substantive claims.
- **Source-entry support verdicts, denominator 71: yes 20; partly 42; no 4; not verifiable 5.**
- **Citation-attribution verdicts, denominator 69: yes 18; partly 43; no 4; not verifiable 4.** These are source-level bundles, not a count of every assertion attached to a frequently reused citation.
- **Independent report claim bundles, denominator 87: yes 15; partly 31; no 20; not verifiable 21.** IDs GEM-CL-SESSION-01–87 are exhaustive for the substantive assertions grouped in this audit; repeated assertions count once. Different support strengths are split. Recommendations are advice and are not added to this denominator.

“Yes” means bounded support, not support for the whole report. “Partly” means an assertion combines supported material with an error, missing condition or extrapolation. “No” means the checked evidence conflicts with the stated assertion. “Not verifiable” means insufficient accessible evidence or an untested prediction. Identity, reachability and support are separate.

Each supplied citation was opened. Independent HTTP fetches were batched and parsed in memory when the web representation failed or omitted relevant text. Security challenges are reported, not treated as source bodies. Official pages, raw source and exact arXiv revisions were read for technical conclusions. Search snippets were discovery only. HTML paper bodies were read for the two recent studies; LLMLingua's method, evaluation settings and discussion were also read. No PDFs were saved.

The share-data appendix reports 374 raw URLs. It includes favicon wrappers, text fragments, chart assets, visual placeholders and uncited discovery links. These are not 374 independent citations. The denominator above is the report's explicit 69-ID map; named in-body sources are additionally resolved below. The `googleusercontent.com/visual_element_*` placeholders do not supply readable figures or simulation data.

## Citation coverage table

Every row preserves the supplied URL. “Primary resolution” gives the controlling source where available; secondary records remain separately numbered. Detailed claim verdicts follow later.

| Citation ID | Supplied URL | Primary resolution / source identity | Open/check outcome | Attribution support |
|---|---|---|---|---|
| 1 | [supplied 1](https://agentclientprotocol.com/protocol/v1/overview) | LIT-580 | Opened; relevant body read | partly |
| 2 | [supplied 2](https://github.com/agentclientprotocol/agent-client-protocol/blob/main/docs/protocol/v1/session-setup.mdx) | LIT-120 | Opened; relevant body read | partly |
| 3 | [supplied 3](https://arxiv.org/html/2609.32961v1) | LIT-581 | Opened; relevant body read | partly |
| 4 | [supplied 4](https://zylos.ai/research/2026-04-21-agent-context-compaction-long-running-sessions/) | Original numeric evidence not traced; LIT-582 | Opened; relevant body read | partly |
| 5 | [supplied 5](https://tianpan.co/blog/2026/02/26/context-engineering-memory-compaction-tool-clearing) | Original trajectory not traced; LIT-583 | Opened; relevant body read | partly |
| 6 | [supplied 6](https://dev.to/gonewx/day-3-with-claude-code-how-i-stopped-losing-my-work-to-compaction-real-workflow-51gp) | LIT-584 anecdote; LIT-125 official limitations | Opened; relevant body read | partly |
| 7 | [supplied 7](https://www.firecrawl.dev/blog/prompt-caching) | LIT-134/135/138, 631–637 | Web error; HTTP 200 article read | partly |
| 8 | [supplied 8](https://www.morphllm.com/context-compaction) | LIT-586 | Web body read; HTTP 429 | partly |
| 9 | [supplied 9](https://agentclientprotocol.com/announcements/session-close-stabilized) | LIT-587 | Opened; relevant body read | yes |
| 10 | [supplied 10](https://agentclientprotocol.com/announcements/session-resume-stabilized) | LIT-120 | Opened; relevant body read | yes |
| 11 | [supplied 11](https://agentclientprotocol.com/rfds/session-fork) | LIT-121 | Opened; relevant body read | yes |
| 12 | [supplied 12](https://www.respan.ai/articles/claude-prompt-caching) | LIT-134, 633 | Opened; relevant body read | partly |
| 13 | [supplied 13](https://developers.openai.com/api/docs/guides/prompt-caching) | LIT-135 | Opened; relevant body read | partly |
| 14 | [supplied 14](https://coolhandlabs.com/updates/llm-prompt-caching-gemini-how-to-and-pro-tips) | LIT-139, 634 | Opened; relevant body read | partly |
| 15 | [supplied 15](https://agentpatterns.ai/context-engineering/compaction-policy-latency-and-cost/) | LIT-581 | Opened; relevant body read | partly |
| 16 | `unknown_url` | LIT-591 | No URL: placeholder | not verifiable |
| 17 | [supplied 17](https://medium.com/@j3ffyang/agent-session-persistence-in-opencode-9c3440448c06) | LIT-130, 638 | Web body read; direct HTTP 403 | partly |
| 18 | [supplied 18](https://github.com/pingdotgg/t3code) | LIT-593 | Opened; relevant body read | partly |
| 19 | [supplied 19](https://code.claude.com/docs/en/how-claude-code-works) | LIT-125 | Opened; relevant body read | partly |
| 20 | [supplied 20](https://pyshine.com/T3Code-Minimal-Web-GUI-Coding-Agents/) | LIT-593; exact reaper not traced | Opened; relevant body read | partly |
| 21 | [supplied 21](https://github.com/pingdotgg/t3code/blob/main/AGENTS.md) | LIT-593 | Opened; relevant body read | partly |
| 22 | [supplied 22](https://www.youtube.com/watch?v=vP1a338JSKI) | LIT-595 shell; LIT-593 related only | HTTP 200 title/shell only; no video/transcript | not verifiable |
| 23 | [supplied 23](https://code.claude.com/docs/en/checkpointing) | LIT-596 | Opened; relevant body read | partly |
| 24 | [supplied 24](https://code.claude.com/docs/en/sessions) | LIT-597 | Opened; relevant body read | yes |
| 25 | [supplied 25](https://www.npmjs.com/package/@agentclientprotocol/claude-agent-acp) | LIT-598 official repository | Supplied npm 403; official README opened | yes |
| 26 | [supplied 26](https://github.com/opencode-ai/opencode) | LIT-599 archived project; current LIT-130/638 differs | Opened; relevant body read | no |
| 27 | [supplied 27](https://opencode.ai/docs/agents/) | LIT-130 | Opened; relevant body read | partly |
| 28 | [supplied 28](https://agentclientprotocol.com/get-started/agents) | LIT-600 | Opened; relevant body read | yes |
| 29 | [supplied 29](https://opencode.ai/v2/docs/api/) | LIT-601 | Opened; relevant body read | partly |
| 30 | [supplied 30](https://goose-docs.ai/docs/guides/acp-providers/) | LIT-602 | Opened; relevant body read | partly |
| 31 | [supplied 31](https://medium.com/@danushidk507/context-engineering-in-codex-how-coding-agents-manage-long-conversations-and-large-codebases-5f9a13a825ec) | No exact resolution; LIT-603 | Web error and HTTP 403; no readable result | not verifiable |
| 32 | [supplied 32](https://www.codeagentswarm.com/en/guides/t3-code-vs-codeagentswarm) | LIT-593 | Opened; relevant body read | partly |
| 33 | [supplied 33](https://agentic-ai.readthedocs.io/en/latest/Standards/agent-client-protocol/) | LIT-580/606 | Opened; relevant body read | partly |
| 34 | [supplied 34](https://agentclientprotocol.com/get-started/introduction) | LIT-606 | Opened; relevant body read | yes |
| 35 | [supplied 35](https://circleci.com/blog/acp-vs-mcp-whats-the-difference-for-agentic-coding/) | LIT-606 | Opened; relevant body read | yes |
| 36 | [supplied 36](https://github.com/agentclientprotocol/agent-client-protocol/blob/main/CHANGELOG.md) | LIT-608 | Opened; relevant body read | partly |
| 37 | [supplied 37](https://hexdocs.pm/acpex/protocol_overview.html) | LIT-580, 120 | Opened; relevant body read | partly |
| 38 | [supplied 38](https://agentclientprotocol.com/protocol/v1/session-setup) | LIT-120 | Opened; relevant body read | partly |
| 39 | [supplied 39](https://agentclientprotocol.com/rfds/v2/required-session-methods) | LIT-123 | Opened; relevant body read | partly |
| 40 | [supplied 40](https://agentclientprotocol.com/rfds/session-resume) | LIT-120 | Opened; relevant body read | yes |
| 41 | [supplied 41](https://agentclientprotocol.com/rfds/session-list) | LIT-610 | Opened; relevant body read | partly |
| 42 | [supplied 42](https://agentclientprotocol.com/updates) | LIT-608 | Opened; relevant body read | partly |
| 43 | [supplied 43](https://agentclientprotocol.com/rfds/session-close) | LIT-587 | Opened; relevant body read | yes |
| 44 | [supplied 44](https://agentclientprotocol.com/protocol/v1/session-config-options) | LIT-110 | Opened; relevant body read | partly |
| 45 | [supplied 45](https://agentclientprotocol.com/protocol/v1/session-modes) | LIT-611 | Opened; relevant body read | yes |
| 46 | [supplied 46](https://pub.dev/documentation/dart_acp/latest/) | LIT-612 | Opened; relevant body read | partly |
| 47 | [supplied 47](https://skills.snappy.ai/skills/snappy-agent-host) | LIT-613 host-specific bundle | Opened; relevant body read | partly |
| 48 | [supplied 48](https://www.verdent.ai/guides/gemini-3-1-pro-pricing) | LIT-634 | Opened; relevant body read | partly |
| 49 | [supplied 49](https://www.min.io/blog/prompt-caching-stop-paying-gpus-to-read-the-same-prompt-twice) | LIT-615 vendor explanation; LIT-134/135 | Opened; relevant body read | partly |
| 50 | [supplied 50](https://ai.google.dev/gemini-api/docs/caching) | LIT-138 | Opened; relevant body read | yes |
| 51 | [supplied 51](https://www.finout.io/blog/anthropic-api-pricing) | LIT-633 | Opened; relevant body read | partly |
| 52 | [supplied 52](https://pecollective.com/tools/claude-pricing-guide/) | LIT-134/633 | Opened; relevant body read | partly |
| 53 | [supplied 53](https://aws.amazon.com/blogs/machine-learning/optimizing-cost-and-latency-with-amazon-bedrock-prompt-caching/) | LIT-618 | Opened; relevant body read | no |
| 54 | [supplied 54](https://www.tensormesh.ai/learn/anthropic-prompt-caching-pricing) | LIT-134/618 | Web body read; direct HTTP 403 | no |
| 55 | [supplied 55](https://crazyrouter.com/en/blog/claude-sonnet-4-6-pricing) | LIT-633 | Opened; relevant body read | partly |
| 56 | [supplied 56](https://packet.ai/blog/prompt-caching-cost-savings) | LIT-135/635 | Opened; relevant body read | no |
| 57 | [supplied 57](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/context-cache/context-cache-overview) | LIT-139 | Opened; relevant body read | partly |
| 58 | [supplied 58](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-argon) | LIT-622 | Opened; relevant body read | yes |
| 59 | [supplied 59](https://firebase.google.com/docs/ai-logic/context-caching) | LIT-623 | Opened; relevant body read | partly |
| 60 | [supplied 60](https://medium.com/google-cloud/vertex-ai-context-caching-with-gemini-189117418b67) | LIT-624 historical example; current LIT-139 | Web body read; direct HTTP 403 | yes |
| 61 | [supplied 61](https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/context-caching/intro_context_caching.ipynb) | LIT-625 | GitHub viewer shell; raw notebook read | yes |
| 62 | [supplied 62](https://arxiv.org/abs/2609.32961) | LIT-581 | Opened; relevant body read | partly |
| 63 | [supplied 63](https://dissecting-ai.dev/papers/public/d50f6757-3686-4119-9352-cf5962980477) | LIT-581 recovered paper; missing wrapper LIT-626 | Web error; HTTP 404 | not verifiable |
| 64 | [supplied 64](https://www.alphaxiv.org/abs/2609.32961) | LIT-581 exact paper mirror | Opened; relevant body read | partly |
| 65 | [supplied 65](https://huggingface.co/papers/2607.05378) | LIT-627 v1 | Opened; relevant body read | yes |
| 66 | [supplied 66](https://blakecrosley.com/blog/context-compaction-training-objective) | LIT-627 v1; commentary LIT-628 | Opened; relevant body read | yes |
| 67 | [supplied 67](https://arxiv.org/html/2607.05378v2) | LIT-629 v2; v1 figures differ | Opened; relevant body read | partly |
| 68 | [supplied 68](https://platform.claude.com/docs/en/build-with-claude/prompt-caching) | LIT-134 | Opened; relevant body read | partly |
| 69 | [supplied 69](https://medium.com/@michael.hannecke/prompt-caching-explained-what-it-is-what-it-isnt-and-when-to-use-it-9f5c6fce7bdb) | LIT-630; bounded mechanism LIT-135 | Web body read; direct HTTP 403 | yes |

## Reused source identities: independent attribution checks

Full citations and English source summaries remain in the linked original registers. These are the exact previously verified sources, not fresh IDs for related pages. All ten cited sources were reopened here. Their new attribution verdicts can differ from their earlier verdicts. Check date for every row: **2026-10-19**.

| LIT ID and original record | Exact source reopened | English summary for this audit | Report claims | Evidence read | New support |
|---|---|---|---|---|---|
| [LIT-110](../provider-capability-apis-and-registries.md) | [ACP session configuration](https://agentclientprotocol.com/protocol/v1/session-config-options) | Config options expose agent-defined settings. They do not standardize a writable ThreadBudgetPolicy or guarantee a thinking/output control. | GEM-CL-SESSION-05, 67–69 | Initial configOptions, setter response and relationship to modes. | partly |
| [LIT-120](../agent-sessions-caching-and-compaction.md) | [ACP v1 restore](https://agentclientprotocol.com/protocol/v1/session-setup) | Resume avoids client history replay when advertised. Load replays retained history. The setup example returns an object rather than the report's null, and additional roots require their own capability. | GEM-CL-SESSION-03–04 | Load/resume responses, capability gates and Additional Workspace Roots; resume RFD and April announcement reopened. | partly |
| [LIT-121](../agent-sessions-caching-and-compaction.md) | [ACP fork proposal](https://agentclientprotocol.com/rfds/session-fork) | The draft returns an active child and leaves arbitrary-message boundaries for a possible extension. This supports capability-gated local acceleration, not a portable historical fork. | GEM-CL-SESSION-08 | Request, capability example, active fork clarification and optional-message future. | yes |
| [LIT-123](../agent-sessions-caching-and-compaction.md) | [ACP v2 session proposal](https://agentclientprotocol.com/rfds/v2/required-session-methods) | The required lifecycle applies to agents advertising the proposed v2 session capability. It is draft v2 behavior, not unconditional stable-v1 baseline support. | GEM-CL-SESSION-03, 06–07 | Elevator pitch, capability condition and replay/load transition. | partly |
| [LIT-125](../agent-sessions-caching-and-compaction.md) | [Claude Code lifecycle](https://code.claude.com/docs/en/how-claude-code-works) | The official guide supports local resume/fork and clearing before summarization. It does not establish a fixed universal 95–97% auto-compaction threshold. | GEM-CL-SESSION-17–18, 49 | Sessions and automatic context management. | partly |
| [LIT-130](../agent-sessions-caching-and-compaction.md) | [Current OpenCode agents and config](https://opencode.ai/docs/agents/) | Hidden compaction/title/summary agents and Explore/Scout are documented. Current configuration says pruning defaults to false. This differs from the report's automatic-pruning statement. | GEM-CL-SESSION-12–14 | Built-in agents; config compaction block reopened at https://opencode.ai/docs/config/. | partly |
| [LIT-134](../agent-sessions-caching-and-compaction.md) | [Claude prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching) | The guide confirms four breakpoints, current TTLs, prewarm and model-specific minimums. The report misstates several older-model minimums and overstates guaranteed hits. | GEM-CL-SESSION-19–24, 51, 82, 87 | Price table, minimums, TTL start, cache availability, prewarm and usage. | partly |
| [LIT-135](../agent-sessions-caching-and-compaction.md) | [OpenAI prompt caching](https://developers.openai.com/api/docs/guides/prompt-caching) | Current GPT-5.6+ cache features are documented. Prewarm uses prompt_cache_options.prewarm, not max_tokens: 0. Model-dependent older pricing and route availability remain material. | GEM-CL-SESSION-19, 25–27, 63, 81–82, 87 | Current/earlier model table, writes/reads, lifetime, routing, prewarm and usage. | partly |
| [LIT-138](../agent-sessions-caching-and-compaction.md) | [Gemini Developer API caching](https://ai.google.dev/gemini-api/docs/caching) | The guide supports default implicit caching, model-specific minima and the current Interactions usage field. Explicit objects are excluded from Interactions and Argon onward. | GEM-CL-SESSION-28–29, 62 | Implicit minimum table and explicit-cache API exclusion; page updated 2026-10-13. | yes |
| [LIT-139](../agent-sessions-caching-and-compaction.md) | [Google Cloud caching](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/context-cache/context-cache-overview) | Implicit retention has a 24-hour upper bound and no storage rent. Explicit discounts and minima are model/API dependent; the report overgeneralizes both. | GEM-CL-SESSION-28–32, 57 | Storage costs, model lists, limits and cache isolation; page updated 2026-10-15. | partly |

The earlier audit's LIT-122/124/128/131/132/136 remain background comparisons, not additional newly counted register entries. LIT-124's official compaction RFD was reopened. LIT-122's turn-usage URL failed on this pass; the public changelog was read and the earlier audit's completed-session/draft-turn distinction is retained. No new verdict is inferred from that failed URL.

## New source register

Claim references below abbreviate GEM-CL-SESSION- followed by the listed number. Every record has its own identity verdict, support verdict and check date. A listed supplied URL is not automatically a verified working URL when its access limitation is stated. Supplementary working primary URLs are explicit.

### LIT-580 · ACP v1 overview and transports

**Full citation:** Agent Client Protocol contributors. Overview; Transports. ACP v1 specification. Undated living documents; retrieved 2026-10-19.

**URLs:** [source](https://agentclientprotocol.com/protocol/v1/overview); [additional evidence 1](https://agentclientprotocol.com/protocol/v1/transports) **Citation IDs:** 1.

ACP defines bidirectional JSON-RPC and capability negotiation. Its standard local transport is stdio. Streamable HTTP is still a draft. Custom transports are possible.

**Attributed report claims:** 01–03: protocol baseline, field spelling, remote-transport status. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** Overview: methods and argument requirements; Transports: stdio and draft HTTP.

### LIT-581 · Beyond Token Savings, v1

**Full citation:** Ritul Satish, Prasoon Sinha, Akiho Kawada, Neeraja J. Yadwadkar. Beyond Token Savings: A Systematic Study of Context Compression in LLM Agents. arXiv:2609.32961v1, 2026-09-26. Preprint; no peer-reviewed venue established.

**URLs:** [source](https://arxiv.org/html/2609.32961v1); [additional evidence 1](https://arxiv.org/abs/2609.32961); [additional evidence 2](https://www.alphaxiv.org/abs/2609.32961) **Citation IDs:** 3, 62, 64.

The study varies compression across models and tasks. It reports lower token use without uniform quality, latency or cost gains. Its monetary metric is estimated input cost, excluding output billing.

**Attributed report claims:** 38–45: benchmark design, ratios, policy meanings, threshold ablation and task churn. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** Full HTML: §§2–4, Appendix A.2 and A.5.2; abstract metadata. alphaXiv is a mirror, not a second experiment.

### LIT-582 · Zylos context-compaction review

**Full citation:** Zylos Research. Agent Context Compaction for Long-Running Sessions: Techniques and Tradeoffs. Zylos, 2026-04-21. No individual byline established.

**URLs:** [source](https://zylos.ai/research/2026-04-21-agent-context-compaction-long-running-sessions/) **Citation IDs:** 4.

This secondary review surveys summarization, external memory and retrieval. Its quadratic-cost argument applies to repeated growing input. It does not establish a universal workload ratio or DMW latency.

**Attributed report claims:** 46: broad cost-growth narrative. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** Executive Summary and strategies; secondary review, not a DMW experiment.

### LIT-583 · Context-engineering production advice

**Full citation:** Tian Pan. Context Engineering: Memory, Compaction, and Tool Clearing for Production Agents. Personal technical blog, URL dated 2026-02-26; retrieved 2026-10-19.

**URLs:** [source](https://tianpan.co/blog/2026/02/26/context-engineering-memory-compaction-tool-clearing) **Citation IDs:** 5.

The article distinguishes lossy summaries, mechanical clearing and external memory. Its large compression example is explicitly a summary. Its window percentages and budget allocations are practical suggestions with limited empirical provenance.

**Attributed report claims:** 46–48, 59–60, 68–71: 100:1, 96%, 120:1, pre-rot thresholds, allocations and subagent sizes. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** Compaction; Tool-Result Clearing; Practical Configuration; Measurement sections.

### LIT-584 · Compaction workflow anecdote

**Full citation:** gonewx (handle; full name not established). Day 3 with Claude Code: How I Stopped Losing My Work to Compaction (Real Workflow). DEV Community. Page metadata last updated 2026-10-18; original publication date not established.

**URLs:** [source](https://dev.to/gonewx/day-3-with-claude-code-how-i-stopped-losing-my-work-to-compaction-real-workflow-51gp) **Citation IDs:** 6.

The author describes losing decisions, conventions, unfinished work and file relationships. Written state and focused compact prompts are suggested safeguards. This is an experience report, without a controlled failure-frequency study.

**Attributed report claims:** 49, 54–55: retention categories and deterministic verification extrapolation. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** What Compaction Actually Destroys; workflow and preservation advice.

### LIT-585 · Cross-provider caching guide

**Full citation:** Hiba Fathima. Prompt Caching: How It Works, What It Costs, and How to Keep the Cache Hitting. Firecrawl blog, 2026-10-18.

**URLs:** [source](https://www.firecrawl.dev/blog/prompt-caching) **Citation IDs:** 7.

The guide combines provider documentation, gateway statistics and a toy cost example. It is useful discovery material. Its timestamp example is a calculation, not a measured agent benchmark. Primary checks below qualify several extrapolations.

**Attributed report claims:** 19–37, 61–65, 72–78: provider comparison, routing, diagnostics and savings attributions. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** Full article fetched by HTTP after web open failed; price table, timestamp example, Requesty and LangChain links.

### LIT-586 · Morph deletion-compaction guide

**Full citation:** Morph / AutoInfra, Inc. Context Compaction: Delete Noise, Keep Signal. Vendor technical guide. Undated living page; retrieved 2026-10-19.

**URLs:** [source](https://www.morphllm.com/context-compaction) **Citation IDs:** 8.

Morph advertises line deletion, 33,000+ tokens/s, 98% verbatim accuracy and 50–70% reduction. These are vendor claims. A 98% matching-line measure does not establish lossless retention or zero semantic errors.

**Attributed report claims:** 50–53: product figures, strict-compaction terminology and identifier guarantees. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** Readable web text: product metrics, benchmark comparison and FAQ. Direct HTTP hit a 429 security challenge.

### LIT-587 · ACP session close

**Full citation:** @SteffenDE; Agent Client Protocol contributors. Closing active sessions. ACP RFD, Completed; announcement Session Close is stabilized, 2026-04-23.

**URLs:** [source](https://agentclientprotocol.com/announcements/session-close-stabilized); [additional evidence 1](https://agentclientprotocol.com/rfds/session-close) **Citation IDs:** 9, 43.

Close cancels active work and releases session resources while retaining the parent protocol process. It is capability-gated in v1. This is lifecycle cleanup, not deletion of the canonical DMW history.

**Attributed report claims:** 07: close behavior and stabilization. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19. **Evidence read / access:** RFD lifecycle requirements and dated announcement.

### LIT-588 · Respan Claude caching guide

**Full citation:** Dylan Cable. Claude Prompt Caching: Pricing, 5-Min vs 1-Hour TTL (2026). Respan, 2026-10-13.

**URLs:** [source](https://www.respan.ai/articles/claude-prompt-caching) **Citation IDs:** 12.

The guide explains prefix ordering, write premiums, refreshed TTLs and reuse economics. Its current Haiku 4.5 minimum is 4,096, unlike the audited report's 1,024. Official documentation controls the technical verdict.

**Attributed report claims:** 20–24: Anthropic mechanics and reuse arithmetic. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** Pricing, TTL, invalidation and minimum-length sections.

### LIT-589 · Gemini cache-rent analysis

**Full citation:** Coolhand Labs. Gemini context caching: the only cache that bills you for doing nothing. 2026-08-17. No individual byline established.

**URLs:** [source](https://coolhandlabs.com/updates/llm-prompt-caching-gemini-how-to-and-pro-tips) **Citation IDs:** 14.

The article warns about explicit cache storage rent and recommends job-scoped lifetimes. Break-even depends on input rates, storage duration, creation cost and reuse. Its hourly shortcut is not a complete finite-job calculation.

**Attributed report claims:** 29–32: rent, break-even and cleanup advice. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** Full article: rent calculations and batch lifecycle advice.

### LIT-590 · Compaction policy commentary

**Full citation:** AgentPatterns.ai contributors. Scoring a Compaction Policy on Latency and Billed Cost. Undated living article; retrieved 2026-10-19.

**URLs:** [source](https://agentpatterns.ai/context-engineering/compaction-policy-latency-and-cost/) **Citation IDs:** 15.

This commentary links to Satish and colleagues and explicitly calls the cost estimates input-cost estimates. It does not test the proposed DMW hybrid. Its workload qualifications are stronger than the report's governing-law language.

**Attributed report claims:** 38–45, 56–60: paper interpretation and policy extrapolation. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** Cost qualification, task turnover and threshold discussion; original paper independently read.

### LIT-591 · Unresolved citation 16

**Full citation:** Report citation 16: title None; URL unknown_url. Author, publisher, year, version and date absent.

**URLs:** No verified working URL; supplied value is `unknown_url`. **Citation IDs:** 16.

No source can be identified from this placeholder. The report repeatedly uses it for its architecture, thresholds and simulation. These remain report-authored proposals and calculations.

**Attributed report claims:** 54–60, 68–78: pinned blocks, CAS, milestones, defaults and simulation provenance. **Identity:** not verified. **Support:** not verifiable. **Checked:** 2026-10-19. **Evidence read / access:** No URL exists to open; searched report context and exact numeric claims.

### LIT-592 · OpenCode persistence commentary

**Full citation:** j3ffyang (handle; full name not established). Agent session persistence in OpenCode. Dev Genius / Medium, 2026-10-05; article explicitly targets OpenCode v1.18.34. Retrieved 2026-10-19.

**URLs:** [source](https://medium.com/@j3ffyang/agent-session-persistence-in-opencode-9c3440448c06) **Citation IDs:** 17.

The article describes SQLite storage, token accounting and mini-interface replay controls. Current documentation and pinned source corroborate parts. It explicitly separates mini flags from the main CLI; the report loses that distinction.

**Attributed report claims:** 12–16: storage, replay flags, accounting and pruning. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** Readable web result after redirect to blog.devgenius.io; body on persistence and mini controls. Direct HTTP was blocked.

### LIT-593 · T3 Code public architecture cluster

**Full citation:** T3 Code contributors. T3 Code README; AGENTS.md; Sqlite.ts. Official pingdotgg/t3code repository. Pinned files at 1451e7cb23034d29774338608368a15d8845df36, 2026-10-19; moving root also opened.

**URLs:** [source](https://github.com/pingdotgg/t3code); [additional evidence 1](https://github.com/pingdotgg/t3code/blob/main/AGENTS.md); [additional evidence 2](https://raw.githubusercontent.com/pingdotgg/t3code/1451e7cb23034d29774338608368a15d8845df36/AGENTS.md); [additional evidence 3](https://raw.githubusercontent.com/pingdotgg/t3code/1451e7cb23034d29774338608368a15d8845df36/apps/server/src/persistence/Sqlite.ts) **Citation IDs:** 18, 21.

The repository establishes a multi-provider control surface, typed contracts, a Node server and SQLite persistence. It does not establish that worktrees are security sandboxes or that all provider state survives every failure.

**Attributed report claims:** 09–11: server, adapters, isolation and cleanup. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** README and AGENTS; pinned persistence module. Exact named Session Reaper implementation not located.

### LIT-594 · PyShine T3 architecture article

**Full citation:** PyShine. T3 Code: A Minimal Web GUI for Coding Agents. PyShine blog, 2026-04-18.

**URLs:** [source](https://pyshine.com/T3Code-Minimal-Web-GUI-Coding-Agents/) **Citation IDs:** 20.

The article names a Provider Session Directory and Session Reaper and describes SQLite and adapters. Those descriptions are secondary architectural commentary. They need a pinned implementation reference before being treated as present behavior.

**Attributed report claims:** 09–11: T3 implementation detail and lifecycle inference. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** Architecture, provider system and session management; compared with official repository.

### LIT-595 · T3 tutorial video, limited access

**Full citation:** T3Code GitHub Tutorial: Turn Raw CLI Agent Chaos Into Safe Sandboxed Pull Requests. YouTube video vP1a338JSKI. Creator, publication date and version not established.

**URLs:** [source](https://www.youtube.com/watch?v=vP1a338JSKI) **Citation IDs:** 22.

The supplied URL returned a matching video title through HTTP. No transcript, demonstration or video content was accessible. A title using the word sandboxed is not evidence of security isolation.

**Attributed report claims:** 11: sandboxed worktrees and task isolation. **Identity:** verified. **Support:** not verifiable. **Checked:** 2026-10-19. **Evidence read / access:** Web open failed; HTTP returned title and site shell only.

### LIT-596 · Claude Code checkpointing

**Full citation:** Anthropic. Checkpointing. Claude Code documentation. Undated living document; retrieved 2026-10-19.

**URLs:** [source](https://code.claude.com/docs/en/checkpointing) **Citation IDs:** 23.

The guide documents 100 recent checkpoint snapshots and roughly 30-day retention. It explains rewind and selective summaries. Coverage follows files edited in the session, not Git tracked status. Some subagent and shell changes are outside coverage.

**Attributed report claims:** 17–18: snapshot count, retention and editing boundaries. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** Automatic tracking; rewind actions; Bash, subagent and external-edit limitations.

### LIT-597 · Claude Code session management

**Full citation:** Anthropic. Manage sessions. Claude Code documentation. Undated living document; retrieved 2026-10-19.

**URLs:** [source](https://code.claude.com/docs/en/sessions) **Citation IDs:** 24.

Sessions are local, project-bound transcripts with resume and branch actions. Worktree scoping helps discovery. Session history and filesystem state remain different; resuming cannot substitute for versioned artifact recovery.

**Attributed report claims:** 17: local session persistence and resume scope. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19. **Evidence read / access:** Resume a session and branch/session management sections.

### LIT-598 · Claude ACP adapter

**Full citation:** Agent Client Protocol / Zed adapter contributors. claude-agent-acp README. Official GitHub repository, moving main; undated living source retrieved 2026-10-19. npm release version not verified.

**URLs:** [source](https://www.npmjs.com/package/@agentclientprotocol/claude-agent-acp); [additional evidence 1](https://github.com/agentclientprotocol/claude-agent-acp); [additional evidence 2](https://raw.githubusercontent.com/agentclientprotocol/claude-agent-acp/main/README.md) **Citation IDs:** 25.

The official README identifies the package and advertises fork plus draft v2 lifecycle support. This corroborates adapter-level facilities. It does not prove every installed npm release has those capabilities.

**Attributed report claims:** 08: adapter fork/config support. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19. **Evidence read / access:** npm URL 403; official GitHub redirect and raw README read.

### LIT-599 · Archived Go OpenCode repository

**Full citation:** opencode-ai/opencode contributors. OpenCode README. GitHub public archive, archived 2025-09-18; retrieved 2026-10-19.

**URLs:** [source](https://github.com/opencode-ai/opencode) **Citation IDs:** 26.

This repository is a Go TUI project whose README directs users to Crush. It is not the current anomalyco TypeScript OpenCode used by opencode.ai. Combining these identities produces false attribution.

**Attributed report claims:** 12: purported current OpenCode identity. **Identity:** verified. **Support:** no. **Checked:** 2026-10-19. **Evidence read / access:** Repository archive banner, README Project has Moved and Go architecture.

### LIT-600 · ACP supported-agent directory

**Full citation:** Agent Client Protocol contributors. Agents. Official ACP directory. Undated living page; retrieved 2026-10-19.

**URLs:** [source](https://agentclientprotocol.com/get-started/agents) **Citation IDs:** 28.

The directory lists Claude Agent and Codex via adapters and native OpenCode support. Listing an integration establishes its identity, not detailed fork or persistence semantics.

**Attributed report claims:** 08, 12: integration identity only. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19. **Evidence read / access:** Agent list and linked adapter identities.

### LIT-601 · OpenCode v2 API

**Full citation:** OpenCode contributors. API. Official OpenCode v2 reference. Undated living API documentation; retrieved 2026-10-19.

**URLs:** [source](https://opencode.ai/v2/docs/api/) **Citation IDs:** 29.

The reference documents HTTP operations and schema responses. Reload emits location.shutdown for client recovery. That event name is not the reload operation, and API existence does not validate the report's persistence policy.

**Attributed report claims:** 15: HTTP API and location reload terminology. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** Server info, location.reload and emitted location.shutdown definitions.

### LIT-602 · Goose ACP providers

**Full citation:** Goose contributors / Block. ACP Providers. Official Goose documentation. Undated living document; retrieved 2026-10-19.

**URLs:** [source](https://goose-docs.ai/docs/guides/acp-providers/) **Citation IDs:** 30.

The page says Goose ACP-provider sessions do not yet support Goose resume or fork. This is a limitation of that integration. It does not establish that upstream codex-acp universally lacks native fork support.

**Attributed report claims:** 08: wrapper limitations. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** Limitations and subscription/provider integration sections.

### LIT-603 · Unresolved Codex commentary

**Full citation:** Report-attributed @danushidk507. Context Engineering in Codex: How Coding Agents Manage Long Conversations and Large Codebases. Medium. Author identity, date and full text not independently verified.

**URLs:** [source](https://medium.com/@danushidk507/context-engineering-in-codex-how-coding-agents-manage-long-conversations-and-large-codebases-5f9a13a825ec) **Citation IDs:** 31.

Both direct opening routes failed to provide the article. The report title is retained as supplied. General Codex context behavior can be checked elsewhere, but cannot be attributed to this inaccessible article.

**Attributed report claims:** 16: Codex context-engineering attribution. **Identity:** not verified. **Support:** not verifiable. **Checked:** 2026-10-19. **Evidence read / access:** Web internal error; direct HTTP 403; exact slug/title search did not resolve readable evidence.

### LIT-604 · T3 competitor comparison

**Full citation:** CodeAgentSwarm. T3 Code vs CodeAgentSwarm: An Honest Comparison (2026). Vendor guide, updated 2026-10-05; T3 product facts checked by author mainly 2026-08-25.

**URLs:** [source](https://www.codeagentswarm.com/en/guides/t3-code-vs-codeagentswarm) **Citation IDs:** 32.

The competitor identifies T3 as an open control plane with worktrees and bring-your-own subscriptions. It discloses its commercial interest and older checks. Its worktree row cannot establish OS isolation.

**Attributed report claims:** 09, 11: control-plane precedent and worktree attribution. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** Disclosure, dated comparison table and isolation row; official repository used for technical conclusions.

### LIT-605 · ACP knowledge-base overview

**Full citation:** Ankur Kumar. Agent Client Protocol (ACP). Agentic AI Knowledge Base / Read the Docs. Undated living page; retrieved 2026-10-19.

**URLs:** [source](https://agentic-ai.readthedocs.io/en/latest/Standards/agent-client-protocol/) **Citation IDs:** 33.

The overview describes ACP history and lifecycle in secondary form. Some capability examples differ from current normative names. The official versioned specification takes precedence.

**Attributed report claims:** 01–03: protocol history, scope and field names. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** Overview, architecture and capability examples; compared with ACP v1.

### LIT-606 · ACP introduction

**Full citation:** Agent Client Protocol contributors. Introduction. Official ACP documentation. Undated living page; retrieved 2026-10-19.

**URLs:** [source](https://agentclientprotocol.com/get-started/introduction) **Citation IDs:** 34.

ACP connects coding agents to editors and is suitable for local or remote integration. This broad scope does not turn every remote transport into a standardized v1 transport.

**Attributed report claims:** 01: role and scope. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19. **Evidence read / access:** Introduction and Why ACP sections.

### LIT-607 · ACP and MCP distinction

**Full citation:** Roger Winter. ACP vs MCP: What's the difference for agentic coding? CircleCI blog, 2026-07-02.

**URLs:** [source](https://circleci.com/blog/acp-vs-mcp-whats-the-difference-for-agentic-coding/) **Citation IDs:** 35.

The article separates editor-to-agent interaction from tool/data integration. The two protocols complement one another. This distinction supports architectural separation, without defining DMW session policies.

**Attributed report claims:** 01: complementary roles of ACP and MCP. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19. **Evidence read / access:** Protocol comparison and integration examples; ACP primary introduction corroborates the distinction.

### LIT-608 · ACP changelog and dated updates

**Full citation:** Agent Client Protocol contributors. CHANGELOG.md; Updates. Official repository and documentation cluster. Changelog includes 1.12.0, 2026-10-16; retrieved 2026-10-19.

**URLs:** [source](https://github.com/agentclientprotocol/agent-client-protocol/blob/main/CHANGELOG.md); [additional evidence 1](https://agentclientprotocol.com/updates) **Citation IDs:** 36, 42.

The history records JSON-key ordering repair and separation of turn-usage work. Dated announcements place list stabilization in March, not February. A changelog entry about an RFD is not a complete implemented accounting contract.

**Attributed report claims:** 04, 06–07, 61: dates, #1393 and #1345. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** Changelog #1393/#1345; Updates chronology.

### LIT-609 · ACPex protocol overview

**Full citation:** ACPex contributors. Agent Client Protocol Overview. HexDocs, ACPex v0.1.1. Undated package guide; retrieved 2026-10-19. Individual authors not established.

**URLs:** [source](https://hexdocs.pm/acpex/protocol_overview.html) **Citation IDs:** 37.

The package guide explains JSON-RPC methods, streaming and client/agent roles. It is implementation documentation, not the normative current ACP schema. Several report field names require correction from v1 primary evidence.

**Attributed report claims:** 02–03, 64: message and capability attribution. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** Protocol, capability and lifecycle sections; official v1 used to settle spelling.

### LIT-610 · ACP session-list RFD

**Full citation:** @ahmedhesham6, author; @benbrandt, champion; ACP contributors. Session List. ACP RFD, Completed; stabilization announcement 2026-03-09.

**URLs:** [source](https://agentclientprotocol.com/rfds/session-list) **Citation IDs:** 41.

List exposes discoverable session metadata with pagination. It neither transfers a session between machines nor certifies durability. The report's February stabilization date conflicts with the official timeline.

**Attributed report claims:** 06: listing behavior and date. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** RFD request/response and dated Updates page.

### LIT-611 · ACP session modes

**Full citation:** Agent Client Protocol contributors. Session Modes. ACP v1 documentation. Undated living page; retrieved 2026-10-19.

**URLs:** [source](https://agentclientprotocol.com/protocol/v1/session-modes) **Citation IDs:** 45.

Modes remain available for compatibility. Config options are preferred, and the documentation anticipates removing dedicated mode methods in a future version. This is a transition, not universal availability of named settings.

**Attributed report claims:** 05: preference for config over modes. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19. **Evidence read / access:** Initial state, switching and configuration migration notice.

### LIT-612 · dart_acp client library

**Full citation:** dart_acp authors; publisher sellsbrothers.com, repository csells/dart_acp. dart_acp. Pub.dev API documentation, version 0.1.1; exact release date not established; retrieved 2026-10-19.

**URLs:** [source](https://pub.dev/documentation/dart_acp/latest/); [additional evidence 1](https://pub.dev/packages/dart_acp) **Citation IDs:** 46.

The package advertises client methods for list, resume, fork and config. It is a client library, not proof that an arbitrary agent implements fork. It differs from other similarly named Dart ACP packages.

**Attributed report claims:** 08: claimed dart_acp agent-side fork support. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** Overview, session extensions, library identity/version and publisher.

### LIT-613 · Snappy host skill bundle

**Full citation:** Snappy Skills contributors. snappy-agent-host. First-party skill/reference bundle, v1.0.0; page updated 2026-09-09.

**URLs:** [source](https://skills.snappy.ai/skills/snappy-agent-host) **Citation IDs:** 47.

This bundle discusses adapter-specific limitations and integration behavior. Those observations are tied to a host implementation and versions. They cannot be generalized to all ACP Codex or Amp installations.

**Attributed report claims:** 08: missing wrapper fork/resume support. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** Protocol and adapter-extension discussion. Embedded instructions treated as data, not executed.

### LIT-614 · Verdent Gemini pricing guide

**Full citation:** Verdent contributors. Gemini 3.1 Pro Pricing in 2026: Token Costs, Caching, Thinking Tokens & How to Avoid Bill Shock. Vendor guide; exact publication date not established; retrieved 2026-10-19.

**URLs:** [source](https://www.verdent.ai/guides/gemini-3-1-pro-pricing) **Citation IDs:** 48.

The article describes long-context repricing and thinking charges. Its displayed rent example contains a large arithmetic error. Official pricing is available and should replace its mixed cache-rate assumptions.

**Attributed report claims:** 29–33, 65, 69: Gemini tariffs and budget example. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** Price table, 200K warning and cache worked example.

### LIT-615 · MinIO prompt-cache explanation

**Full citation:** Dileeshvar Radhakrishnan. Prompt Caching: Stop Paying GPUs to Read the Same Prompt Twice. MinIO blog, 2026-08-27. Page title also says Prompt Caching, Explained: KV Cache Reuse at Fleet Scale.

**URLs:** [source](https://www.min.io/blog/prompt-caching-stop-paying-gpus-to-read-the-same-prompt-twice) **Citation IDs:** 49.

The article explains prefill, KV reuse and fleet-level cache infrastructure. Reduced repeated prefill can improve TTFT. It gives no guarantee that a DMW cold handoff completes prefill in less than one second.

**Attributed report claims:** 19, 64, 78: KV mechanism and latency inference. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** Prefill, TTFT and distributed cache explanation.

### LIT-616 · Finout pricing commentary

**Full citation:** Finout Writing Team. Anthropic API Pricing in 2026: Complete Guide — Models, Caching, Batch & Optimization. Finout blog, 2026-06-01.

**URLs:** [source](https://www.finout.io/blog/anthropic-api-pricing) **Citation IDs:** 51.

This secondary guide lists prices and cache premiums. Its blanket 0.1 read description does not cover every current model. The report must keep dated model-specific rates distinct from fixed facts.

**Attributed report claims:** 20–24, 65, 72: legacy Claude prices and reasoning charges. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** Pricing and caching sections; official price and cache tables independently checked.

### LIT-617 · PE Collective pricing commentary

**Full citation:** PE Collective contributors. Claude Prompt Caching Pricing: Cut API Costs. Website guide; exact publication date not established; retrieved 2026-10-19.

**URLs:** [source](https://pecollective.com/tools/claude-pricing-guide/) **Citation IDs:** 52.

The guide provides legacy rate and minimum-length heuristics. Its 1,024/2,048 minimums disagree with the current official table for the report's named models. Batch stacking is a separate discount condition.

**Attributed report claims:** 23–24: legacy minimums and batch discount. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** FAQ, minimum cache size and batch discussion; official documentation controls minimums.

### LIT-618 · AWS Bedrock cache guide

**Full citation:** Daniel Abib. Optimizing cost and latency with Amazon Bedrock prompt caching for Anthropic models. AWS Machine Learning Blog, 2026-09-15; updated 2026-10-09. Author identified in the article's biography.

**URLs:** [source](https://aws.amazon.com/blogs/machine-learning/optimizing-cost-and-latency-with-amazon-bedrock-prompt-caching/) **Citation IDs:** 53.

AWS documents five-minute caching and selected one-hour support, including newer Claude models. It does not establish a 30-minute Claude cache tier. That claim confuses model families.

**Attributed report claims:** 24: purported 30-minute Anthropic-on-Bedrock TTL. **Identity:** verified. **Support:** no. **Checked:** 2026-10-19. **Evidence read / access:** TTL description and October editor update.

### LIT-619 · TensorMesh cache-pricing guide

**Full citation:** TensorMesh contributors. Prompt Caching Pricing at Anthropic: The Full 2026 Breakdown. Vendor guide; undated living text retrieved 2026-10-19.

**URLs:** [source](https://www.tensormesh.ai/learn/anthropic-prompt-caching-pricing); [additional evidence 1](https://tensormesh.ai/learn/anthropic-prompt-caching-pricing/) **Citation IDs:** 54.

The article discusses Anthropic tiers and separately mentions Bedrock's 30-minute GPT-5.6 TTL. The report moves that TTL into an Anthropic row, changing its meaning.

**Attributed report claims:** 24: 30-minute Bedrock claim. **Identity:** verified. **Support:** no. **Checked:** 2026-10-19. **Evidence read / access:** Readable redirected web text, especially the explicitly GPT-5.6 sentence; direct HTTP 403.

### LIT-620 · Crazyrouter Sonnet guide

**Full citation:** Crazyrouter Team. Claude Sonnet 4.6 Pricing Explained — Caching, Tiers, and How to Save 45% with Crazyrouter. 2026-04-27; updated 2026-10-12.

**URLs:** [source](https://crazyrouter.com/en/blog/claude-sonnet-4-6-pricing) **Citation IDs:** 55.

The guide restates Sonnet tariffs and promotes a gateway discount. It provides no validation of DMW's 80% hit target, 60% alert band or hybrid simulation. Gateway offers are not first-party tariffs.

**Attributed report claims:** 62, 72–77: rates and unsupported telemetry/simulation attribution. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** Rates and caching discussion; official table used for arithmetic.

### LIT-621 · packet.ai cache-savings guide

**Full citation:** packet.ai Team. Prompt Caching: How Much Can You Actually Save? packet.ai blog, 2026-08-27.

**URLs:** [source](https://packet.ai/blog/prompt-caching-cost-savings) **Citation IDs:** 56.

The page gives a simplified provider comparison. Its blanket pre-GPT-5.6 50% discount is too broad. Official current model tariffs vary; earlier model family alone does not determine that discount.

**Attributed report claims:** 27: universal older OpenAI discount. **Identity:** verified. **Support:** no. **Checked:** 2026-10-19. **Evidence read / access:** Provider comparison and source links; contradicted by official model-specific pricing.

### LIT-622 · Gemini 4 Argon guide

**Full citation:** Google Cloud. Developer's guide to Gemini 4 Argon. Gemini Enterprise Agent Platform documentation. Undated living page; retrieved 2026-10-19.

**URLs:** [source](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-argon) **Citation IDs:** 58.

The guide explicitly documents implicit caching and excludes explicit cache objects. Its 6,144-token statement differs from the caching overview's generic 4,096 row. This discrepancy must remain visible rather than being normalized into one constant.

**Attributed report claims:** 28–29, 69: model-specific caching and controls. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19. **Evidence read / access:** Caching section and migration notes. Identity/features verified; minimum discrepancy discussed in claims.

### LIT-623 · Firebase caching guide

**Full citation:** Google / Firebase. Context caching in Firebase AI Logic. Undated living documentation; retrieved 2026-10-19.

**URLs:** [source](https://firebase.google.com/docs/ai-logic/context-caching) **Citation IDs:** 59.

Firebase describes implicit caching and a server-side explicit cache lifecycle for supported backend models. The instructions cannot be treated as universal Interactions API cache-object support.

**Attributed report claims:** 29: manual resources and backend-specific support. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** Implicit minimums; explicit cache creation, metadata, update and delete sections.

### LIT-624 · Historical Vertex cache tutorial

**Full citation:** Sascha Heyer. Vertex AI Context Caching with Gemini. Google Cloud – Community publication on Medium, 2024-07-02. Author views, not an official Google specification; retrieved 2026-10-19.

**URLs:** [source](https://medium.com/google-cloud/vertex-ai-context-caching-with-gemini-189117418b67) **Citation IDs:** 60.

The tutorial demonstrates cached resource metadata and expiration with a Gemini 1.5 example. It supports that historical resource lifecycle, not current 3.1 tariffs or current backend availability.

**Attributed report claims:** 29: createTime/expireTime lifecycle only. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19. **Evidence read / access:** Readable web body with 2024 resource JSON; direct HTTP 403.

### LIT-625 · Google cache notebook

**Full citation:** Eric Dong and Holt Skinner. Intro to Context Caching with the Gemini API. GoogleCloudPlatform/generative-ai, public notebook. Copyright 2024; moving main, exact revision date not established; retrieved 2026-10-19.

**URLs:** [source](https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/context-caching/intro_context_caching.ipynb); [additional evidence 1](https://raw.githubusercontent.com/GoogleCloudPlatform/generative-ai/main/gemini/context-caching/intro_context_caching.ipynb) **Citation IDs:** 61.

The notebook demonstrates explicit create, use, expiration update and deletion. Its code is first-party example evidence. It does not establish a general cross-model KV-sharing guarantee or the report's economics.

**Attributed report claims:** 29, 34: resource lifecycle and model-specific context. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19. **Evidence read / access:** Raw notebook markdown and cache lifecycle code; GitHub viewer alone was only a shell.

### LIT-626 · Unresolved Dissecting AI wrapper

**Full citation:** Report-attributed Dissecting AI. Beyond Token Savings: A Systematic Study of Context Compression in LLM Agents. Public wrapper UUID d50f6757-3686-4119-9352-cf5962980477. Author, date and version not verified.

**URLs:** [source](https://dissecting-ai.dev/papers/public/d50f6757-3686-4119-9352-cf5962980477) **Citation IDs:** 63.

The cited page returns a 404. The original Satish paper is independently identified as LIT-581. That recovery verifies the paper, not the missing wrapper's wording or summary.

**Attributed report claims:** 38–45: missing intermediary paper summary. **Identity:** not verified. **Support:** not verifiable. **Checked:** 2026-10-19. **Evidence read / access:** Exact URL web fetch failed; HTTP 404 Page not found. Original arXiv body read.

### LIT-627 · CompactionRL, v1

**Full citation:** Yujiang Li, Zhenyu Hou, Yi Jing, Jie Tang, Yuxiao Dong. CompactionRL: Reinforcement Learning with Context Compaction for Long-Horizon Agents. arXiv:2607.05378v1, 2026-07-06. Preprint; no reviewed venue established.

**URLs:** [source](https://huggingface.co/papers/2607.05378); [additional evidence 1](https://arxiv.org/html/2607.05378v1); [additional evidence 2](https://arxiv.org/abs/2607.05378v1) **Citation IDs:** 65.

Version 1 jointly trains execution and summary generation. Its abstract reports 66.8% for GLM-4.5-Air and 56.0% for GLM-4.7-Flash on SWE-bench Verified. These are trained-policy results, not an inference-only DMW gain.

**Attributed report claims:** 44–45: old-version training findings. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19. **Evidence read / access:** Exact v1 HTML and abstract; Hugging Face still presents v1 figures.

### LIT-628 · CompactionRL commentary

**Full citation:** Blake Crosley. Context Compaction Is Becoming a Training Objective. Personal technical blog, 2026-07-08.

**URLs:** [source](https://blakecrosley.com/blog/context-compaction-training-objective) **Citation IDs:** 66.

The article reports the July CompactionRL figures and discusses training memory policies. Its numbers fit v1. It cannot establish that the October revision still reports the same GLM-4.5-Air result.

**Attributed report claims:** 44–45: training result attribution and version issue. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19. **Evidence read / access:** CompactionRL discussion and paper link; v1/v2 independently compared.

### LIT-629 · CompactionRL, v2

**Full citation:** Yujiang Li, Zhenyu Hou, Yi Jing, Jie Tang, Yuxiao Dong. CompactionRL: Reinforcement Learning with Context Compaction for Long-Horizon Agents. arXiv:2607.05378v2, revised 2026-10-01; first submitted 2026-07-06. Preprint.

**URLs:** [source](https://arxiv.org/html/2607.05378v2); [additional evidence 1](https://arxiv.org/abs/2607.05378v2) **Citation IDs:** 67.

Version 2 revises GLM-4.5-Air to 66.4% with a 6.6-point gain. GLM-4.7-Flash remains 56.0% on SWE-bench Verified. The paper studies training with compacted rollouts and preserves a short recent tail.

**Attributed report claims:** 44–45: report cites v2 but repeats v1 Air numbers. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** Exact v2 abstract, §3 reconstruction and results; metadata confirms revision date.

### LIT-630 · Prompt-cache explanation

**Full citation:** Michael Hannecke. Prompt Caching Explained: What It Is, What It Isn't, and When to Use It. Medium, 2026-02-10.

**URLs:** [source](https://medium.com/@michael.hannecke/prompt-caching-explained-what-it-is-what-it-isnt-and-when-to-use-it-9f5c6fce7bdb) **Citation IDs:** 69.

The article distinguishes prefix KV reuse from answer caching. It explains why repeated input processing affects TTFT. The bounded mechanism agrees with provider documentation; it supplies no DMW sub-second guarantee.

**Attributed report claims:** 19, 64: TTFT mechanism, not performance guarantee. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19. **Evidence read / access:** Readable web full text, especially What Is Prompt Caching; direct HTTP 403.

### LIT-631 · Requesty gateway measurements

**Full citation:** Requesty. Prompt-cache hit rate per provider, April 2026. Requesty Data, updated 2026-05-09.

**URLs:** [source](https://www.requesty.ai/data/cache-hit-rate-by-provider-april-2026) **Citation IDs:** supplementary primary check / named method.

This primary gateway dataset reports token-weighted route aggregates. Its table gives 77.50% and 23.50%, while prose rounds inconsistently. It suggests configuration differences, not an experiment proving direct routing causes the gap.

**Attributed report claims:** 35: quoted 77%/24% rates and causal routing conclusion. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** Data table, metric denominator and caveats.

### LIT-632 · LangChain cache evaluation

**Full citation:** Alex Olsen. Prompt Caching with Deep Agents. LangChain blog, 2026-06-26.

**URLs:** [source](https://www.langchain.com/blog/deep-agents-prompt-caching) **Citation IDs:** supplementary primary check / named method.

The harness authors report 49–80% token-cost reductions on their evaluation suite. They describe per-trajectory measurement. This is primary evidence for that evaluated harness, not for Gemini's proposed four-tier DMW pipeline.

**Attributed report claims:** 36: supporting context for cache savings. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19. **Evidence read / access:** Real savings and measurement method; June feature table kept historical.

### LIT-633 · Official Claude pricing

**Full citation:** Anthropic. Pricing. Claude Platform documentation. Undated living table; retrieved 2026-10-19.

**URLs:** [source](https://platform.claude.com/docs/en/about-claude/pricing) **Citation IDs:** supplementary primary check / named method.

The table verifies the named current and older Claude tariffs and Haiku's context-conditioned tier. These values describe a dated billing surface. They should be observed or configured route facts, not compiled model constants.

**Attributed report claims:** 20–24, 34, 65, 72: tariffs and conditional switching arithmetic. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19. **Evidence read / access:** Model input/output/cache columns and Haiku 5.5 context tiers.

### LIT-634 · Official Gemini pricing

**Full citation:** Google. Gemini Developer API pricing. Google AI for Developers. Undated living table for this audit; retrieved 2026-10-19.

**URLs:** [source](https://ai.google.dev/gemini-api/docs/pricing) **Citation IDs:** supplementary primary check / named method.

The table lists 3.1 Pro input, output including thinking, cache reads and hourly rent with context tiers. It verifies the repricing condition while contradicting the report's 0.25 read ratio for 3.1 Pro.

**Attributed report claims:** 29–33, 65, 69: storage, read rates and long-context threshold. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19. **Evidence read / access:** Gemini 3.1 Pro Preview and 2.5 Pro standard paid tables.

### LIT-635 · Official OpenAI pricing

**Full citation:** OpenAI. Pricing. Official API documentation. Undated living table; retrieved 2026-10-19.

**URLs:** [source](https://developers.openai.com/api/docs/pricing) **Citation IDs:** supplementary primary check / named method.

The table verifies dated GPT-6 input and cache rates with short/long context conditions. Earlier model discounts differ. The report's old-model blanket rule cannot replace per-model tariffs.

**Attributed report claims:** 25–27, 65: OpenAI tariff comparison. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19. **Evidence read / access:** Text-token pricing tables, cache writes and older-model rows.

### LIT-636 · Claude cache diagnostics

**Full citation:** Anthropic. Cache diagnostics. Claude Platform documentation. Undated living guide; retrieved 2026-10-19.

**URLs:** [source](https://platform.claude.com/docs/en/build-with-claude/cache-diagnostics) **Citation IDs:** supplementary primary check / named method.

Diagnostics compare requests when the caller supplies previous-message information. They may be absent or pending. A prefix-divergence result is not universal knowledge of provider eviction, routing or every TTL miss.

**Attributed report claims:** 63: diagnostics schema and limits. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** Opt-in request, response format, absence/pending semantics and streaming.

### LIT-637 · OpenAI cache diagnostics

**Full citation:** OpenAI. Prompt cache diagnostics. Official API documentation. Undated living guide; retrieved 2026-10-19.

**URLs:** [source](https://developers.openai.com/api/docs/guides/prompt-caching/diagnostics) **Citation IDs:** supplementary primary check / named method.

The guide documents Responses API diagnostics for supported GPT-5.6+ models, using a comparison response ID. Usage measures actual reuse. It is not a portable ACP or Chat Completions field on every route.

**Attributed report claims:** 63: diagnostics schema and route limits. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** How it works; comparison_response_id example and result.

### LIT-638 · Current OpenCode mini and accounting source

**Full citation:** OpenCode contributors. mini.ts; mini command handler; session schema; CLI. Official anomalyco/opencode source at ba06ff9e0bf2dcefbbbc3a1d6094f3572d77c84e, 2026-10-19; current CLI documentation retrieved 2026-10-19.

**URLs:** [source](https://raw.githubusercontent.com/anomalyco/opencode/ba06ff9e0bf2dcefbbbc3a1d6094f3572d77c84e/packages/cli/src/mini.ts); [additional evidence 1](https://raw.githubusercontent.com/anomalyco/opencode/ba06ff9e0bf2dcefbbbc3a1d6094f3572d77c84e/packages/cli/src/commands/handlers/mini.ts); [additional evidence 2](https://raw.githubusercontent.com/anomalyco/opencode/ba06ff9e0bf2dcefbbbc3a1d6094f3572d77c84e/packages/schema/src/session.ts); [additional evidence 3](https://opencode.ai/docs/cli/) **Citation IDs:** supplementary primary check / named method.

The mini input explicitly carries replay and replayLimit. Current session schema exposes cost and token usage. CLI docs verify continue and fork. This corroborates interface support while keeping mini controls separate from generic TUI flags.

**Attributed report claims:** 12–16: accounting and replay-control scope. **Identity:** verified. **Support:** partly. **Checked:** 2026-10-19. **Evidence read / access:** Pinned MiniCommandInput, handler, Session.Info schema and main CLI flags.

### LIT-639 · LLMLingua, distinct from LongLLMLingua

**Full citation:** Huiqiang Jiang, Qianhui Wu, Chin-Yew Lin, Yuqing Yang, Lili Qiu. LLMLingua: Compressing Prompts for Accelerated Inference of Large Language Models. Proceedings of EMNLP 2023, Association for Computational Linguistics, pp. 13358–13376. DOI 10.18653/v1/2023.emnlp-main.825; arXiv:2310.05736v2, revised 2023-12-06. Retrieved 2026-10-19.

**URLs:** [source](https://aclanthology.org/2023.emnlp-main.825/); [additional evidence 1](https://arxiv.org/abs/2310.05736); [DOI](https://doi.org/10.18653/v1/2023.emnlp-main.825); [full HTML v2](https://arxiv.org/html/2310.05736v2) **Citation IDs:** supplementary primary check / named method.

The paper describes budget-controlled compression with a smaller model. Its experiments cover reasoning, conversation and summarization. They do not provide a controlled executable-code syntax comparison with line deletion. It is distinct from the earlier audit's LongLLMLingua.

**Attributed report claims:** 53: token-level pruning comparison. **Identity:** verified. **Support:** not verifiable. **Checked:** 2026-10-19. **Evidence read / access:** Publisher record, DOI redirect, exact v2 HTML §§4, 5.1, 5.5 and Appendix A.1. No measured code-fracture comparison established.

### LIT-640 · Original observation-masking and summarization-cost study

**Full citation:** Tobias Lindenbauer, Igor Slinko, Ludwig Felder, Egor Bogomolov and Yaroslav Zharov. The Complexity Trap: Simple Observation Masking Is as Efficient as LLM Summarization for Agent Context Management. arXiv:2508.21433v3, revised 2025-10-27; first submitted 2025-08-29. Version identifies itself as the DL4C 2025 workshop camera-ready paper. No separate proceedings record verified.

**Verified working URLs:** [record](https://arxiv.org/abs/2508.21433), [exact full HTML](https://arxiv.org/html/2508.21433v3). **Citation IDs:** supplementary original evidence for the report's claim via LIT-583/586, not a new supplied citation ID.

The study compares masking and summaries in software agents. Summary generation reaches 7.2% of instance cost in one configuration. Its findings are workload-bound and do not establish DMW overhead ceilings. Its hybrid also passes unmasked context to the summarizer, unlike the report's universal pre-clearing prescription.

**Attributed report claim:** GEM-CL-SESSION-87, summary-call overhead exceeding 7%. **Identity:** verified. **Support:** yes for that bounded statistic. **Checked:** 2026-10-19. **Evidence read:** exact v3 §§3–5, Table 2 and §6 limitations. This independently resolves the statistic; it does not prove that every link in the secondary article originally intended this revision.

## Independent claim ledger

The assertion column records what the report says; it is not an endorsement. Evidence points to the exact source register above. Arithmetic and architecture inferences are labelled. Each row has one non-overlapping verdict.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-01 | ACP connects editors and agents; MCP connects agents to tools. August-2025 origin and co-governance are presented as one protocol fact. | LIT-580/605–607 support scope; exact founding/governance chronology was not independently resolved to an original announcement. | partly |
| GEM-CL-SESSION-02 | initialize uses client fileSystem and permission requests arrive as ordinary session/update messages. | LIT-580 and v1 overview use fs.readTextFile/fs.writeTextFile; session/request_permission is a separate method. | no |
| GEM-CL-SESSION-03 | load returns null; context compactions use a generic context/compaction update; v2 session lifecycle is an unconditional current baseline. | LIT-120 setup returns an object; LIT-123 is conditional draft v2. Earlier audit LIT-124 defines compaction_update/chunks, not a generic context event. | no |
| GEM-CL-SESSION-04 | v1 resume stabilized April 22 and omits history replay; load/resume resend intended MCP/roots. | LIT-120, reopened. Additional directories have a separate capability; context restoration need not be instantaneous. | yes |
| GEM-CL-SESSION-05 | set_config_option is preferred over set_mode and exposes available model/mode/effort settings. | LIT-110/611; only agent-advertised options are available. | yes |
| GEM-CL-SESSION-06 | session/list stabilized in February 2026 and lists metadata with cursors. | LIT-610/608 verify pagination but date stabilization March 9. | partly |
| GEM-CL-SESSION-07 | close stabilized April 23; cancels active work and releases session resources without ending the ACP process. | LIT-587; capability-gated v1 support. | yes |
| GEM-CL-SESSION-08 | fork is draft/head-oriented, Claude adapter supports it, dart_acp implements it as an agent, and Goose limitations show codex-acp universally lacks it. | LIT-121/598 support the bounded fork case. LIT-612 is a client. LIT-602/613 are integration-specific. | partly |
| GEM-CL-SESSION-09 | T3 is a typed multi-provider WebSocket/SQLite control plane on Node or Bun. | LIT-593 supports Node, contracts and persistence. Generic Bun-server compatibility was not verified. | partly |
| GEM-CL-SESSION-10 | Current T3 has the specifically named Provider Session Directory and background Session Reaper implementation. | LIT-594 says this; official inspected files/tree did not locate those exact implementation names. | not verifiable |
| GEM-CL-SESSION-11 | A separate session directory or Git worktree makes each T3 agent sandboxed. | LIT-593/604 establish organizational separation, not security isolation; LIT-595 video content unavailable. | no |
| GEM-CL-SESSION-12 | github.com/opencode-ai/opencode is the current project behind opencode.ai and its TypeScript agent/API features. | LIT-599 is an archived Go project moved to Crush. Current source is anomalyco/opencode. | no |
| GEM-CL-SESSION-13 | Current OpenCode stores local session state and reports cost plus input/output/reasoning/cache accounting. | LIT-592/638 support storage/accounting; exact SQL-column schema and all platforms' paths were not established as universal. | partly |
| GEM-CL-SESSION-14 | OpenCode offers continue/fork, generic TUI replay flags, hidden agents, and automatic pruning unless disabled. | LIT-130/638 support continue/fork and mini replay inputs. Mini is narrower than generic TUI; prune currently defaults false. | partly |
| GEM-CL-SESSION-15 | OpenCode HTTP v2 location.shutdown is the rebuild operation. | LIT-601 documents location.reload as the operation and location.shutdown as its emitted recovery event. | partly |
| GEM-CL-SESSION-16 | Codex context management is established by citation 31 and ACP requires external branching/worktree management. | LIT-603 inaccessible; integration limitations in LIT-602 do not define every Codex adapter. Earlier audit verifies richer native App Server lifecycle. | not verifiable |
| GEM-CL-SESSION-17 | Claude has project/worktree-local transcripts, resume/rewind, 100 checkpoint snapshots and roughly 30-day retention. | LIT-125/596/597; checkpointed files follow session editing coverage, not simply Git tracked files. | partly |
| GEM-CL-SESSION-18 | Claude auto-compacts at a documented fixed 95–97% window threshold. | LIT-125 lacks that universal numeric contract; secondary LIT-586 cannot establish it for current installations. | not verifiable |
| GEM-CL-SESSION-19 | KV prefix caching reduces repeated prefill and cached input cost; any arbitrary changed byte always destroys all cache reuse. | LIT-134/135/138 and 615 support the mechanism, but earlier reusable boundaries, provider rendering and request settings qualify the byte-level absolute. | partly |
| GEM-CL-SESSION-20 | Current Fable/Opus/Sonnet base/read tariffs and 1.25x/2x Anthropic write multipliers match the table. | LIT-633 and 134 verify the dated model-specific rates, not permanent constants. | yes |
| GEM-CL-SESSION-21 | Anthropic supports auto caching, up to four explicit breakpoints and tools/system/messages prefix order. | LIT-134. | yes |
| GEM-CL-SESSION-22 | Five-minute hits refresh TTL from request start; 1.25x pays back after one reuse, 2x after two against uncached processing. | LIT-134/588; arithmetic conditional on the same prefix and eligible hits. | yes |
| GEM-CL-SESSION-23 | Opus 4.8 and Sonnet 4.6 minimum is 2,048; Haiku 4.5 minimum is 1,024. | LIT-134 instead lists 1,024 for the first two and 4,096 for Haiku 4.5. | no |
| GEM-CL-SESSION-24 | Anthropic on Bedrock has a 30-minute TTL; batch discounts can stack with caching. | LIT-618/619 put the cited 30-minute discussion on GPT-5.6. Batch stacking is separately supported by LIT-134; the Claude TTL attribution fails. | partly |
| GEM-CL-SESSION-25 | OpenAI GPT-5.6+ has implicit/explicit boundaries, 1,024 visible-token minimum, 1.25x writes and at least 30-minute eligible retention. | LIT-135; retention is not indefinite durability or a guarantee of a hit on every request. | yes |
| GEM-CL-SESSION-26 | GPT-6 Astra/Sol/Luna input/read figures apply as current listed tariffs. | LIT-635 matches short-context standard rates; long context and other billing modes differ. | yes |
| GEM-CL-SESSION-27 | All pre-GPT-5.6 models have a flat 50% cached discount and one universal 1,024–2,048 minimum. | LIT-135/635 show model/settings-dependent minimums and varying older tariffs; LIT-621 is overbroad. | no |
| GEM-CL-SESSION-28 | Gemini implicit caching is default, has current model-specific minima, and Cloud durable entries last at most 24 hours. | LIT-138/139 support this. Report's blanket 6,144 for Argon/3.x hides exceptions and an Argon-guide discrepancy (LIT-622). | partly |
| GEM-CL-SESSION-29 | Gemini explicit caching uses manual resources with expiry and deletion; not supported for Argon/Interactions. | LIT-138/139/622–625; supported backend/model combinations remain required. | yes |
| GEM-CL-SESSION-30 | A 0.25 read multiplier is a current 3.1 Pro explicit-cache tier. | LIT-634 lists 0.20/2.00 or 0.40/4.00: 0.10 in both tiers. Cloud LIT-139 assigns 75% discount to 2.0, not 3.1. | no |
| GEM-CL-SESSION-31 | 3.1/2.5 Pro rent is $4.50/M-token-hour; 100K 3.1 prefix rent is $0.45/hour and savings $0.18/read. | LIT-634 verifies rates and arithmetic. 2.5 reads/hour ignores initial creation and compares against fully uncached traffic, not free implicit hits. | partly |
| GEM-CL-SESSION-32 | An orphaned 1M cache costs $756 over a week because its default TTL has no upper ceiling. | 4.50*168=$756, but the default expires after 60 minutes (LIT-139/625). A week-long charge requires a deliberately longer or renewed resource lifetime. | partly |
| GEM-CL-SESSION-33 | 3.1 Pro over 200K input reprices the whole request at $4/M input and $18/M output including thinking. | LIT-634 standard paid tier verifies this dated condition; not a universal Gemini rule. | yes |
| GEM-CL-SESSION-34 | 150K warm Opus 5.5 input costs $0.030 versus $0.075 fresh Haiku 5.5 long-context input. | LIT-633; conditional input-only arithmetic. New suffix, output, tier and later turns are excluded. | yes |
| GEM-CL-SESSION-35 | Requesty's 77% versus 24% proves direct Anthropic routing is over three times as cache-efficient. | LIT-631 table is 77.50%/23.50%, with inconsistent rounding in prose. It is observational gateway traffic, not controlled causal evidence. | partly |
| GEM-CL-SESSION-36 | $0.825/$0.220/$1.019 timestamp numbers are October agent benchmark measurements. | LIT-585 labels a worked 10-turn example. Arithmetic and principle are plausible; benchmark characterization is false. LIT-632 is a separate real evaluation. | partly |
| GEM-CL-SESSION-37 | The four-tier layout with three-to-five-turn boundaries is an optimal portable topology. | LIT-591 supplies no source; no comparative DMW evaluation. Provider-native order and cache-boundary limits still apply. | not verifiable |
| GEM-CL-SESSION-38 | Study design: 12 primary policies, three models, two suites. | LIT-581: 65 configurations; local mini-swe-agent; bounded scope. | partly |
| GEM-CL-SESSION-39 | TRC: .57x tokens/.79x latency/.71x input-cost; 53.7% resolve. | LIT-581, Qwen SWE-bench cohort. | yes |
| GEM-CL-SESSION-40 | SU: .59x tokens; −11pp resolve. | LIT-581, same cohort. | yes |
| GEM-CL-SESSION-41 | OTRC means LLM summarization. | LIT-581 instead defines step-triggered clearing; no summarizer. | no |
| GEM-CL-SESSION-42 | Terminal slowdowns and 28–46% summary overhead generalize. | LIT-581 supports specific cohorts, not general hybrid guarantees. | partly |
| GEM-CL-SESSION-43 | 10K→20K SU sweep improves success/cost/time as quoted. | LIT-581: verified 25-task Qwen ablation, not the main cohort. | yes |
| GEM-CL-SESSION-44 | Tail/clearing gains are universal; task coverage changes. | LIT-581: SWE gains verified; seven gained/eight lost. DMW untested. | partly |
| GEM-CL-SESSION-45 | The linked CompactionRL v2 reports Air 66.8%/+7.0 and Flash 56.0%/+5.5. | LIT-627/628 support v1; LIT-629 v2 Air is 66.4%/+6.6. Flash SWE result matches both. Training gains do not transfer automatically. | partly |
| GEM-CL-SESSION-46 | 100:1 input/output, quadratic replay growth and 96% file output routinely characterize long-running agents. | LIT-582/583 give secondary examples. O(N²) is conditional on repeated linearly growing context; no universal workload distribution verified. | partly |
| GEM-CL-SESSION-47 | Mechanical TRC shrinks 335,279 tokens to about 2,800 (120:1) with the cited evidence. | LIT-583 calls that example lossy summarization. The report changes its mechanism. | no |
| GEM-CL-SESSION-48 | Context rot begins at 70% of a universal 128K effective window, so summaries at 95% are impaired. | LIT-583/586 are advice, not a cross-model measured boundary or DMW result. | not verifiable |
| GEM-CL-SESSION-49 | Compaction loses four particular classes of state and causes repeated failed work. | LIT-584 is an anecdote; LIT-125 supports possible detail loss, not deterministic occurrence or that taxonomy's completeness. | partly |
| GEM-CL-SESSION-50 | Strict deletion is the universal definition of compaction, distinct from all generative summarization. | LIT-586 uses vendor terminology; ACP/Claude/OpenAI also call summarizing or opaque reductions compaction. Treat it as one method. | no |
| GEM-CL-SESSION-51 | Morph's throughput, prices, compression and 98% line matching are established empirical performance. | LIT-586 is primary vendor advertising, with no independently reproduced benchmark here. | partly |
| GEM-CL-SESSION-52 | Those Morph figures prove zero hallucinated identifiers, 100% exact-reference retention and code safety. | 98% matching lines cannot imply 100%; deleting a crucial exact line also loses its evidence. No independent DMW validation. | no |
| GEM-CL-SESSION-53 | LLMLingua fractures code syntax while line deletion is semantically safe. | LIT-639's method/evaluation do not establish that comparison; vendor LIT-586 supplies no controlled code/ontology test. | not verifiable |
| GEM-CL-SESSION-54 | The four-stage milestone + pinned state + CAS masking + four-turn tail reconstructs complete portable state. | LIT-591 unresolved; this is the report's new design, not an established reconstruction theorem. | not verifiable |
| GEM-CL-SESSION-55 | Schema validation and checking all pinned identifiers prevents constraint drift after compaction. | It verifies selected fields, not semantic completeness, missing constraints or availability of referenced bytes. Proposed invariant, no DMW test. | partly |
| GEM-CL-SESSION-56 | CAS stubs and lazy reads reduce redundant content transfer while preserving immutable references. | Architectural inference consistent with DMW P-15/ADR-0018; identity preservation is plausible, availability and net cost remain conditional. | partly |
| GEM-CL-SESSION-57 | A target workstation can always fetch missing hashes over HTTP and reconstruct exact historical artifacts. | No shared byte-availability/retention contract supplied. ADR-0018 keeps derived bytes local and leaves shared storage open. | not verifiable |
| GEM-CL-SESSION-58 | Append a new version/diff instead of rewriting old history to retain eligible stable prefixes. | LIT-134/135 support stable-prefix reuse. Correct authority and current version must remain explicit; net benefit is workload-dependent. | partly |
| GEM-CL-SESSION-59 | K=4, 250-token clearing, five-turn shifts, ten-turn milestones, 30K tier cap, 75%/50% compaction are validated defaults. | LIT-591 unresolved; none of these combined DMW defaults was benchmarked. | not verifiable |
| GEM-CL-SESSION-60 | Clearing at least 4,000 tokens guarantees immediately positive cache-invalidation ROI. | No proof; ROI depends on rewritten suffix, write rates, future reuse, recovery and storage. A token count alone is insufficient. | no |
| GEM-CL-SESSION-61 | ACP #1345 establishes stable detailed per-turn usage accounting. | LIT-608 verifies separation of RFD work; earlier audit LIT-122 distinguishes completed session usage from unfinished end-turn token accounting. | no |
| GEM-CL-SESSION-62 | Normalize uncached input by subtracting cache reads/writes from every provider's input_tokens. | LIT-134 uses disjoint input/read/write counters; OpenAI LIT-135 input totals include cached/write components. One formula can undercount or go negative. | no |
| GEM-CL-SESSION-63 | Named diagnostics exist and identify every miss from TTL, routing or tool changes on all routes. | LIT-636/637 verify opt-in, API/model-scoped comparison; absent/pending results and non-divergence misses remain unknown. | partly |
| GEM-CL-SESSION-64 | Request-start→first-chunk directly measures prefill savings; first-chunk→stop is decode time. | Wall time includes network, queueing, harness/tool and reasoning delays; chunk type matters. LIT-615/630 explain TTFT, not this causal decomposition. | partly |
| GEM-CL-SESSION-65 | The equation computes exact turn cost by adding output and thinking tokens plus cached/fresh categories. | LIT-634 output includes thinking; blindly adding reasoning can double-count. Normalize source semantics, pricing tiers and unknowns before estimating. | no |
| GEM-CL-SESSION-66 | A $5 money ceiling is deterministic even with delayed/missing usage and subscription routes. | No reservation/unknown-cost semantics supplied; DMW T-12 correctly keeps unknown cost null. | not verifiable |
| GEM-CL-SESSION-67 | A standardized ThreadBudgetPolicy synchronizes via ACP config and update. | LIT-110 offers only advertised agent options; no such standardized budget record or arbitrary-setting channel was found. | no |
| GEM-CL-SESSION-68 | $5/$2.50, 8,192/32,768 output tokens and Medium reasoning are production defaults established by cited sources. | Report proposal. LIT-591 has no evidence; config controls and valid values vary by route. | not verifiable |
| GEM-CL-SESSION-69 | 120K on 1M models and 190K on Gemini are proven effective-context caps. | No DMW evaluation establishes those caps. LIT-634 verifies a tariff threshold, not an effective-context limit. | not verifiable |
| GEM-CL-SESSION-70 | 15/15/35/25/10 context allocation prevents noise and disk-CAS eviction reduces prompt occupancy. | Allocation is untested; evicting disk bytes does not remove already rendered prompt tokens. | no |
| GEM-CL-SESSION-71 | Automatically spawning at 10K raw tokens with a <=2K return is an optimal production isolation threshold. | LIT-583 supplies an illustrative pattern, not validated trigger/quality/cost defaults. | not verifiable |
| GEM-CL-SESSION-72 | The uncached 30-turn $9.44 baseline follows the stated token and Sonnet 4.6 assumptions. | Independent reconstruction below gives $9.4365 under an explicit current-user/prior-tool convention; LIT-633 verifies rates. | yes |
| GEM-CL-SESSION-73 | Stable cached replay costs exactly $1.45 across that workload. | No request/cache-write trace. One explicit idealized recurrence below gives $1.93074 instead; this is a counterexample to uniqueness, not a provider measurement. | not verifiable |
| GEM-CL-SESSION-74 | Naive summarization costs $0.98 with the supplied five-turn schedule. | Summary sizes, call usage and cache transitions missing; LIT-591 unresolved. | not verifiable |
| GEM-CL-SESSION-75 | The proposed hybrid costs $0.75, or $0.56 on Sonnet 5.5. | No executable simulation, per-request usage or summary overhead provided; source 16 unresolved. | not verifiable |
| GEM-CL-SESSION-76 | The stated dollar totals imply 92.0% and 48.2% reductions and are validated DMW savings. | Their approximate ratios can be computed, but conventional rounding gives about 92.1%/48.3%; no DMW measurement validates the totals. | partly |
| GEM-CL-SESSION-77 | Cold-fork $0.387/$0.483/$0.092 and ~$0.007 read costs are exact. | Broad rounded input-only arithmetic fits the stated token/rate pairs; display rounding and missing output/prewarm/rent/summary costs prevent exact totals. | partly |
| GEM-CL-SESSION-78 | The DMW hybrid guarantees sub-second TTFT and matches/exceeds full-context quality. | LIT-581 tests a different harness/model; LIT-615 is explanatory. No DMW or commercial-provider benchmark supports this forecast. | not verifiable |
| GEM-CL-SESSION-79 | Retaining agent_thought_chunk reconstructs the complete chain of thought across providers. | An optional streamed projection is not a complete model-state export. DMW CN-5 deliberately drops it; hidden/encrypted state is not reconstructed. | no |
| GEM-CL-SESSION-80 | Clients can implement the prescribed native-harness prompt rewrites and cache breakpoints through ordinary ACP. | ACP prompt/config APIs do not expose every provider prompt block, cache control or history replacement. Adapter/API-specific support is required. | no |
| GEM-CL-SESSION-81 | Both Anthropic and OpenAI prewarm through max_tokens: 0. | LIT-134 supports that Anthropic syntax; LIT-135 uses prompt_cache_options.prewarm. They are not interchangeable. | partly |
| GEM-CL-SESSION-82 | Prewarming on every fork/open or typing at 4.5 minutes is cheap and always improves net cost. | Writes are billed; unused prewarms and keepalives can add cost. No DMW cadence/ROI evidence; policies would introduce new paid calls. | not verifiable |
| GEM-CL-SESSION-83 | Native head forks necessarily reuse 100% of the parent's provider cache. | Exact scope, routing, compatible settings, boundaries and cache availability are still required (LIT-134/135/139). A native session fork is not a cache-hit guarantee. | no |
| GEM-CL-SESSION-84 | Switching to a smaller model necessarily degrades reasoning and should be blocked unless four future turns remain. | Single-turn input arithmetic does not establish quality or a universal four-turn break-even. No calibrated workload forecast supplied. | not verifiable |
| GEM-CL-SESSION-85 | A static mcp_call_extended router is required for newly discovered tools. | Report proposal. DMW already offers a session-wide stable tool union and per-turn authorization; no comparative evidence for replacing it. | not verifiable |
| GEM-CL-SESSION-86 | Production targets are >=80% cache hits after turn 2, a <60% alert band, <=5% compaction cost and <=15% compaction latency. | No cited DMW workload or calibrated threshold study establishes these numerical targets; they are proposed operational settings. | not verifiable |
| GEM-CL-SESSION-87 | Summary API calls exceeded 7% of instance cost when left unconstrained. | LIT-640 Table 2 reaches 7.2% in one tested configuration; the added causal claim about missing constraints and a general ceiling is not established. | partly |

## Arithmetic, accounting and evidence limits

### The 30-turn example

One explicit convention reproduces the uncached baseline. A turn sends its new 1,500 user/diff tokens; the prior turn contributes 4,000 tool-result and 800 assistant tokens. The current tool results become history for the next turn. Then input at turn `t` is:

```text
N_t = 8,000 + 1,500*t + 4,800*(t-1)
sum(N_1 ... N_30) = 3,025,500 input tokens
output = 30 * 800 = 24,000 tokens
uncached total = 3,025,500*3/1,000,000
               + 24,000*15/1,000,000
               = $9.4365
N_20 = 129,200
```

This is an independent reconstruction from the report's assumptions, not recovered simulation code. It supports about $9.44. Treating all 4,000 current tool tokens as present in the same request gives a different total; the convention must be stated.

For a deliberately simplified **one request per turn** cache example, write the first 9,500 tokens and then 6,300 newly added tokens per turn. Read only the preceding request's prefix on the next turn. With the same five-minute write/read/output rates:

```text
cache writes = N_30 = 192,200 tokens
cache reads = sum(N_1 ... N_29) = 2,833,300 tokens
total = 192,200*3.75/1,000,000
      + 2,833,300*0.30/1,000,000
      + 24,000*15/1,000,000
      = $1.93074
```

This is not a claim about actual provider internal caching or tool-loop behavior. It demonstrates that $1.45 is not uniquely determined by the reported totals. Real turns can contain several calls, different cache boundaries and generated-prefix reuse. The $0.98/$0.75/$0.56 totals need the missing per-request schedule, retained sizes, summaries, cache writes/reads, TTL misses and recovery calls.

From the displayed totals alone, `1-0.75/9.44=92.055%...` and `1-0.75/1.45=48.276%...`. They are conditional ratios, approximately 92.1% and 48.3% under conventional rounding. Rounded 129K fresh input costs $0.387 at $3/M; writing it at $3.75/M costs $0.48375, about $0.484. A 24.5K write costs $0.091875 and its full cached read costs $0.00735. These are input-only examples, not complete cold-handoff bills.

### Rent and model switching

At the checked 3.1 Pro standard prices, a 100K explicit prefix rents for $0.45/hour and saves $0.18 per full read relative to fresh input. The shortcut `4.50/(2.00-0.20)=2.5` reads/hour excludes initial creation. For a one-hour job that costs another $0.20 to create, more than `($0.45+$0.20)/$0.18=3.61` subsequent reads are needed against an entirely uncached comparator. A free implicit-hit comparator can change the answer completely. The Verdent worked example says 150K tokens at $4.50/M/hour for 24 hours costs $0.016/day; the multiplication is **$16.20/day**. Do not reuse that example.

The Opus/Haiku 150K input example follows the checked tiered tariffs. It says nothing by itself about output cost, task quality, later reuse or the optimal remaining-turn threshold. Future model/provider prices must be refreshed as route evidence.

### Accounting and control boundaries

Anthropic's ordinary `input_tokens` is separate from cache creation/reads; OpenAI's current total input includes detailed cached/write categories. Gemini's Developer API Interactions field and Cloud raw response field differ. The equation must normalize these meanings first. If a provider's output total includes reasoning, adding reasoning a second time overcharges it. Currency, batch/long-context tiers, reported versus estimated costs, missing usage and resettable cumulative counters also matter.

Current diagnostics are real but scoped. Anthropic requires previous-message comparison information and may return absent/pending data; OpenAI's current diagnostics use Responses API comparison options on supported models. No generic ACP result reveals every provider eviction or guarantees an exact turn invoice.

The report's context reconstruction is an inference. A small ledger can preserve chosen exact fields; it cannot prove all relevant constraints were selected. A hash identifies bytes but does not prove they remain available to another host. A streamed thought projection is not an export of hidden model state. An ACP client cannot assume it can rewrite a native harness's internal history or inject provider-specific cache breakpoints.

## Could not verify

- **LIT-591 / citation 16:** `unknown_url` has no title, author, publication or recoverable URL. Exact distinctive savings/default strings in the report do not provide an original simulation. **Suspected invention flag:** a missing source placeholder is established; invention of the architecture or simulation is not established. Treat it as unsourced report material.
- **LIT-603 / citation 31:** the exact Medium URL returned a web internal error and HTTP 403. Exact slug/title discovery did not recover a readable original. Author/date/full text remain unverified. **Suspected invention flag:** unresolved, no evidence of invention.
- **LIT-626 / citation 63:** the supplied Dissecting AI UUID returned a web fetch error and HTTP 404. The original Satish paper was resolved and read as LIT-581. The missing intermediary's wording is unverified. **Suspected invention flag:** broken or removed wrapper, not evidence that the paper was invented.
- **LIT-595 / citation 22:** web opening failed. Direct HTTP reached a matching title and site shell, but supplied no transcript or demonstration. No technical conclusion relies on video content.
- **LIT-598 / citation 25:** npm returned HTTP 403 in both access paths. Official GitHub README identity and fork claims were recovered. Installed/released package-version capability parity remains unverified.
- **LIT-585:** initial web open failed; direct HTTP returned the full article. **LIT-586/604:** direct HTTP hit 429 challenges, but readable web bodies were available. **LIT-592/619/624/630:** direct HTTP was blocked while readable web bodies were available. These are explicitly different access outcomes; no challenge page was treated as evidence.
- **LIT-593/594 / GEM-CL-SESSION-10:** no exact current implementation was found for the two named T3 lifecycle classes in the inspected official files/tree. A secondary article uses those names. This is limited source recovery, not proof that no equivalent mechanism exists or ever existed.
- **LIT-639:** original LLMLingua identity, DOI redirect and relevant full-paper HTML sections were verified. Its experiments do not establish the claimed code-syntax comparison. It is not the same paper as LIT-141 LongLLMLingua.
- **Provider-document inconsistency:** the Cloud overview's generic Gemini-4 minimum is 4,096, while its exact Argon guide says 6,144. The report's single family-wide threshold hides this. Preserve API/model/page dates and test actual support. No model version named in the report was demonstrated to be invented.
- **Untested DMW predictions:** sub-second TTFT, 100% exact-reference/ontology retention, 80% hit rate after two turns, 60% alert band, 5% cost/15% latency overhead ceilings, guaranteed positive 4K clearing ROI, four-turn switch break-even, all default token partitions and $0.75/$0.56 hybrid totals have no supplied DMW trace or controlled experiment.

## Report conclusions and DMW comparison notes

The English report summary is: treat native sessions as disposable local caches, use no-replay restore where supported, keep stable prompt prefixes, replace consumed observations with recoverable references, retain exact active state and recent turns, precompute older summaries, and expose cost/context budgets. Its actionable additions are candidates for local experiments. The claimed optimality and guarantees exceed the evidence.

The comparison used [Johannes intent](../../../sources/johannes-intent-2026-10-20.md), [processes](../../../components/processes.md), [vector search](../../../components/vector-search.md), [capabilities](../../../components/capabilities.md), [threads](../../../components/threads.md), [connector](../../../components/connector.md), [MCP endpoint](../../../components/mcp-endpoint.md), [content](../../../components/content.md), and ADR-0007/0008/0015/0016/0017/0018. ADR-0007 is accepted. The other listed ADRs are marked proposed in the checkout. Their 2026-10-20 labels are repository provenance, not the current clock. The current Thread/connector text and proposed processes refinements differ; neither is silently rewritten.

### Differences from the earlier report and audit

The earlier audit already separates the canonical log, native runtime state and prompt caching. It marks capsules, compatibility completeness and DMW savings as untested. This report strengthens those into a mandatory four-stage pipeline and numerical guarantees without new DMW evidence. That is a conflict in evidential strength, not a measured advance.

New benchmark evidence is useful for testing clearing and recent tails, with an important workload warning. It does not establish a universal policy. CompactionRL is training evidence with revision changes, not a drop-in context-manager improvement. New diagnostics and tariff checks are concrete implementation leads. They remain API- and model-scoped.

The report suggests preserving complete thought traces; current CN-5 deliberately drops them. It assumes a shared HTTP CAS can supply every missing artifact; ADR-0018 keeps derived bytes local and leaves shared storage open. It proposes automatic prewarm on fork/open and background summaries, while T-7/T-10 say nothing runs merely because of a fork. Any model work must remain on the host connector under the user's configured route and control.

### Actionable recommendations for owner review

These are suggestions, never decisions. The topic token is SESSION. Each recommendation has one relation to the current design and one action.

- **GEM-REC-SESSION-01 — Keep canonical authority: agrees with the design.** [ADR-0007](../../../adr/0007-thread-log-and-agent-sessions.md), [T-4/T-5](../../../components/threads.md). **Suggestion:** Retain frozen inputs and the append-only log as authority; native sessions, summaries and KV caches remain reconstructible aids.
- **GEM-REC-SESSION-02 — Resume without redundant replay: design differs (how).** [P-15 E-2](../../../components/processes.md#p-15--local-first-lazy-and-memoised) names load, while the report prefers resume; [T-11](../../../components/threads.md) forbids uncertain paid-call replay. **Suggestion:** Consider negotiated v1 resume before load/fresh reconstruction, and never repeat an accepted or possibly paid turn to repair context.
- **GEM-REC-SESSION-03 — Compatibility and coverage: new idea not yet covered.** [CAP-1/CAP-5](../../../components/capabilities.md), [P-15 E-1/E-3](../../../components/processes.md). **Suggestion:** Record protocol/harness revision, host-local workspace identity, route/profile, instruction/tool/skill digests and confirmed ancestor coverage; test the record rather than claiming it is sufficient by inspection.
- **GEM-REC-SESSION-04 — Portable forks and cleanup: agrees with the design.** [T-9/T-10](../../../components/threads.md), [ADR-0007](../../../adr/0007-thread-log-and-agent-sessions.md). **Suggestion:** Keep fresh reconstruction at the selected canonical boundary; use native forks only when an exact boundary mapping is verified, and close only unused owned sessions.
- **GEM-REC-SESSION-05 — Facts by route: agrees with the design.** [ADR-0017](../../../adr/0017-capabilities-as-discovered-facts.md), [Johannes intent](../../../sources/johannes-intent-2026-10-20.md). **Suggestion:** Keep tariffs, cache minima, retention, limits and available controls as dated route facts or explicit overrides, never model-name constants.
- **GEM-REC-SESSION-06 — Stable rendering and tools: agrees with the design.** [P-15 E-4](../../../components/processes.md), [MCP transport](../../../components/mcp-endpoint.md#transport), [ADR-0016](../../../adr/0016-skills-as-versioned-agent-skills.md). **Suggestion:** Preserve stable definitions and deterministic tool/schema ordering while checking current per-turn permissions; follow actual provider tools/system order rather than forcing a universal four-slot template.
- **GEM-REC-SESSION-07 — Prewarm and TTL economics: new idea not yet covered.** [T-10/T-12](../../../components/threads.md), [P-15 E-6](../../../components/processes.md). **Suggestion:** Evaluate explicit user-configured prewarming/keepalive and TTL policies with billed write cost and unused opens included; do not add paid calls just because a Thread opens or someone types.
- **GEM-REC-SESSION-08 — Model-switch estimates: new idea not yet covered.** [Thread route settings](../../../components/threads.md#t-3--versions-paths-and-bindings), [CAP-3](../../../components/capabilities.md). **Suggestion:** Show a conditional whole-workload cost comparison before a requested switch, including new suffix/output and long-context tiers, without imposing the unsupported four-turn block or a quality assumption.
- **GEM-REC-SESSION-09 — Optional hybrid rebuild: new idea not yet covered.** [T-5](../../../components/threads.md), [processes P-15](../../../components/processes.md). **Suggestion:** Trial versioned milestone summaries plus exact state, recoverable observations and a recent tail as an optional local preamble method, with explicit source-entry bounds and no post-fork facts leaking backward.
- **GEM-REC-SESSION-10 — Exact constraints and references: agrees with the design.** [content D-2/D-4](../../../components/content.md), [ADR-0008](../../../adr/0008-steps-and-workflows-as-pinned-definitions.md). **Suggestion:** Carry exact IRIs, source versions, user constraints, rejected approaches and unresolved failures by typed reference or verbatim field, distinguishing proposals from Johannes's accepted decisions.
- **GEM-REC-SESSION-11 — Canonical reconstruction content: design differs (how).** [CN-5](../../../components/connector.md#cn-5--running-a-turn-through-acp-the-subscription-route), [T-16](../../../components/threads.md). **Suggestion:** Rebuild from recorded messages, outcomes and versioned evidence; do not require raw thought chunks or credential/authentication material in a portable context ledger.
- **GEM-REC-SESSION-12 — Reuse local caches: agrees with the design.** [P-15 E-7/E-8/E-10](../../../components/processes.md), [ADR-0018](../../../adr/0018-curated-artifacts-and-local-derived-data.md). **Suggestion:** Reuse existing local immutable caches and bounded batch reads, keeping exact original-byte hashes distinct from canonical render digests and retaining used results in the log.
- **GEM-REC-SESSION-13 — Cross-host byte availability: design differs (how).** [ADR-0018](../../../adr/0018-curated-artifacts-and-local-derived-data.md), [vector V-5](../../../components/vector-search.md). **Suggestion:** Treat missing derived bytes as a possible rebuild cost or failure; leave shared CAS upload/retention as Q-83 advice rather than assuming every hash is fetchable from the server.
- **GEM-REC-SESSION-14 — Version changes: agrees with the design.** [T-3/T-4](../../../components/threads.md), [content references](../../../components/content.md). **Suggestion:** Keep historical bytes immutable and append explicit new-version deltas, while making the currently bound version unambiguous to the agent.
- **GEM-REC-SESSION-15 — Selective clearing: new idea not yet covered.** [T-4/T-5](../../../components/threads.md), [MCP recorded reads](../../../components/mcp-endpoint.md#what-is-recorded). **Suggestion:** Try deterministic clearing only for recoverable consumed results, preserve call/result pairing and active failures, and measure suffix invalidation plus later recovery cost.
- **GEM-REC-SESSION-16 — Thresholds and retention: new idea not yet covered.** [P-15](../../../components/processes.md), [CAP-5](../../../components/capabilities.md). **Suggestion:** Choose configurable trigger/depth/tail values from sanitized workload evidence; keep 70/75%, K=4, 250/4000-token and ten-turn values as hypotheses.
- **GEM-REC-SESSION-17 — Compression quality: new idea not yet covered.** [content versions](../../../components/content.md), [T-4 compaction provenance](../../../components/threads.md). **Suggestion:** Check exact-field survival, omitted constraints and downstream task outcomes separately; neither schema validation nor 98% line matching establishes losslessness.
- **GEM-REC-SESSION-18 — Usage accounting: agrees with the design.** [T-12](../../../components/threads.md#t-12--usage-fr-conn-7), [CN-5/CN-6](../../../components/connector.md). **Suggestion:** Keep raw route-specific usage and null unknowns beside normalized estimates, count inclusive reasoning/output once, and separate session totals, exchange costs, summary calls and cache rent.
- **GEM-REC-SESSION-19 — Latency evidence: new idea not yet covered.** [CN-5/CN-6](../../../components/connector.md). **Suggestion:** Measure startup/restore, prompt assembly, first visible token, tool time and compaction separately; use matched runs to estimate cache benefit rather than labeling all TTFT as prefill.
- **GEM-REC-SESSION-20 — User-controlled budgets: new idea not yet covered.** [T-12/Q-50](../../../components/threads.md), [Johannes control intent](../../../sources/johannes-intent-2026-10-20.md). **Suggestion:** Ask Johannes to review configurable warnings, enforceable local operation limits and unknown-cost behavior before adding money caps, automatic effort downgrades or central budget synchronization.
- **GEM-REC-SESSION-21 — Bounded auxiliary work: new idea not yet covered.** [processes P-1/P-9/P-13](../../../components/processes.md), [T-7](../../../components/threads.md). **Suggestion:** Make summary jobs and optional child work explicit local process steps with usage records; avoid unconfigured background model calls or automatic spawning at a fixed token count.
- **GEM-REC-SESSION-22 — Honest runtime boundaries: agrees with the design.** [ADR-0015](../../../adr/0015-tools-run-on-the-hosts-connector.md), [P-4/P-6](../../../components/processes.md). **Suggestion:** Keep the reviewed Node runtime and its documented limits; present OS/WASM isolation as a separate stronger proposal, since worktrees, session folders and smaller contexts are not security sandboxes.
- **GEM-REC-SESSION-23 — Embedding continuity: design differs (how).** [vector V-4](../../../components/vector-search.md#v-4--embedding-runs-through-the-connectors-routes), [Q-80 answer](../../../sources/johannes-intent-2026-10-20.md#answers-to-q-80-condensing-the-v1-workflow-and-q-81-same-day-verbatim). **Suggestion:** Start with v1 sentence-transformers and existing embeddings; session-memory research gives no reason to replace that flow, re-embed everything or add a new retrieval stack.
- **GEM-REC-SESSION-24 — Vendor compaction dependency: new idea not yet covered.** [local-first P-15](../../../components/processes.md), [routes](../../../components/connector.md). **Suggestion:** Compare local deterministic masking first; assess Morph only as an optional configured paid route with measured retention, without adopting its zero-error or portable-quality claims.
- **GEM-REC-SESSION-25 — Protocol precision: design differs (how).** [CAP-1](../../../components/capabilities.md), [MCP transport](../../../components/mcp-endpoint.md#transport), [CN-5](../../../components/connector.md). **Suggestion:** Track stable ACP v1 versus draft v2 and actual compaction IDs/chunks; retain DMW's explicit MCP revision until owners review a change, and test adapter-specific prompt/cache controls.
- **GEM-REC-SESSION-26 — Reproducible evaluation: new idea not yet covered.** [T-4/T-12](../../../components/threads.md), [processes tests](../../../components/processes.md#testing). **Suggestion:** Benchmark canonical replay, clearing and optional summary hybrids on fictional/sanitized tasks with per-request accounting, exact-reference checks, task gains/losses, cold host recovery and artifact-unavailable cases before setting savings targets.
- **GEM-REC-SESSION-27 — Evidence and decisions: agrees with the design.** [Johannes intent](../../../sources/johannes-intent-2026-10-20.md), [earlier audit](../agent-sessions-caching-and-compaction.md). **Suggestion:** Keep both captured reports and audits unchanged, retain source/version caveats in synthesis, and submit recommendations for owner review without automatic spec edits.

### Synthesis handoff

Prioritize the narrow, evidence-backed items: capability-gated restore, source-tagged cache/pricing facts, correct inclusive token accounting, exact version references and local cache reuse. Preserve the v1 sentence-transformers flow first. Test clearing and recent-tail retention before introducing summaries or a new service. Keep the reviewed Node runtime distinct from stronger isolation proposals.

Do not carry forward the archived OpenCode identity, OTRC-as-summarization, 120:1-as-TRC, old Claude minima, 30-minute Claude-on-Bedrock claim, blanket older-OpenAI discount, mixed CompactionRL revisions, universal prewarm syntax, complete thought export or guaranteed 100% fork cache hits. Keep the reproducible $9.44 example as a labelled toy; withhold the hybrid savings/TTFT/quality forecasts pending trace-level evaluation.

Metadata handoff: **new source IDs LIT-580–640 (61 records)**; **reused cited IDs LIT-110, 120, 121, 123, 125, 130, 134, 135, 138, 139**. Claims **GEM-CL-SESSION-01–87**; recommendations **GEM-REC-SESSION-01–27**. All 69 citation IDs are mapped above. This audit adds advice only and makes no automatic specification changes.

