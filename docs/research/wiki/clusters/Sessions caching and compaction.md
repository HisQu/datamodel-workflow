# Sessions caching and compaction

23 LIT source records; 22 verified identities; 1 unresolved. Source support: 1 not verifiable, 1 partly, 21 yes.

Audit checked **2026-10-19**. Source clusters count once as sources. They are not unique-paper counts. All resolved notes are conservatively skimmed; no complete-paper study is asserted.

[Completed literature audit](../../literature/agent-sessions-caching-and-compaction.md) · [Original supplied report](../../2026-10-20-gpt6-pro/session-efficiency.md) · [Research index](../../index.md) · [Implications](../../implications-for-dmw.md) · [[00 Index]]

## Report summary and DMW comparison

The English report summary is: keep DMW's append-only log authoritative; reuse compatible native sessions; restore them without unnecessary replay; rebuild from canonical evidence on a miss or incompatible fork; keep stable prompt content unchanged; compact occasionally using a versioned state aid plus exact references; measure actual cache usage and cost. Its most useful additions are observability, explicit compatibility tracking and bounded portable context. Its weakest parts are untested savings targets and treating native boundaries or display summaries as stronger guarantees than the sources provide.

The following are suggestions for Johannes and the component owners. They are not decisions. ADR-0007 is accepted in the checkout. ADR-0008 and ADR-0015–0018 are labelled proposed. The older Thread/connector text and proposed processes text differ; neither is silently treated as a verified implementation.

## Sources

- [[acp2026resume|LIT-120 — Resuming of existing sessions / Session Setup]] — standard_cluster; skimmed; support yes.
- [[acp2025fork|LIT-121 — Forking of existing sessions]] — standard_draft; skimmed; support yes.
- [[acp2026usage|LIT-122 — Session Context Size and Cost / End-Turn Token Usage]] — standard_cluster; skimmed; support yes.
- [[acp2026v2sessions|LIT-123 — v2 Session Resume Replay / v2 Required Session Methods]] — standard_draft_cluster; skimmed; support yes.
- [[acp2026compaction|LIT-124 — Session Compaction]] — standard; skimmed; support yes.
- [[anthropicndcodelifecycle|LIT-125 — How Claude Code works]] — documentation; skimmed; support yes.
- [[anthropicndcompacthooks|LIT-126 — Hooks reference]] — documentation; skimmed; support yes.
- [[anthropicndsdksessions|LIT-127 — Work with sessions]] — documentation; skimmed; support yes.
- [[openaindappserver|LIT-128 — Codex App Server]] — documentation; skimmed; support yes.
- [[openai2026codexsource|LIT-129 — Codex: slash commands, rollout reconstruction and resume/fork tests]] — software_source_cluster; skimmed; support yes.
- [[opencodendcontext|LIT-130 — Agents / Config / Troubleshooting]] — documentation_cluster; skimmed; support yes.
- [[opencode2026acpsource|LIT-131 — OpenCode: TUI fork commands and ACP implementation]] — software_source_cluster; skimmed; support yes.
- [[t3code2026acpruntime|LIT-132 — T3 Code: ACP client, runtime, Antigravity preference and provider-switching design]] — software_source_cluster; skimmed; support yes.
- [[t3code2026claudefork|LIT-133 — ClaudeAdapterV2.test.ts]] — software_source; skimmed; support partly.
- [[anthropicndpromptcache|LIT-134 — Prompt caching]] — documentation; skimmed; support yes.
- [[openaindpromptcache|LIT-135 — Prompt caching / API deployment checklist]] — documentation_cluster; skimmed; support yes.
- [[openaindcompaction|LIT-136 — Compaction / Conversation state / Data controls in the OpenAI platform]] — documentation_cluster; skimmed; support yes.
- [[openaindagentstate|LIT-137 — Results and state]] — documentation; skimmed; support yes.
- [[google2026developercache|LIT-138 — Context caching]] — documentation; skimmed; support yes.
- [[googlecloud2026cache|LIT-139 — Context caching overview]] — documentation; skimmed; support yes.
- [[liu2024middle|LIT-140 — Lost in the Middle: How Language Models Use Long Contexts]] — paper; skimmed; support yes.
- [[jiang2024longllmlingua|LIT-141 — LongLLMLingua: Accelerating and Enhancing LLMs in Long Context Scenarios via Prompt Compression]] — paper; skimmed; support yes.
- [[codexndstartupunresolved|LIT-142 — Unresolved report-attributed Codex startup-source enumeration]] — unresolved_source; unread; support not verifiable.

