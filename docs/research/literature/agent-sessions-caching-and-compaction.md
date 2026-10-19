# Agent sessions, caching and compaction: literature audit

Checked on **2026-10-19**, starting at 10:38 UTC / 12:38 Europe/Berlin (CEST, UTC+02:00). The report folder and some project documents are labelled 2026-10-20. That date is not the verification date. The audited report itself says 19 October. No claim about a future publication or future implementation was verified.

Scope: [session-efficiency.md](../2026-10-20-gpt6-pro/session-efficiency.md), read in full. This file gives research advice. It changes no specification or decision. The comparison uses the supplied [Johannes intent](../../sources/johannes-intent-2026-10-20.md), [processes](../../components/processes.md), [threads](../../components/threads.md), [connector](../../components/connector.md), [capabilities](../../components/capabilities.md), [vector search](../../components/vector-search.md), [MCP endpoint](../../components/mcp-endpoint.md), [content](../../components/content.md), and ADR-0007, 0008, 0015–0018. Their stated dates and acceptance statuses are repository evidence, not independently verified chronology.

## Takeaway and audit rules

The central design is sound advice and already largely present in DMW: keep the canonical log, native session state and provider prompt cache separate. Resume can avoid client history replay. It does not guarantee a provider cache hit or eliminate billed history. Generic ACP forking still does not guarantee a fork at an arbitrary DMW entry. A portable summary is a proposed context aid, not an exact replacement for history.

All verified external URLs below were opened and their relevant evidence read. Repository files were fetched from public upstream repositories, without opening local session data or credentials. Corporate documentation authors are named as organisations where no individual byline exists. RFD handles are preserved where a full personal name was not established. Living documentation has no inferred publication year: its retrieval date is explicit. Related pages are documented clusters and count as one source entry. The report's opaque citation markers cannot identify an original URL or revision by themselves. Independent matches do not recover those original snapshots.

**Source counts:** 23 entries, LIT-120–LIT-142. Verified source identities with at least one working primary URL: **22**. Unresolved original source identity: **1**. Entry support verdicts: **yes 21; partly 1; no 0; not verifiable 1**. A yes verdict supports the stated bounded claim, not the report's whole architecture or predictions.

**Report claim counts:** 50 non-overlapping claim bundles, SC-01–SC-50 below. **Yes 39; partly 5; no 0; not verifiable 6.** Repeated assertions in the original report count once. A bundle contains closely related assertions with one verdict; different evidential strength is separated. Supplementary current-source findings and advice are labelled separately and are not added to this denominator. Calculations can be correct even when deployment savings are untested.

## Source register

### LIT-120 · ACP v1 session resume and load