## Report-wide claims and evidence limits

These remain in the completed audit. Source notes retain their own exact summary and bounded claim content. The following audit section preserves the additional claim limits and failed-route evidence:

## Report claim ledger

The evidence column refers to the primary URLs in the source register. The original report is the source for its own proposals and arithmetic. A yes on arithmetic means the calculation follows under the stated assumptions, not that a DMW measurement exists.

| Claim ID | Exact report assertion, translated or closely grouped | Evidence | Verdict |
|---|---|---|---|
| SC-01 | Harness behavior makes a canonical DMW log with disposable native sessions the right architecture. | LIT-125, 127–129, 131–132; architectural inference, consistent with ADR-0007 | partly |
| SC-02 | Claude continue/resume retains the ID; fork creates a new history copy. | LIT-125, 127 | yes |
| SC-03 | Claude clears old tool output, then summarizes; early details can be lost; persistent rules and compact focus help. | LIT-125 | yes |
| SC-04 | Claude MCP tool definitions are deferred and loaded as needed. | LIT-125 | yes |
| SC-05 | PreCompact/PostCompact exist; the latter supplies `compact_summary`. | LIT-126 | yes |
| SC-06 | Codex has the exact named five-way startup-source enumeration. | LIT-142 | not verifiable |
| SC-07 | Codex offers saved-chat resume, current-chat fork and context compaction. | LIT-128–129 | yes |
| SC-08 | Codex reconstructs model history and resume/fork hydration from rollouts. | LIT-129 | yes |
| SC-09 | OpenCode has hidden compaction/summary agents and child sessions. | LIT-130 | yes |
| SC-10 | OpenCode offers a TUI fork command. | LIT-131 | yes |
| SC-11 | OpenCode exposes `auto`, `prune` and a reserved compaction buffer. | LIT-130 | yes |
| SC-12 | OpenCode accepts MCP configuration for new/load/resume/fork. | LIT-131 | yes |
| SC-13 | OpenCode persists session/message state locally with project storage. | LIT-130 | yes |
| SC-14 | T3 effect-acp exposes resume and fork methods. | LIT-132 | yes |
| SC-15 | T3 Antigravity prefers resume to avoid historical tool-event replay. | LIT-132 | yes |
| SC-16 | T3 runtime distinguishes a stored native session ID and load/resume operations. | LIT-132 | yes |
| SC-17 | T3 Claude tests establish the cited resume-at/fork rollback cases as equivalents of collaborative Thread boundaries. | LIT-133; native tests exist, exact original case and boundary equivalence not established | partly |
| SC-18 | ACP v1 resume stabilized on 2026-04-22 and restores without history replay. | LIT-120 | yes |
| SC-19 | ACP fork remains Draft; the proposal takes session/cwd/MCP options and returns an active child. | LIT-121 | yes |
| SC-20 | A fork at an arbitrary message ID is not guaranteed by that proposal. | LIT-121 | yes |
| SC-21 | Stable `usage_update` reports used context, context size and optional cumulative currency cost. | LIT-122 | yes |
| SC-22 | ACP recommends warning bands at 75%, 90% and above 95%. | LIT-122 | yes |
| SC-23 | Those bands justify preparing/forcing DMW compaction or handoff at the same thresholds. | LIT-122 supports warnings, not this automatic policy | partly |
| SC-24 | Session usage does not define stable detailed turn-token accounting. | LIT-122 | yes |
| SC-25 | Cache-hit tokens still count toward context-window occupancy. | LIT-122 | yes |
| SC-26 | Canonical thread state, native sessions and prompt caches have distinct semantics; session reuse alone does not ensure a hit. | LIT-120, 127, 135–137 | yes |
| SC-27 | Shared stable content should precede volatile content for reusable prefixes. | LIT-134–135, 138 | yes |
| SC-28 | Anthropic supports automatic/explicit breakpoints, four slots, 20-block lookup and five-minute/one-hour TTLs. | LIT-134 | yes |
| SC-29 | The report's Sonnet 5.5 tariffs and 1.25×/2× write, 0.05× read multipliers match the checked table. | LIT-134, dated model-specific facts | yes |
| SC-30 | Anthropic append-only automatic caching and placing a boundary before volatile content preserve reusable prefixes. | LIT-134 | yes |
| SC-31 | OpenAI GPT-5.6+ documents implicit/explicit boundaries and at least 30-minute reuse eligibility; older models differ. | LIT-135 | yes |
| SC-32 | OpenAI cache reuse is machine-local and depends on matching rendered context/settings. | LIT-135 | yes |
| SC-33 | OpenAI documents stable tools with call restrictions, prewarming and cached/write token reporting. | LIT-135 | yes |
| SC-34 | Gemini Developer API documents implicit caching from 2.5, current minimum table and `usage.total_cached_tokens`, but no implicit TTL guarantee. | LIT-138; current SDK/API scope matters | yes |
| SC-35 | Google Cloud documents a 90% implicit-hit discount, cached-token reporting and at most 24-hour implicit prefix retention. | LIT-139 | yes |
| SC-36 | Lost in the Middle found lower performance for middle-position evidence in tested long contexts. | LIT-140; historical models/tasks only | yes |
| SC-37 | LongLLMLingua reported 1.4–2.6× latency acceleration around 10k tokens at 2–6× compression. | LIT-141; original experimental conditions | yes |
| SC-38 | A natural-language compaction summary can lose details and should not be treated as exact history. | LIT-125; no universal losslessness guarantee in LIT-124/136 | yes |
| SC-39 | Capsule + exact ledger + tail + retrieval is sufficient for reliable portable DMW reconstruction. | Report proposal; no DMW experiment or correctness proof | not verifiable |
| SC-40 | Twenty perfect-hit turns over a 20k prefix cost $0.088 versus $0.80 under the stated Sonnet five-minute rates: 89% less. | Report arithmetic using LIT-134; 0.020×(2.5+19×0.1)=0.088 | yes |
| SC-41 | One-hour writes give about 85.3% prefix savings in that example. | Report arithmetic using LIT-134; 1−(2+19×0.05)/20=85.25% | yes |
| SC-42 | One normal request plus 19 Google Cloud hits at 0.1× gives 85.5% prefix savings. | Report arithmetic using LIT-139; 1−2.9/20 | yes |
| SC-43 | If 70% of input spending is reusable and that part falls 84–89%, total input spending falls about 59–62%. | Conditional arithmetic in report; 58.8–62.3%, not total API spending | yes |
| SC-44 | Reducing 100k replay tokens to 35k or 20k is a 65% or 80% input reduction. | Illustrative arithmetic in report; composition and quality untested | yes |
| SC-45 | Greater than 90% static-prefix cache hits is a realistic DMW engineering target. | No DMW workload/hit trace supplied | not verifiable |
| SC-46 | DMW can realistically target 50–65% total input savings and 60–80% cold-rebuild reduction. | No DMW cost/quality benchmark supplied | not verifiable |
| SC-47 | Deliberate compaction epochs are cheaper than repeatedly rewriting summaries. | LIT-135 supports prefix stability; net cost also depends on reduced input and write charges | partly |
| SC-48 | The proposed compatibility key is sufficient to select safe native reuse. | Report design proposal; necessary fields are plausible, sufficiency untested | not verifiable |
| SC-49 | Server budget counters, branch reservations and a governor are the most robust accounting policy. | Report design proposal; no comparative evidence or accepted DMW budget decision | not verifiable |
| SC-50 | Local content-addressed artifacts make exact cross-host reconstruction cheaply available. | Versioned bytes fit DMW design; availability, rebuild cost and model drift limit the claim | partly |

### Original evidence versus inferences

**Original evidence:** primary documents establish specific protocol methods, cache rules, hook fields, persistence behavior and historical experimental results. The tariff arithmetic above is independently recomputed. No real DMW workload, personal conversation, database or paid model call was used.

**Report inferences:** the compatibility key, capsule schema, exact-data categories, epoch policy, normalized metrics, four budget categories and branch reservations are design proposals. Native support is precedent for implementing them, not validation of their correctness. Exact IDs/hashes protect reference identity; they do not prove that a summary preserved every relevant constraint or that a referenced artifact remains available on another PC.

**Untested DMW predictions:** hit rates, total savings, quality after handoff, frequency of full replay, and near-zero summary-only rebuilds have no measured DMW evidence. The original report does label its percentages as engineering targets. Preserve that label. LongLLMLingua cannot validate those numbers, since it studies a different compression method and workload.

## Could not verify

- **LIT-142 / SC-06:** the original five-way Codex enumeration could not be traced. Inspected the public commit's `codex-rs/tui/src/session_start.rs`, `tui/src/app.rs`, slash commands and session reconstruction. The current startup action type differs. No original filename or commit exists in the report to resolve the discrepancy. **Suspected invention flag: unresolved, no evidence of invention.** It may be an older or different source.
- **LIT-133 / SC-17:** the exact original T3 test snapshot is unavailable. Independently opened tests confirm native fork/cursor safeguards, but not the report's exact opaque line reference. **Suspected invention flag: none established.** Do not turn implementation-specific cursor support into a generic ACP claim.
- Both paper DOI URLs were opened directly. The web tool returned “URL … is not accessible via this tool.” The ACL publisher records, full papers and LongLLMLingua preprint worked. The DOI strings are publisher metadata; DOI resolver accessibility was not verified. These are not counted as failed source identities.
- Public GitHub requests to the OpenCode `main` tree and the Codex `core/src/codex.rs` path returned HTTP 404. The official OpenCode repository reports `dev` as default; its current ACP paths are under `packages/cli`. Codex reconstruction is under `core/src/session/rollout_reconstruction.rs`. Corrected URLs were opened successfully. These are layout mismatches, not missing projects.
- A guessed OpenAI SDK results path and a guessed cache-diagnostics path failed. The official navigation resolved the SDK guide to `/api/docs/guides/agents/results`, which was read. No claim relies on the failed diagnostics path. An initial ACP turn-usage open also failed; the exact navigation link subsequently opened successfully.
- No source establishes guaranteed native-session durability, universal native fork boundaries, lossless summaries, provider-independent cache fields, or the DMW forecasts in SC-39/45/46/48/49. These gaps remain visible in the claim ledger. **No named paper or provider feature was shown to be invented.**