**Citation:** @josevalim, author; @benbrandt, champion; Agent Client Protocol contributors. *Resuming of existing sessions*. ACP RFD, completed 2026-04-22; capability revision 2026-04-14. Cluster includes *Session Setup*, ACP v1, undated living specification, retrieved 2026-10-19. **URLs:** [RFD](https://agentclientprotocol.com/rfds/session-resume), [v1 session setup](https://agentclientprotocol.com/protocol/v1/session-setup).

**Summary:** The completed RFD separates restoration from history delivery. The current v1 specification requires clients to check `agentCapabilities.sessionCapabilities.resume`. Resume restores context and reconnects requested MCP servers without sending historical `session/update` messages before its response. Load separately requires `loadSession` and replays retained history. Resume is not a promise of persistent storage on every agent, unlimited session lifetime, successful reconstruction, or a warm model cache. These are distinct contracts.

**Report attribution:** SC-18 and the v1 part of SC-26: stabilization date and no-replay semantics. The preference for resume is the report's policy inference. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

### LIT-121 · ACP fork proposal

**Citation:** @josevalim, author; @benbrandt, champion; Agent Client Protocol contributors. *Forking of existing sessions*. ACP RFD, **Draft**; revisions 2025-11-17 through 2026-10-12. **URL:** [fork RFD](https://agentclientprotocol.com/rfds/session-fork).

**Summary:** The proposal creates a distinct active session from an existing session. Its request includes the source session ID, working directory and MCP configuration. Its October revision says the returned fork can be prompted immediately. An optional message ID is described as a possible future addition. The draft example still uses `session: {fork: {}}`; implementations can expose a different versioned capability shape. A proposal example is not a safe substitute for checking the negotiated schema and agent response.

**Report attribution:** SC-19–SC-20: draft status, request shape and absence of a standardized arbitrary-message fork. The report accurately quotes the draft shape, but should not present it as a stable v1 capability path. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

### LIT-122 · ACP session usage and unfinished turn accounting

**Citation:** @ahmedhesham6, author; @benbrandt, champion; Agent Client Protocol contributors. *Session Context Size and Cost*, completed 2026-06-05; and *End-Turn Token Usage*, Draft, split out 2026-06-02. ACP RFD cluster. **URLs:** [session usage](https://agentclientprotocol.com/rfds/session-usage), [end-turn usage](https://agentclientprotocol.com/rfds/end-turn-token-usage).

**Summary:** `usage_update` reports required `used` and `size` values plus optional cumulative cost and explicit currency. Sending this update is optional. The size must be meaningful and non-null. Cached tokens still occupy context. The document suggests display bands below 75%, 75–90%, 90–95% and above 95%. Those are recommended client warnings, not mandatory compaction triggers. The separate turn-accounting draft explicitly leaves token categories and per-turn versus cumulative semantics unresolved.

**Report attribution:** SC-21–SC-25. Session-level reporting and warning bands are supported. Interpreting the bands as an automatic DMW governor is an additional proposal. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

### LIT-123 · ACP v2 session proposals, supplementary

**Citation:** @benbrandt; Agent Client Protocol contributors. *v2 Session Resume Replay* and *v2 Required Session Methods*. ACP v2 RFDs, listed under **Active**, rather than Completed; replay revision 2026-10-13. **URLs:** [resume replay](https://agentclientprotocol.com/rfds/v2/session-resume-replay), [required methods](https://agentclientprotocol.com/rfds/v2/required-session-methods).

**Summary:** These v2 proposals merge load into resume. Omitting `replayFrom`, or setting it to null, means no replay. `{type: "start"}` requests retained history. Unsupported cursors must fail rather than silently resume differently. The proposed v2 session capability implies a baseline lifecycle instead of separate v1 markers. This is useful migration evidence, but its Active status must remain visible. A v1 client must not assume v2's surface.

**Report attribution:** Supplement S-01. The report gives the v1 distinction without this newer version boundary. It does not explicitly claim v2 semantics. **Identity:** verified. **Support:** yes for this bounded update. **Checked:** 2026-10-19.

### LIT-124 · ACP compaction lifecycle, supplementary

**Citation:** @benbrandt; Agent Client Protocol contributors. *Session Compaction*. ACP RFD, **Completed** when checked; stabilization preparation dated 2026-10-06, metadata clarification 2026-10-13. **URL:** [compaction RFD](https://agentclientprotocol.com/rfds/session-compaction).

**Summary:** The completed document defines ID-addressed `compaction_update` and `compaction_summary_chunk` events. A client can correlate progress and an optional displayable summary. In v1, the client advertises `clientCapabilities.session.compaction`; v2 needs no added capability. Summary patches can replace or clear prior content. The summary is explicitly not the agent's complete replacement history. It can omit role-bearing items, hidden instructions or encrypted state. A lifecycle event and `usage_update` report different facts.

**Report attribution:** Supplement S-02. The report discusses provider hooks and a DMW capsule but omits this common lifecycle signal. It is not evidence that ACP can export a portable complete context. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

### LIT-125 · Claude Code lifecycle and context management

**Citation:** Anthropic. *How Claude Code works*. Claude Code documentation, undated living document, retrieved 2026-10-19. **URL:** [official guide](https://code.claude.com/docs/en/how-claude-code-works).

**Summary:** Continue and resume append under the original session ID. Forking copies conversation history to a new ID. Automatic context management clears older tool outputs before summarizing. The guide warns that detailed early instructions can be lost and recommends persistent rules in `CLAUDE.md`. Focused `/compact` instructions can influence retention. MCP tool definitions are deferred by default. The same guide explains that changing workspace files does not automatically change the conversation's historical account.

**Report attribution:** SC-02–SC-04 and SC-38. These support replaceable session state and caution about summary loss. They do not establish lossless reconstruction or DMW performance. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

### LIT-126 · Claude Code compaction hooks

**Citation:** Anthropic. *Hooks reference*, sections PreCompact and PostCompact. Claude Code documentation, undated living document, retrieved 2026-10-19. **URL:** [hook reference](https://code.claude.com/docs/en/hooks#precompact).

**Summary:** PreCompact receives the trigger and custom instructions and can block compaction. Blocking after a context-limit failure can surface that failure. PostCompact receives `compact_summary` and can perform follow-up work, but has no decision control over the completed compaction. A hook can therefore provide observability and a retained text projection. The source offers no guarantee that this summary is complete, portable between models, or sufficient to reconstruct hidden runtime state.

**Report attribution:** SC-05. Capturing a summary and validating selected DMW invariants are application proposals; the hook fields themselves are documented. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

### LIT-127 · Claude Agent SDK sessions, supplementary detail

**Citation:** Anthropic. *Work with sessions*. Claude Agent SDK documentation, undated living document, retrieved 2026-10-19. **URL:** [sessions guide](https://code.claude.com/docs/en/agent-sdk/sessions) (opened through the older platform URL, which redirects here).

**Summary:** SDK transcripts persist conversation history on disk by default. Continue selects the most recent session in a directory; explicit resume selects an ID. Fork copies history without changing the original. Sessions preserve conversation, not filesystem state. Across hosts, the guide offers transcript transfer or reconstructing application state in a fresh prompt, describing the latter as often more robust. These are harness facilities, not a cross-provider export format.

**Report attribution:** Supplement S-03 and bounded corroboration for SC-02/SC-26. For DMW, an explicit app-to-native ID mapping is safer than choosing whichever directory session is most recent. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

### LIT-128 · Codex App Server lifecycle

**Citation:** OpenAI. *Codex App Server*. Official developer documentation, undated living document, retrieved 2026-10-19. **URL:** [official App Server documentation](https://learn.chatgpt.com/docs/app-server) (the developer-site URL redirects here).

**Summary:** The interface exposes thread start, resume, fork and compaction. Persistent histories can be paginated. Fork can copy through a completed `lastTurnId`, inclusive; an in-progress boundary is rejected. Manual compaction acknowledges immediately and reports completion through later lifecycle events. Native Codex thread identity and its live session-tree root are distinct fields. These documented methods establish real lifecycle support without proving the report's exact Rust enumeration.

**Report attribution:** SC-07–SC-08 and corroboration of the general Codex paragraph. Completed-turn native forks do not equal arbitrary DMW-entry forks. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

### LIT-129 · Codex source and reconstruction tests

**Citation:** OpenAI and Codex contributors. *Codex*, source cluster at commit `eb354a928b347856055b29fb55ecd740addf8f77`, upstream commit time 2026-10-19 10:22:38 UTC. Publisher: official GitHub repository. **URLs:** [slash commands](https://raw.githubusercontent.com/openai/codex/eb354a928b347856055b29fb55ecd740addf8f77/codex-rs/tui/src/slash_command.rs), [rollout reconstruction](https://raw.githubusercontent.com/openai/codex/eb354a928b347856055b29fb55ecd740addf8f77/codex-rs/core/src/session/rollout_reconstruction.rs), [resume/fork tests](https://raw.githubusercontent.com/openai/codex/eb354a928b347856055b29fb55ecd740addf8f77/codex-rs/core/tests/suite/compact_resume_fork.rs).

**Summary:** The command descriptions match resume, fork and compact. `RolloutReconstruction` explicitly bundles model history with resume/fork hydration metadata. Tests cover compaction followed by resume and fork, including a second compaction. This verifies implementation mechanisms and intended regression coverage at one public revision. The audit read those tests; it did not execute them or infer correctness for every native session.

**Report attribution:** SC-07–SC-08. This independently resolves the substantive slash-command and reconstruction references, without claiming the report's opaque file markers identify this commit. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

### LIT-130 · OpenCode agents, compaction settings and disk storage

**Citation:** OpenCode documentation contributors. *Agents*, *Config* and *Troubleshooting*. Official OpenCode documentation cluster, undated living pages, retrieved 2026-10-19. **URLs:** [agents](https://opencode.ai/docs/agents/), [config](https://opencode.ai/docs/config/), [storage](https://opencode.ai/docs/troubleshooting/#storage).

**Summary:** The agent guide describes hidden compaction and summary agents and navigable child sessions. Configuration exposes automatic compaction, tool-output pruning and a reserved token buffer. Storage documentation places session/message state in local application data with project-specific storage. The current config page describes pruning as disabled by default; the report only names the option, so it does not contradict that default. These pages describe local persistence, not a shared canonical history service.

**Report attribution:** SC-09, SC-11 and SC-13. Local storage being a disposable accelerator for DMW is an architectural inference, not an upstream requirement. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

### LIT-131 · OpenCode fork and ACP implementation

**Citation:** OpenCode contributors, anomalyco/opencode. Source cluster at commit `ba06ff9e0bf2dcefbbbc3a1d6094f3572d77c84e`, 2026-10-19 03:59:45 UTC, branch `dev`. **URLs:** [TUI session commands](https://raw.githubusercontent.com/anomalyco/opencode/ba06ff9e0bf2dcefbbbc3a1d6094f3572d77c84e/packages/tui/src/routes/session/index.tsx), [ACP service](https://raw.githubusercontent.com/anomalyco/opencode/ba06ff9e0bf2dcefbbbc3a1d6094f3572d77c84e/packages/cli/src/acp/service.ts), [request registration](https://raw.githubusercontent.com/anomalyco/opencode/ba06ff9e0bf2dcefbbbc3a1d6094f3572d77c84e/packages/cli/src/acp/agent.ts).

**Summary:** The TUI registers a fork command. The ACP service handles new, load, resume and fork, parses supplied MCP configuration, and attaches it to the session. Load invokes history replay; resume does not. Fork creates a new native session and returns its ID. The code reports protocol version 1 with optional session capabilities. Its support for draft forking is implementation evidence, not proof that all ACP agents implement a stable fork contract.

**Report attribution:** SC-10 and SC-12. The source layout has changed from the report's unidentified snapshot. Relevant behavior is independently verified. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

### LIT-132 · T3 Code ACP client, runtime and Antigravity preference

**Citation:** T3 Code contributors, pingdotgg/t3code. Source cluster at commit `1451e7cb23034d29774338608368a15d8845df36`, 2026-10-19 06:03:58 UTC. **URLs:** [effect-acp client](https://raw.githubusercontent.com/pingdotgg/t3code/1451e7cb23034d29774338608368a15d8845df36/packages/effect-acp/src/client.ts), [Antigravity adapter](https://raw.githubusercontent.com/pingdotgg/t3code/1451e7cb23034d29774338608368a15d8845df36/apps/server/src/orchestration-v2/Adapters/AntigravityAdapterV2.ts), [ACP runtime](https://raw.githubusercontent.com/pingdotgg/t3code/1451e7cb23034d29774338608368a15d8845df36/packages/provider-acp/src/server/AcpSessionRuntime.ts), [provider switching design](https://raw.githubusercontent.com/pingdotgg/t3code/1451e7cb23034d29774338608368a15d8845df36/docs/orchestration-v2/provider-switching-and-context.md).

**Summary:** The client exposes resume and fork. The Antigravity adapter sets `preferResumeSession: true` with a comment about avoiding tool-history replay. The runtime distinguishes restore methods and capability support. The client also translates load compatibility calls into v2 resume with replay. The switching document recommends reusing a prior provider thread plus a delta, with full-summary fallback for failure or incompatibility. That document is design advice, while the adapter flag is executable source.

**Report attribution:** SC-14–SC-16. Avoiding replay means avoiding historical event delivery, not re-executing historical tool calls. No DMW latency result follows from the flag. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

### LIT-133 · T3 Code Claude fork and rollback tests

**Citation:** T3 Code contributors, pingdotgg/t3code. *ClaudeAdapterV2.test.ts*, same commit and date as LIT-132. **URL:** [upstream tests](https://raw.githubusercontent.com/pingdotgg/t3code/1451e7cb23034d29774338608368a15d8845df36/apps/server/src/orchestration-v2/Adapters/ClaudeAdapterV2.test.ts).

**Summary:** The file includes a test for forking at an assistant cursor and resuming the child. Other cases check rollback boundaries and ensure a subagent message is not mistaken for the main conversation's resume cursor. One assertion explicitly requires `resumeSessionAt` to be absent when the whole transcript should be resumed. This supports careful native cursor mapping. It does not recover the report's precise earlier test or establish that every desired DMW boundary has a native cursor.

**Report attribution:** SC-17, which groups the claim about explicit Claude `resumeSessionAt`/`forkSession` tests. The broader test claim is corroborated; the exact cited snapshot and implied equivalence of boundary semantics remain unproven. **Identity:** verified independently. **Support:** partly. **Checked:** 2026-10-19.

### LIT-134 · Anthropic prompt caching

**Citation:** Anthropic. *Prompt caching*. Claude Platform documentation, undated living document, retrieved 2026-10-19. **URL:** [official guide](https://platform.claude.com/docs/en/build-with-claude/prompt-caching).

**Summary:** Caching follows the tools/system/messages prefix. Automatic caching requires a request setting; explicit block breakpoints are also available. The documented limit is four breakpoints with a 20-block lookup window. Five-minute entries refresh on reuse; one-hour entries cost more to write. Changed tools invalidate downstream prefixes. Usage distinguishes ordinary input, cache creation and reads. The checked Sonnet 5.5 row lists $2, $2.50, $4 and $0.10 per million tokens for ordinary input, five-minute writes, one-hour writes and reads respectively. These are dated facts, not universal model constants.

**Report attribution:** SC-27–SC-30 and rate assumptions in SC-40–SC-41. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

### LIT-135 · OpenAI prompt caching and deployment guidance

**Citation:** OpenAI. *Prompt caching* and *API deployment checklist*. Official API documentation cluster, undated living documents, retrieved 2026-10-19. **URLs:** [cache guide](https://developers.openai.com/api/docs/guides/prompt-caching), [deployment checklist](https://developers.openai.com/api/docs/guides/deployment-checklist).

**Summary:** The cache guide documents exact prefix matching, machine-local availability, GPT-5.6-and-later explicit breakpoints, a default minimum 30-minute lifetime, prewarming, and separate cached/read and write usage. Earlier families have different retention settings. It recommends stable tools with request-level call restrictions. The deployment checklist separately advises stable content first, appended history, unchanged tool schemas, and model-specific cache controls. A session ID alone establishes neither cache identity nor a cache hit. These controls are API- and model-dependent.

**Report attribution:** SC-27 and SC-31–SC-33. Prefix changes can reduce reuse; they do not prove every compaction increases total cost. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

### LIT-136 · OpenAI compaction, conversation state and persistence

**Citation:** OpenAI. *Compaction*, *Conversation state* and *Data controls in the OpenAI platform*. Official API documentation cluster, undated living documents, retrieved 2026-10-19. **URLs:** [compaction](https://developers.openai.com/api/docs/guides/compaction), [conversation state](https://developers.openai.com/api/docs/guides/conversation-state), [data controls](https://developers.openai.com/api/docs/guides/your-data).

**Summary:** Responses supports threshold-driven and standalone compaction. Returned compacted windows can contain retained items plus an opaque encrypted item; standalone output should be passed on intact. This is not an inspectable portable DMW summary. Provider-managed continuation reduces client resending, but prior input in a response chain remains billed. Responses application state, Conversations persistence and prompt-cache retention have different rules. The checked controls page describes default stored Responses state of at least 30 days, Conversations until deletion, and a separate maximum 24-hour GPU-local cache retention. A minimum cache TTL is not that maximum retention period.

**Report attribution:** Supplement S-04 and clarification of SC-26/SC-39. The report's layer separation is supported. Treating all three lifetimes as one would be wrong. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

### LIT-137 · OpenAI Agents SDK state, supplementary

**Citation:** OpenAI. *Results and state*. Agents SDK guide, official API documentation, undated living document, retrieved 2026-10-19. **URL:** [official SDK guide](https://developers.openai.com/api/docs/guides/agents/results).

**Summary:** The guide distinguishes application-owned history, SDK session persistence, provider-managed response chaining and serialized interrupted-run state. It advises keeping the chosen continuation mode consistent. An interrupted run with pending approvals is not a completed answer. This supplies a useful vocabulary for DMW: a native session transcript, a provider continuation ID and a suspended workflow are different forms of state. The guide does not prescribe DMW's storage authority or prove a capsule format sufficient.

**Report attribution:** Supplement S-05, related to the distinction in SC-26. This source was added for SDK comparison, rather than presented as an original report citation. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

### LIT-138 · Gemini Developer API caching

**Citation:** Google. *Context caching*. Google AI for Developers, page updated 2026-10-13 UTC. **URL:** [Gemini API guide](https://ai.google.dev/gemini-api/docs/caching).

**Summary:** Implicit caching is enabled by default on Gemini 2.5 and newer models and works in stateful and stateless modes. The page recommends large shared prefixes and nearby requests. It documents `usage.total_cached_tokens` for the current SDK surface and a model-specific minimum table: 2,048 for the listed 2.5 models and 4,096 for the listed newer models. It promises no specific implicit TTL here. The Interactions API and Gemini 4 Argon onward do not support explicit cache objects; supported older models use generateContent for that facility.

**Report attribution:** SC-34. Its field name is correct for the documented current SDK, not a universal Gemini raw-response field. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

### LIT-139 · Google Cloud caching

**Citation:** Google Cloud. *Context caching overview*. Gemini Enterprise Agent Platform documentation, updated 2026-10-15 UTC. **URL:** [current overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/context-cache/context-cache-overview) (the Vertex AI URL redirects here).

**Summary:** The page documents implicit caching, explicit caches and `cachedContentTokenCount`. Implicit hits receive a 90% input discount. Implicit storage has memory and durable tiers; prefixes expire within 24 hours and often earlier. This upper bound is distinct from explicitly configured cache expiration. Platform/model availability and minimum sizes differ from the Developer API page. The documentation supports measuring caching benefits, not assuming the discount applies to every token or to every Google API surface.

**Report attribution:** SC-35 and the tariff assumption in SC-42. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

### LIT-140 · Lost in the Middle

**Citation:** Nelson F. Liu, Kevin Lin, John Hewitt, Ashwin Paranjape, Michele Bevilacqua, Fabio Petroni and Percy Liang. 2024. *Lost in the Middle: How Language Models Use Long Contexts*. Transactions of the Association for Computational Linguistics 12:157–173. DOI: `10.1162/tacl_a_00638`. **URLs:** [publisher record](https://aclanthology.org/2024.tacl-1.9/), [full paper](https://aclanthology.org/2024.tacl-1.9.pdf).

**Summary:** Controlled multi-document question answering and key-value retrieval experiments vary the position of relevant evidence. Tested models often perform worse when evidence lies in the middle. The paper studies specific older models, including GPT-3.5, Claude 1.3 and subsets with GPT-4. It challenges the assumption that a longer supplied context automatically improves information use. It does not test DMW, current models, ontology provenance, or the report's state-capsule design.

**Report attribution:** SC-36. The paper supports the bounded historical finding. Extending it to guaranteed superiority of a 2026 DMW hybrid rebuild is untested. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19. DOI navigation failed in the web tool; the publisher record and full paper were readable.

### LIT-141 · LongLLMLingua

**Citation:** Huiqiang Jiang, Qianhui Wu, Xufang Luo, Dongsheng Li, Chin-Yew Lin, Yuqing Yang and Lili Qiu. 2024. *LongLLMLingua: Accelerating and Enhancing LLMs in Long Context Scenarios via Prompt Compression*. Proceedings of ACL 2024, Volume 1: Long Papers, pp. 1658–1677. Association for Computational Linguistics. DOI: `10.18653/v1/2024.acl-long.91`. Preprint `2310.06839`, v1 2023-10-10; v2 2024-08-12. **URLs:** [publisher record](https://aclanthology.org/2024.acl-long.91/), [full paper](https://aclanthology.org/2024.acl-long.91.pdf), [versioned preprint](https://arxiv.org/html/2310.06839v2).

**Summary:** The method uses question-aware selection, compression and reordering. The published abstract reports 1.4–2.6× end-to-end acceleration for roughly 10k-token prompts compressed 2–6×. Latency experiments include compression time and use a V100-32G. These are task- and hardware-specific results. Selective prompt compression is different from repeatedly generating free conversation summaries. The paper supplies no invariant that every constraint, permission or source reference survives compression.

**Report attribution:** SC-37. The cited numeric range is genuine. It motivates evaluation, not DMW savings forecasts or summary correctness. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19. DOI navigation failed in the web tool; publisher PDF and preprint were readable.

### LIT-142 · Unresolved original Codex startup-source enumeration

**Citation:** Report-attributed OpenAI Codex source, described as one enumeration with `Startup`, `Resume`, `Clear`, `Compact` and `Fork`. Original filename, author list, version and publication date are missing. Publisher is asserted to be the OpenAI Codex repository. **Working exact source URL:** not established. Related verified repository evidence is LIT-129; it is not substituted for this identity.

**Summary:** The report gives an opaque file citation and line range, without a recoverable path or revision. The checked current `tui/src/session_start.rs` defines a different `SessionStartAction` with resume/fork variants. The inspected TUI commands verify the user actions, and rollout reconstruction verifies resume/fork hydration. Neither proves the report's exact five-member enumeration. It may refer to another file or older revision. Absence from these checks is not evidence of fabrication.

**Report attribution:** SC-06 only. **Identity:** not verified. **Support:** not verifiable. **Checked:** 2026-10-19. See failed paths and invention flags below.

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

## Report conclusions and DMW comparison notes

The English report summary is: keep DMW's append-only log authoritative; reuse compatible native sessions; restore them without unnecessary replay; rebuild from canonical evidence on a miss or incompatible fork; keep stable prompt content unchanged; compact occasionally using a versioned state aid plus exact references; measure actual cache usage and cost. Its most useful additions are observability, explicit compatibility tracking and bounded portable context. Its weakest parts are untested savings targets and treating native boundaries or display summaries as stronger guarantees than the sources provide.

The following are suggestions for Johannes and the component owners. They are not decisions. ADR-0007 is accepted in the checkout. ADR-0008 and ADR-0015–0018 are labelled proposed. The older Thread/connector text and proposed processes text differ; neither is silently treated as a verified implementation.

- **REC-SESSION-LOG-01 — agrees with the design.** [ADR-0007](../../adr/0007-thread-log-and-agent-sessions.md) and [T-5](../../components/threads.md#t-5--agent-sessions-are-caches-the-log-is-the-truth) already make sessions caches. **Suggestion:** retain that authority and frozen-input provenance across all native restore and compaction paths; no new storage authority is needed. Evidence: LIT-120, 127–129, 136–137.
- **REC-SESSION-RESUME-01 — design differs (how).** [P-15 E-2](../../components/processes.md#p-15--local-first-lazy-and-memoised) names `session/load`; the report prefers no-replay resume. **Suggestion:** consider capability-gated v1 resume first, load when supported and needed, then canonical fresh reconstruction, while preserving [T-11](../../components/threads.md#t-11--resume-never-repeats-paid-calls-fr-wf-6). Evidence: LIT-120, 132. Resuming context must never authorize repeating an uncertain paid call.
- **REC-SESSION-RESUME-02 — new idea not yet covered.** [CAP-1/CAP-5](../../components/capabilities.md) currently name load, not the full restore/version contract. **Suggestion:** record negotiated protocol version and observed resume/fork/replay facts with source and date; keep v2 proposals separate from v1 support. Evidence: LIT-120–124. This follows Johannes's rejection of hardcoded provider facts.
- **REC-SESSION-COMPAT-01 — new idea not yet covered.** [T-5](../../components/threads.md#t-5--agent-sessions-are-caches-the-log-is-the-truth) checks route/profile/skill servers; [P-15](../../components/processes.md#p-15--local-first-lazy-and-memoised) adds skills, bindings and seen-through entries. **Suggestion:** evaluate a connector-local compatibility record including canonical coverage, instructions/tools/skills digests, harness version and workspace identity; do not record private absolute paths on the server. The report's key remains a proposal, not a proven complete key.
- **REC-SESSION-FORK-01 — agrees with the design.** [T-10](../../components/threads.md#t-10--forks) creates a canonical fork and a fresh first session. **Suggestion:** keep that portable fallback; native forks may accelerate only boundaries with a verified mapping to the requested DMW entry. Evidence: LIT-121, 128, 131, 133. No native fork is required for correctness.
- **REC-SESSION-DELTA-01 — agrees with the design.** [P-15 E-3](../../components/processes.md#p-15--local-first-lazy-and-memoised) already records `seen_through_entry` and renders deterministic deltas. **Suggestion:** advance coverage only after the corresponding accepted result, and validate it against the selected ancestor path before reuse. This preserves factual provenance and avoids treating sibling activity as changes to the parent. Evidence: LIT-132; coverage correctness is a DMW invariant to test.
- **REC-SESSION-PREFIX-01 — agrees with the design.** [P-15 E-4](../../components/processes.md#p-15--local-first-lazy-and-memoised) already places stable context first. **Suggestion:** extend deterministic rendering checks to tool ordering, schema versions and volatile suffix placement, with model/API-specific cache controls represented as route facts. Evidence: LIT-134–135, 138. Do not hardcode the checked tariffs or model minimums.
- **REC-SESSION-TOOLS-01 — agrees with the design.** [MCP tools/list](../../components/mcp-endpoint.md#transport) already lists a session-wide union while calls enforce per-turn allowances; [P-10](../../components/processes.md#p-10--how-skills-reach-the-agent-a-synced-folder-and-dmws-mcp) fixes skills for a session. **Suggestion:** preserve these stable definitions and enforce current permissions at call time; use supported deferred loading or call restrictions where available. Evidence: LIT-125, 135. Cache reuse never grants permission.
- **REC-SESSION-CAPSULE-01 — new idea not yet covered.** [T-4/T-5](../../components/threads.md#t-4--turns-and-frozen-input) records compaction versions but uses full/recent deterministic preambles. **Suggestion:** trial a separately versioned, bounded capsule plus exact constraints, source-entry ranges and an uncompressed recent tail, with retained original history. Its creation can run locally; the canonical log records the chosen artifact and inputs. Evidence: LIT-125, 140–141 motivates testing, not sufficiency.
- **REC-SESSION-EXACT-01 — agrees with the design.** [content D-2](../../components/content.md#d-2--what-a-reference-names), [ADR-0008](../../adr/0008-steps-and-workflows-as-pinned-definitions.md) and [ADR-0018](../../adr/0018-curated-artifacts-and-local-derived-data.md) already pin versions. **Suggestion:** carry exact constraints, permission decisions, IRIs, numeric values, artifact versions and failure reproductions by structured reference or verbatim excerpt, and test their survival separately from summary fluency.
- **REC-SESSION-RETRIEVE-01 — agrees with the design.** [T-13](../../components/threads.md#t-13--search-and-references-fr-thread-8) and [MCP tools](../../components/mcp-endpoint.md#tools) already support Thread search and nearby entry reads. **Suggestion:** reuse those bounded reads and versioned artifact/ontology reads for context recovery; add a new tool only for a demonstrated gap. [P-11](../../components/processes.md#p-11--the-ontology-lookup-skill-replaces-haiu-in-the-mvp) already bounds ontology lookup. Avoid a second unbounded history channel.
- **REC-SESSION-COMPACT-01 — design differs (how).** [CN-5](../../components/connector.md#cn-5--running-a-turn-through-acp-the-subscription-route) records a compaction signal but does not describe complete ID/chunk patch handling. **Suggestion:** consider the completed ACP lifecycle contract and preserve optional display summaries as observations; never mistake them for exact replacement model history. Evidence: LIT-124, 126, 136. Native automatic compaction may occur between DMW-selected epochs.
- **REC-SESSION-COMPACT-02 — new idea not yet covered.** The report recommends stable compaction epochs. **Suggestion:** compare total token cost and quality before choosing an epoch policy; a reduced context can save money despite a cache miss. [T-4](../../components/threads.md#t-4--turns-and-frozen-input) can record the selected method/version. Evidence: LIT-135–136; SC-47 remains conditional.
- **REC-SESSION-USAGE-01 — agrees with the design.** [T-12](../../components/threads.md#t-12--usage-fr-conn-7) records per-exchange usage and nulls for unknowns. **Suggestion:** retain provider-specific raw categories alongside normalized cache reads/writes, actual versus estimated costs, source, currency and a dated pricing reference; avoid double-counting cached input. Evidence: LIT-122, 134–139. Cumulative cost differences are reliable only across compatible observations with no reset or shared-session ambiguity.
- **REC-SESSION-LATENCY-01 — new idea not yet covered.** The report separates startup, restore, rebuild, prompt building, TTFT, generation and tool time. **Suggestion:** add only timings needed to locate measured bottlenecks, plus restore action, compaction count and local cache hits; do not infer TTFT from total duration. [CN-5/CN-6](../../components/connector.md#cn-5--running-a-turn-through-acp-the-subscription-route) own the relevant route boundaries.
- **REC-SESSION-BUDGET-01 — new idea not yet covered.** [T-12/Q-50](../../components/threads.md#t-12--usage-fr-conn-7) leaves budgets open. **Suggestion:** present configurable money/context/turn/operation limits and possible parent/branch reservations to Johannes as a separate decision; keep warning percentages as configurable advice rather than automatic routing or forced compaction. Evidence: LIT-122; the report's reservation policy is untested. Unknown cost cannot honestly enforce a strict monetary ceiling.
- **REC-SESSION-CACHE-01 — agrees with the design.** [P-15 E-7/E-8](../../components/processes.md#p-15--local-first-lazy-and-memoised), [ADR-0015](../../adr/0015-tools-run-on-the-hosts-connector.md) and [ADR-0018](../../adr/0018-curated-artifacts-and-local-derived-data.md) already favor bounded local caches and lazy batched fetches. **Suggestion:** reuse these caches, verify immutable identities, and distinguish availability of curated sources from rebuildability of derived bytes. A manifest alone does not make unavailable bytes cheap or identical to rebuild.
- **REC-SESSION-EMBED-01 — design differs (how).** [vector-search V-4](../../components/vector-search.md#v-4--embedding-runs-through-the-connectors-routes) foregrounds API embedding routes, while [Johannes's Q-80 answer](../../sources/johannes-intent-2026-10-20.md#answers-to-q-80-condensing-the-v1-workflow-and-q-81-same-day-verbatim) asks to reuse the prior embedding flow. **Suggestion:** keep the v1 sentence-transformers flow and existing embeddings first; session-efficiency research is no reason to replace them or introduce a new retrieval stack. This is an intent comparison, not a new literature claim.
- **REC-SESSION-EVAL-01 — new idea not yet covered.** No supplied DMW measurements substantiate the savings targets. **Suggestion:** compare deterministic replay/recent history with the optional capsule on fictional or sanitized tasks, checking exact constraint/reference retention, output quality, cold recovery, actual cost and latency before setting targets. Include restart, lost session, old-entry fork, model/tool change and unavailable-artifact cases. Evidence: LIT-140–141 supports bounded evaluation only.
- **REC-SESSION-DECISION-01 — agrees with the design.** [ADR-0007](../../adr/0007-thread-log-and-agent-sessions.md), [Johannes intent](../../sources/johannes-intent-2026-10-20.md) and the proposed ADRs separate accepted decisions from advice. **Suggestion:** let the owners review the narrow resume/capsule/metrics proposals; preserve all original reports and make no automatic specification changes from this audit.