## Open questions

Use the unverified claim units above to define any later experiment. No source-level yes verdict proves DMW effectiveness, safety, speed or cost. Decisions remain with Johannes.

## Completed Gemini supplement

[[Gemini Sessions caching and compaction]] records the later report’s conclusions, corrections, complete citation map and advisory comparisons. [Authoritative source audit](../../literature/gemini/session-efficiency.md), checked 2026-10-19. Earlier cluster claims above retain their original scope and verdicts.

New audited source aliases: [[gem580-acp-v1-overview-and-transports|LIT-580]], [[gem581-beyond-token-savings-v1|LIT-581]], [[gem582-zylos-context-compaction-review|LIT-582]], [[gem583-context-engineering-production-advice|LIT-583]], [[gem584-compaction-workflow-anecdote|LIT-584]], [[gem585-cross-provider-caching-guide|LIT-585]], [[gem586-morph-deletion-compaction-guide|LIT-586]], [[gem587-acp-session-close|LIT-587]], [[gem588-respan-claude-caching-guide|LIT-588]], [[gem589-gemini-cache-rent-analysis|LIT-589]], [[gem590-compaction-policy-commentary|LIT-590]], [[gem591-unresolved-citation-16|LIT-591]], [[gem592-opencode-persistence-commentary|LIT-592]], [[gem593-t3-code-public-architecture-cluster|LIT-593]], [[gem594-pyshine-t3-architecture-article|LIT-594]], [[gem595-t3-tutorial-video-limited-access|LIT-595]], [[gem596-claude-code-checkpointing|LIT-596]], [[gem597-claude-code-session-management|LIT-597]], [[gem598-claude-acp-adapter|LIT-598]], [[gem599-archived-go-opencode-repository|LIT-599]], [[gem600-acp-supported-agent-directory|LIT-600]], [[gem601-opencode-v2-api|LIT-601]], [[gem602-goose-acp-providers|LIT-602]], [[gem603-unresolved-codex-commentary|LIT-603]], [[gem604-t3-competitor-comparison|LIT-604]], [[gem483-agent-client-protocol-acp-agentic-ai-knowledge-base|LIT-605]], [[gem524-introduction-agent-client-protocol|LIT-606]], [[gem607-acp-and-mcp-distinction|LIT-607]], [[gem608-acp-changelog-and-dated-updates|LIT-608]], [[gem394-agent-client-protocol-overview-acpex-v0-1-1-hexdocs|LIT-609]], [[gem610-acp-session-list-rfd|LIT-610]], [[gem611-acp-session-modes|LIT-611]], [[gem612-dart-acp-client-library|LIT-612]], [[gem613-snappy-host-skill-bundle|LIT-613]], [[gem614-verdent-gemini-pricing-guide|LIT-614]], [[gem615-minio-prompt-cache-explanation|LIT-615]], [[gem616-finout-pricing-commentary|LIT-616]], [[gem617-pe-collective-pricing-commentary|LIT-617]], [[gem618-aws-bedrock-cache-guide|LIT-618]], [[gem619-tensormesh-cache-pricing-guide|LIT-619]], [[gem620-crazyrouter-sonnet-guide|LIT-620]], [[gem621-packet-ai-cache-savings-guide|LIT-621]], [[gem622-gemini-4-argon-guide|LIT-622]], [[gem623-firebase-caching-guide|LIT-623]], [[gem624-historical-vertex-cache-tutorial|LIT-624]], [[gem625-google-cache-notebook|LIT-625]], [[gem626-unresolved-dissecting-ai-wrapper|LIT-626]], [[gem627-compactionrl-v1|LIT-627]], [[gem628-compactionrl-commentary|LIT-628]], [[gem629-compactionrl-v2|LIT-629]], [[gem630-prompt-cache-explanation|LIT-630]], [[gem631-requesty-gateway-measurements|LIT-631]], [[gem632-langchain-cache-evaluation|LIT-632]], [[gem633-official-claude-pricing|LIT-633]], [[gem634-official-gemini-pricing|LIT-634]], [[gem635-official-openai-pricing|LIT-635]], [[gem636-claude-cache-diagnostics|LIT-636]], [[gem637-openai-cache-diagnostics|LIT-637]], [[gem638-current-opencode-mini-and-accounting-source|LIT-638]], [[gem639-llmlingua-distinct-from-longllmlingua|LIT-639]], [[gem640-original-observation-masking-and-summarization-cost-study|LIT-640]]
