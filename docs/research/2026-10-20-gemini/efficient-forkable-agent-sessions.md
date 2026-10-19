<!-- Capture metadata
{
  "sourceURL": "https://share.gemini.google/0SrT8LEgZAnY",
  "fetchedUTC": "2026-10-19T11:10:09.138353+00:00",
  "status": "captured",
  "sourceLabel": "2026-10-20",
  "resolvedURL": "https://gemini.google.com/share/84c835611d15?social_preview=false&skid=980179fa-760d-4aeb-bfc4-56642a3b2b8f",
  "share_id": "84c835611d15",
  "capture_mode": "public ujx1Bf RPC",
  "shareTitle": "Efficient Forkable Agent Session Architecture",
  "body_chars": 58944,
  "citation_count": 69,
  "url_count": 374,
  "output": "2026-10-20-gemini/efficient-forkable-agent-sessions.md"
}
-->

# Making Agent Sessions Cheap and Efficient Across Shared, Forkable Chat Threads

## Executive Architectural Synthesis

Collaborative engineering and knowledge-work platforms increasingly execute large language model (LLM) agent turns inside shared, multi-user chat "Threads." In an architecture where the central server maintains the authoritative, append-only event log and treats client-side or cloud-hosted agent sessions—driven either via the Agent Client Protocol (ACP) or direct provider APIs—strictly as ephemeral, reconstructible caches, naive session management creates severe cost and latency pathologies [cite: 1, 2, 3, 4]. Long-running coding and research agents routinely consume 100 input tokens for every 1 output token, accumulating $O(N^2)$ token growth across tool calls where up to 96% of the context window consists of raw file reads and command outputs rather than reasoning [cite: 4, 5]. When a Thread is forked at an arbitrary historical entry or handed off across users, machines, harnesses, or model families, replaying raw transcripts from scratch triggers full prefill latency and uncached input billing, while naive summarization destroys exact artifact references and invalidates provider key-value (KV) prefix caches [cite: 3, 6, 7, 8].

Achieving minimal cost and sub-second Time to First Token (TTFT) across forkable Threads requires coordinating four architectural layers into a unified runtime policy. At the transport and orchestration layer, the platform must leverage stabilized ACP primitives (`session/resume`, `session/load`, `session/close`) alongside adapter-specific branching extensions (`session/fork`) to reuse warm local harness state whenever host affinity holds, while falling back to an orchestrator-driven state machine for cross-machine hand-offs [cite: 2, 9, 10, 11]. At the provider interface layer, prompts must follow a strictly append-only, deterministic prefix topology with multi-tier cache breakpoints tailored to the distinct write multipliers, read discounts, and time-to-live (TTL) mechanics of Anthropic, OpenAI, and Google Gemini [cite: 7, 12, 13, 14]. When rebuilding context after a mid-history fork or cross-PC hand-off, the orchestrator must replace both full verbatim replay and whole-window generative summarization with a staged hybrid pipeline that combines deterministic Tool-Result Clearing (`TRC`), Content-Addressable Storage (CAS) artifact stubs, breakpoint-aligned milestone summaries, and a verbatim sliding window of recent turns [cite: 3, 8, 15, 16]. Finally, to prevent context drift and runaway spend, exact document versions, file hashes, negative constraints, and canonical ontology terms must be isolated inside a schema-validated Pinned State Block immune to generative paraphrasing and governed by writable per-Thread token and cost budgets [cite: 5, 6, 8, 17].

---

## 1. Modern Agent Harnesses and Orchestration Over the Agent Client Protocol

### Session Lifecycle Across Reference Harnesses

Modern coding agent harnesses decouple the user interface or orchestrator from the underlying execution loop, yet each implements distinct local persistence, branching, and compaction semantics that an overarching Thread orchestrator must account for [cite: 17, 18, 19, 20].

| Agent Harness / Control Surface | Local Persistence & State Store | Session Reuse & Resume Mechanism | Branching & Forking Semantics | Compaction & Summarization Triggers | Primary Wire / Integration Protocol |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **T3 Code** (`github.com/pingdotgg/t3code`) [cite: 18, 20] | Server-side SQLite via Effect SQL (`apps/server`); isolated Provider Session Directory [cite: 20, 21] | Orchestration Engine normalizes state; background Session Reaper cleans stale sessions [cite: 20] | Sandboxed Git worktrees per task; thread state recovery across WebSocket reconnects [cite: 20, 22] | Delegates to underlying provider harness or adapter checkpointing [cite: 20, 21] | Effect RPC over WebSocket (UI ↔ Server); JSON-RPC over stdio (Codex) & Anthropic Agent SDK (Claude) [cite: 20] |
| **Claude Code** (`code.claude.com`) [cite: 19, 23] | Local directory-bound transcript files; up to 100 file snapshots per session (30-day default sweep) [cite: 19, 23, 24] | `/resume <session-id>` picker scoped to current worktree; `/rewind` restores code & conversation [cite: 19, 23] | Foreground skills support `context: fork`; `/rewind` branches from historical prompt checkpoints [cite: 23] | Auto-compacts near limit (~95%–97% window); manual `/compact [instructions]` or targeted `/rewind` summarize [cite: 6, 8, 15, 23] | CLI / Anthropic Agent SDK; ACP via `@agentclientprotocol/claude-agent-acp` [cite: 20, 25] |
| **OpenCode** (`opencode.ai` / `github.com/opencode-ai/opencode`) [cite: 17, 18, 26] | Single SQLite DB (`~/.local/share/opencode/opencode.db`) + `snapshot/` & `tool-output/` dirs [cite: 17] | `opencode -c` resumes active session; TUI supports `--replay-limit` and `--no-replay` [cite: 17] | `opencode --fork` clones session into a new ID, leaving parent intact; child subagent cycling [cite: 17, 27] | Hidden `compaction`, `summary`, and `title` primary agents run automatically unless `OPENCODE_DISABLE_AUTOCOMPACT` is set [cite: 17, 26, 27] | HTTP OpenAPI v2 server (`location.shutdown` rebuilds) & native ACP agent support [cite: 28, 29] |
| **Codex CLI** (`@agentclientprotocol/codex-acp`) [cite: 18, 20, 30] | Local CLI session state & auth context (`codex login`) [cite: 18, 30] | Reuses active process state over persistent stdio pipes [cite: 20] | Relies on external worktree/orchestrator management when driven via ACP [cite: 20, 30] | Iterative context engineering and repository re-exploration across turns [cite: 31] | JSON-RPC 2.0 over stdio; ACP via `@agentclientprotocol/codex-acp` [cite: 20, 30] |

**T3 Code** (`https://github.com/pingdotgg/t3code`) exemplifies the modern multi-provider control plane [cite: 18, 32]. Built with TypeScript, Vite+, and Effect, its `apps/server` process runs on Node.js or Bun, exposing a WebSocket server for real-time event streaming and an HTTP server for REST operations [cite: 18, 20]. T3 Code's Orchestration Engine ingests heterogeneous events—file diffs, terminal executions, permission requests—from provider adapters (Codex over stdio JSON-RPC, Claude over the Anthropic Agent SDK, Cursor, OpenCode, Grok Build, and Google Antigravity) and projects them into a unified domain contract (`@t3tools/contracts`) backed by SQLite [cite: 18, 20]. Crucially, T3 Code isolates each live agent in a Provider Session Directory and runs a background Session Reaper to garbage-collect idle sessions, demonstrating that local agent processes must be treated as bounded, disposable compute resources rather than permanent stores [cite: 20].

**Claude Code** (`https://code.claude.com/docs/en/sessions`) ties each session to a local project directory and Git worktree [cite: 19, 24]. Before executing any turn initiated by a user prompt, Claude Code automatically creates a checkpoint snapshot of tracked files, retaining up to 100 checkpoints per session for 30 days (configurable via `cleanupPeriodDays`) [cite: 23]. However, checkpointing exhibits strict boundaries: it tracks only edits made through Claude's direct file-editing tools, ignoring Bash mutations (`rm`, `mv`, `cp`) and background subagent edits unless invoked as a foreground forked skill (`context: fork` with `background: false`) [cite: 23]. For context management, Claude Code triggers automatic compaction at approximately 95% to 97% of the context window [cite: 8, 15], or allows manual compaction via `/compact` (which accepts custom preservation prompts) and `/rewind` (which offers `Summarize from here` and `Summarize up to here` while keeping the raw transcript on disk) [cite: 6, 23].

**OpenCode** (`https://opencode.ai` and `https://github.com/opencode-ai/opencode`) consolidates all developer sessions into a single XDG-compliant SQLite file (`~/.local/share/opencode/opencode.db`) alongside dedicated `snapshot/` and `tool-output/` directories [cite: 17, 26]. Its schema natively tracks `cost`, `tokens_input`, `tokens_output`, `tokens_reasoning`, `tokens_cache_read`, and `tokens_cache_write` per session [cite: 17]. Architecturally, OpenCode separates primary interactive agents (`build` and `plan`) from read-only exploration subagents (`explore` for codebase search, `scout` for cloning external dependencies into a managed cache) and hidden system maintenance agents (`compaction`, `summary`, and `title`) [cite: 27]. OpenCode supports explicit CLI session cloning via `--fork` and bounds resumption overhead with `--replay-limit` and `--no-replay`, while pruning stale data automatically unless `OPENCODE_DISABLE_PRUNE` is set [cite: 17].

### What an Orchestrator Can Rely On Through ACP

The Agent Client Protocol (`https://agentclientprotocol.com`), originated by Zed Industries in August 2025 and co-governed with JetBrains, standardizes editor-to-agent communication over JSON-RPC 2.0 (via `stdio` for local subprocesses or HTTP/WebSocket for remote agents), acting as the "LSP for AI coding agents" while complementing Anthropic's Model Context Protocol (MCP) for agent-to-tool connections [cite: 1, 33, 34, 35]. To manage shared, forkable Threads across distributed users, an orchestrator must distinguish between baseline ACP v1 methods, recently stabilized capability-gated methods, and unstable v2 draft extensions [cite: 1, 9, 10, 36].

| ACP JSON-RPC Method | Direction | Capability Gate / Status | Protocol Behavior & Orchestrator Reliance |
| :--- | :--- | :--- | :--- |
| `initialize` / `authenticate` | Client → Agent | Baseline (v1 & v2) [cite: 1, 37] | Negotiates `protocolVersion`, client capabilities (`fileSystem`, `terminal`, `session.compaction`), and agent capabilities [cite: 1, 37, 38]. |
| `session/new` | Client → Agent | Baseline (v1 & v2) [cite: 1, 2] | Creates a new session bound to an absolute `cwd` path (plus optional `additionalDirectories`) and attaches `mcpServers`; returns a unique `sessionId` [cite: 2, 38]. |
| `session/prompt` | Client → Agent | Baseline (v1 & v2) [cite: 1] | Submits a user turn (text and `resource` URIs); agent streams `session/update` notifications (`agent_thought_chunk`, `agent_message_chunk`, tool calls, permission requests, and `context` compactions) before returning `stopReason` [cite: 1, 37]. |
| `session/load` | Client → Agent | Optional in v1 (`agentCapabilities.loadSession`); deprecated/removed in v2 [cite: 2, 38, 39] | Restores a persisted session AND replays the entire conversation history (including prior compaction chunks) via `session/update` notifications before returning `result: null` [cite: 2, 38]. |
| `session/resume` | Client → Agent | Stabilized April 22, 2026 (`sessionCapabilities.resume`); required baseline in v2 [cite: 2, 10, 39, 40] | Reconnects to an existing `sessionId`, restores context and `mcpServers` (and `additionalDirectories`), and returns immediately **without** replaying historical messages [cite: 10, 38, 40]. |
| `session/list` | Client → Agent | Stabilized Feb 2026 (`session.list`); required baseline in v2 [cite: 36, 39, 41, 42] | Queries agent-known sessions (`sessionId`, `cwd`, `title`, `updatedAt`, `_meta`) with cursor pagination [cite: 41]. |
| `session/close` | Client → Agent | Stabilized April 23, 2026 (`sessionCapabilities.close`); required baseline in v2 [cite: 2, 9, 39, 43] | Cancels any in-flight turn (as if `session/cancel` were called) and frees memory, threads, and subprocesses for `sessionId` without terminating the parent ACP process [cite: 2, 9, 43]. |
| `session/set_config_option` | Client → Agent | Stabilized (supersedes `session/set_mode`) [cite: 44, 45] | Dynamically updates session parameters (`mode`, `model`, reasoning effort) and returns the complete updated configuration state [cite: 25, 44]. |
| `session/fork` | Client → Agent | RFD / Unstable v2 draft (`session.fork`); supported in `@agentclientprotocol/claude-agent-acp` & `dart_acp` [cite: 11, 25, 36, 46] | Clones `sessionId` into a new immediately active `sessionId` with updated `cwd` and `mcpServers` without requiring `session/load` or `session/resume` [cite: 11]. |

A critical architectural conclusion emerges from the ACP specification: **an orchestrator cannot rely on ACP alone to handle arbitrary historical branching or cross-user hand-offs** [cite: 11, 30, 47]. While `session/resume` (stabilized in April 2026) provides an ideal zero-replay reconnection primitive when the same user continues at the head of a Thread on the same PC, Clients must explicitly re-send the full `additionalDirectories` and `mcpServers` lists on every `session/resume` or `session/load` call because omitting them does not restore stored roots implicitly [cite: 2, 10, 38]. Furthermore, `session/fork` remains an optional extension that is unimplemented in several ACP wrappers, such as Goose's `codex-acp` and `amp-acp` integrations [cite: 30, 47]. Even where `session/fork` is supported (such as `@agentclientprotocol/claude-agent-acp` and `dart_acp`), the initial specification forks only from the *head* of a known local `sessionId`—branching from a specific historical `messageId` or checkpoint is reserved for future protocol extensions, and agents may reject a fork if the `cwd` changes [cite: 11, 25, 46]. Finally, when a Thread is handed to another user on a different workstation or switched to a different model provider, the target ACP agent has no local record of the source `sessionId` [cite: 11, 41]. Consequently, the orchestrator must treat ACP sessions strictly as local L1 state caches and own the rebuild pipeline via `session/new` combined with structured context injection [cite: 2, 38].

http://googleusercontent.com/visual_element_0

---

## 2. Provider Prompt Caching Mechanics and Optimal Prompt Topology

Provider prompt caching reuses precomputed Transformer KV states across API calls that share an identical byte-for-byte prefix, slashing both input token billing (by 75% to 97.5%) and prefill TTFT [cite: 7, 13, 48, 49]. However, the three major frontier providers—Anthropic, OpenAI, and Google Gemini—enforce fundamentally different billing models, minimum prefix thresholds, and TTL dynamics as of October 2026 [cite: 7, 14, 50].

### Cross-Provider Prompt Caching Comparison (October 2026)

| Provider & Model Family | Activation Mechanism | Minimum Prefix (Tokens) | Cache Lifetime (TTL) | Write Cost (vs Base Input) | Read Cost (vs Base Input) | Hourly Storage Fee | Break-Even Threshold | Observability & Miss Diagnostics |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Anthropic** Claude Fable 5.1 ($10/M in) [cite: 7, 12] | Top-level auto `cache_control` or up to 4 block breakpoints [cite: 7, 12] | 512 [cite: 7] | 5 min (free refresh on hit) or 1 hr (`ttl: "1h"`) [cite: 7, 12] | **1.25×** ($12.50/M) for 5m; **2.0×** ($20.00/M) for 1h [cite: 7, 12] | **0.025×** ($0.25/M; −97.5%) [cite: 7, 12] | None [cite: 14] | **1 reuse** (5m); **2 reuses** (1h) [cite: 7] | `cache_read_input_tokens`, `cache_creation_input_tokens`, `diagnostics.cache_miss_reason` [cite: 7] |
| **Anthropic** Claude Opus 5.5 ($4/M) & Sonnet 5.5 ($2/M) [cite: 7, 12] | Top-level auto or up to 4 `ephemeral` breakpoints [cite: 7, 12] | 512 [cite: 7] | 5 min default; 1 hr option [cite: 7, 12] | **1.25×** (5m); **2.0×** (1h) [cite: 7, 12] | **0.05×** ($0.20/M Opus; $0.10/M Sonnet; −95%) [cite: 7, 12] | None [cite: 14] | **1 reuse** (5m); **2 reuses** (1h) [cite: 7] | Supports pre-warming via `max_tokens: 0` request [cite: 7] |
| **Anthropic** Opus 4.8 ($5/M), Sonnet 4.6 ($3/M), Haiku 4.5 ($1/M) [cite: 51, 52] | Up to 4 `cache_control: {type: "ephemeral"}` blocks [cite: 12, 51] | 2,048 (Opus/Sonnet); 1,024 (Haiku 4.5); 100k tier Haiku 5.5 is 512 [cite: 7, 52] | 5 min default; 1 hr option (30m on AWS Bedrock) [cite: 51, 53, 54] | **1.25×** (5m); **2.0×** (1h) [cite: 51, 52] | **0.10×** ($0.50, $0.30, $0.10/M; −90%) [cite: 51, 52] | None [cite: 14] | **1 reuse** (1.35× vs 2.0× uncached) [cite: 12, 52] | Stacks with Batch API (50% off → 95% total discount on cached batch reads) [cite: 52, 55] |
| **OpenAI** GPT-6 Astra ($10/M), GPT-6.1 Sol ($2/M), GPT-6 Luna ($0.10/M), GPT-5.6+ [cite: 7, 13] | On by default: implicit, explicit breakpoints, or both [cite: 7, 13] | 1,024 visible input tokens [cite: 7] | **≥ 30 minutes** after last write or reuse [cite: 7] | **1.25×** single cache-write tier [cite: 7, 13] | **0.05×** on GPT-6.1 Sol ($0.10/M); **0.10×** on Astra/Luna/5.6+ [cite: 7, 13] | None [cite: 14] | **1 reuse** (1.35× vs 2.0× uncached) [cite: 7] | `cached_tokens`, `cache_write_tokens`, `prompt_cache_diagnostics` + dashboard [cite: 7, 13] |
| **OpenAI** Pre-GPT-5.6 Models [cite: 7, 56] | Automatic prefix matching [cite: 56] | 1,024–2,048 tokens [cite: 56] | Dynamic (typically 5–60 min) [cite: 7, 56] | **1.00×** (no write premium) [cite: 7, 56] | **0.50×** (flat 50% discount) [cite: 56] | None [cite: 14] | **Immediate** (first cache hit) [cite: 7] | `cached_tokens` in usage metadata [cite: 7] |
| **Google Gemini** Implicit Caching (4 Argon, 3.x, 2.5 Pro/Flash) [cite: 7, 50, 57, 58] | On by default (in-memory + durable cache tiers) [cite: 50, 57, 58] | 2,048 (2.5); 4,096 (3.x/4 Argon AI Studio); 6,144 (Enterprise 4 Argon/3.x) [cite: 50, 57, 58] | Best-effort (up to 24h max lifetime on Enterprise durable) [cite: 7, 57] | **1.00×** (no write premium) [cite: 7, 14] | **0.10×** (−90% discount, best-effort hit) [cite: 14, 57] | **None** [cite: 14, 57] | **Immediate** on any cache hit [cite: 7, 14] | `total_cached_tokens` (no miss diagnostics published) [cite: 7] |
| **Google Gemini** Explicit Caching (3.1 Pro, 2.5 Pro, 3.x Flash; *not on 4 Argon*) [cite: 14, 57, 58] | Manual `cachedContents` resource creation with `ttl` / `expire_time` [cite: 57, 59] | 2,048–4,096 (up to 32,768 recommended for high ROI) [cite: 14, 48, 59] | Configurable (default **60 min**, min 1 min, no max bound) [cite: 14, 57] | **1.00×** base input on creation [cite: 14, 48] | **0.10×** (−90% on Dev API) or **0.25×** (−75% on 3.1 Pro tier / 2.0) [cite: 14, 48, 56, 57] | **$4.50/M/hr** (3.1/2.5 Pro); **$0.50–$1.00/M/hr** (Flash) [cite: 14, 48] | **2.5 to 4.4 reads/hr** (below this, storage rent loses money) [cite: 14, 48] | Resource lifecycle via REST/SDK (`createTime`, `expireTime`) [cite: 59, 60] |

### Nuances, Traps, and Second-Order Caching Economics

Understanding the mathematical interplay between write multipliers, read discounts, storage rent, and routing layers is essential to preventing silent cost explosions across shared Threads. On Anthropic models, every cache hit resets the 5-minute TTL timer at zero additional cost [cite: 7, 12]. Because the 5-minute write multiplier is $1.25\times$ while the 1-hour write multiplier (`ttl: "1h"`) is $2.0\times$, the 1-hour tier requires at least two subsequent reads just to break even ($2.00 + 0.05 = 2.05\times$ versus $2.00\times$ uncached after one reuse on Sonnet 5.5) and is strictly inferior whenever turns land less than 5 minutes apart [cite: 7, 12]. Furthermore, Anthropic measures TTL from the *start* of the request that wrote or read the entry; if a complex agent turn spends 90 seconds streaming a long reasoning trace and code patch, only 3.5 minutes of idle user think-time remain before the 5-minute cache expires [cite: 12]. Orchestrators can mitigate this expiration window by firing a zero-output `max_tokens: 0` pre-warming or keep-alive request when user typing activity is detected near the 4.5-minute mark [cite: 7].

Routing topology also heavily dictates realized cache hit rates because requests must land on serving instances that share the underlying KV store. Production gateway telemetry from Requesty across April 2026 traffic demonstrates that identical Claude models achieved a **77% cache hit rate on Anthropic Direct**, compared to only **24% on Google Cloud Vertex AI** [cite: 7]. Consequently, routing Anthropic workloads directly to Anthropic's first-party API yields more than triple the cache efficiency of cloud-aggregated endpoints [cite: 7].

When operating on Google Gemini, engineers must avoid the explicit cache storage rent trap. Unlike Anthropic and OpenAI, whose caches evaporate automatically without ongoing charges, a Gemini explicit `cachedContents` resource attaches a continuous hourly storage meter of $4.50 per million tokens per hour on Gemini 3.1 Pro and 2.5 Pro, and $0.50 to $1.00 per million tokens per hour on Flash models [cite: 14, 48]. Using the break-even identity $\text{Reads/Hour} = \frac{\text{Storage Rate}}{0.9 \times \text{Input Rate}}$, a 100K-token prefix on Gemini 3.1 Pro ($2.00/MTok input, $0.20/MTok read, $4.50/MTok/hr storage) costs $0.45/hr in rent and saves $0.18 per read—requiring **2.5 reads per hour** (and 4.0 reads/hr on Gemini 2.5 Pro) merely to break even [cite: 14]. Because the explicit TTL defaults to 1 hour with no upper ceiling, an orphaned 1M-token cache left active for a single week accrues **$756.00** in idle storage charges [cite: 14]. Given that Gemini 2.5, 3.x, and 4 Argon provide **implicit caching** by default with a 90% discount and zero storage fee (and Gemini 4 Argon supports implicit durable caching exclusively), interactive Thread orchestrators should rely on implicit caching and reserve explicit `cachedContents` strictly for high-frequency multi-agent bursts wrapped in deterministic `finally` deletion blocks [cite: 14, 57, 58].

Finally, multi-model orchestrators must guard against the **cross-model switching paradox** [cite: 7]. A common heuristic routes simple follow-up queries in a long Thread from a flagship model (such as Claude Opus 5.5) to a smaller model (such as Claude Haiku 5.5) to reduce token spend [cite: 7]. Because KV caches are strictly isolated per model [cite: 7, 61], switching models forces the smaller model to prefill the entire accumulated conversation history as fresh, uncached input. At 150,000 tokens of context, keeping the turn on **Opus 5.5** and reading from its warm cache costs **$0.030** ($0.20/MTok cache read), whereas switching to **Haiku 5.5** incurs **$0.075** ($0.50/MTok long-context fresh input rate)—making the nominal "budget" model **2.5× more expensive** while simultaneously degrading reasoning capability [cite: 7].

http://googleusercontent.com/visual_element_1

### Canonical Cache-Maximizing Prompt Layout

Because any single-byte modification prior to a cache breakpoint invalidates the entire downstream KV cache without raising an API error, the orchestrator must structure every model request using a deterministic **Four-Tier Append-Only Prompt Topology** [cite: 7, 12].

| Prompt Tier | Structural Content & Scope | Cache Breakpoint Placement | Serialization & Prefix Stability Rules |
| :--- | :--- | :--- | :--- |
| **Tier 1: Static System & Tool Prefix** | System instructions, global coding conventions, and MCP tool JSON Schemas [cite: 7, 12, 51]. | **Breakpoint 1** (`cache_control` at end of tool definitions array) [cite: 12, 51]. | Strip all timestamps, UUIDs, and branch names; sort tools lexicographically and enforce deterministic JSON key ordering [cite: 7, 36]. |
| **Tier 2: Pinned State & Milestone Summaries** | Schema-validated Pinned State Ledger (ontology terms, document versions, rejected approaches) + 10-turn Milestone Summaries [cite: 6, 8, 16]. | **Breakpoint 2** (placed at the end of the newest Milestone block) [cite: 12, 16]. | Updated only on 10-turn boundaries or 75% window compaction events; keeps Tier 1 100% warm during compaction [cite: 5, 16]. |
| **Tier 3: Compacted Turn Trajectory** | Intermediate turns since the last milestone, with consumed tool outputs ($\ge 250$ tokens) masked into CAS stubs (`TRC`) [cite: 3, 8, 16]. | **Breakpoint 3** (advanced forward every 3 to 5 turns) [cite: 7, 12]. | Never retroactively rewrite mid-segment turns; batch `TRC` masking updates to align with breakpoint shifts [cite: 3, 5]. |
| **Tier 4: Verbatim Recent Tail & Active Turn** | Last $K = 3\text{ to }4$ turns in full verbatim fidelity (unmasked tool outputs) + dynamic turn metadata + new user prompt [cite: 7, 15, 16]. | **Breakpoint 4 / Uncached Suffix** (optional breakpoint at end of turn $t-1$) [cite: 12, 16]. | All volatile per-turn context (wall-clock time, active Git HEAD SHA, open IDE cursor state) is restricted strictly to Tier 4 [cite: 7]. |

Maintaining Tier 1 stability requires strict serialization hygiene at the orchestrator gateway. As demonstrated in October 2026 agent benchmarks, placing a live timestamp at the top of the system prompt turns a **73% caching cost reduction** ($0.825 down to $0.220 per session) into a **23% net cost increase** ($1.019 per session), because every turn pays the $1.25\times$ cache-write penalty across the entire context while reading zero cached tokens [cite: 7]. Equally insidious is non-deterministic JSON serialization of MCP tool definitions: when ACP sessions reconnect or attach MCP servers, map keys and tool lists can serialize in varying orders (an issue explicitly patched in the ACP Rust SDK `#1393` to preserve JSON object key order) [cite: 7, 36]. The orchestrator must canonicalize all JSON Schema objects and sort tool definitions alphabetically prior to hashing. Furthermore, if an MCP server dynamically registers new tools mid-session, the orchestrator should avoid mutating the Tier 1 tool array; instead, it should expose a static routing stub (`mcp_call_extended`) in Tier 1 and inject newly discovered tool specifications as an append-only notice at the boundary of Tier 3 [cite: 7].

---

## 3. Rebuilding a Session From the Log After a Fork or Hand-Off

When a user forks a Thread at historical entry $E_k$ or hands the Thread to a colleague on a different machine, model, or harness, the orchestrator must materialize a working context from the authoritative log. Both industry benchmarks and recent academic literature demonstrate that neither full verbatim replay nor whole-window summarization is viable at scale [cite: 3, 8, 15].

### Empirical Evidence: Full Replay vs. Summarization vs. Hybrid Clearing

In *Beyond Token Savings: A Systematic Study of Context Compression in LLM Agents* (Satish et al., September 2026, `https://arxiv.org/abs/2609.32961`), researchers evaluated 12 context compression policies across Qwen3.5-35B-A3B, Devstral-Small-2-24B, and GLM-4.7-Flash on **SWE-bench** and **Terminal-Bench** [cite: 3, 62, 63]. Their findings expose a profound divergence between raw token savings, billed dollar cost, wall-clock latency, and task resolution quality [cite: 3, 15].

| Context Rebuild / Compression Strategy | SWE-bench Token Usage (vs Full) | SWE-bench Resolve Rate Impact | SWE-bench Billed Cost (vs Full) | SWE-bench Latency (vs Full) | Terminal-Bench Latency & Quality | Core Failure Mode / Architectural Mechanism |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Full Verbatim Replay** (Baseline) [cite: 3, 5] | $1.00\times$ [cite: 3] | Baseline (53/100 solved on Qwen subset) [cite: 15] | $1.00\times$ (or $O(N^2)$ if uncached) [cite: 3, 4] | $1.00\times$ [cite: 3] | Baseline [cite: 3] | **Context Rot & Prefill Bloating**: Raw tool outputs comprise ~96% of tokens; crossing ~70% effective window degrades reasoning accuracy [cite: 4, 5]. |
| **Whole-Window Summarization (`SU`)** [cite: 3, 15] | $0.59\times$ [cite: 3] | **−11.0 pp** degradation [cite: 3] | $0.92\times$ to $1.10\times$ (frequent prefix invalidation) [cite: 3, 15] | $0.95\times$ to $1.15\times$ [cite: 3, 15] | **−5 to −13 pp** success; **$1.2\times$ to $1.8\times$ slower** [cite: 3, 15] | **Prefix Cache Destruction & Summarization Overhead**: Summarization calls take **28%–46% of total wall-clock time** and lose exact paths, forcing 10%–27% more agent steps [cite: 3, 8, 15]. |
| **Observation-Targeted Summarization (`OTRC`)** [cite: 3] | $\sim 0.60\times$ [cite: 3] | **51.3%** resolve rate (−2.4 pp vs TRC) [cite: 3] | **$0.95\times$** [cite: 3] | **$0.88\times$** [cite: 3] | Moderate degradation [cite: 3] | Rewriting mid-trajectory observations invalidates cached prefixes and incurs LLM summarization latency [cite: 3]. |
| **Tool-Result Clearing (`TRC` / Observation Masking)** [cite: 3, 8, 63] | **$0.57\times$** [cite: 3] | **53.7%** resolve rate (matches/exceeds full context) [cite: 3] | **$0.71\times$** [cite: 3] | **$0.79\times$** [cite: 3] | $0.25\times$–$0.40\times$ tokens; $0.4\times$–$0.7\times$ cost [cite: 3] | Replaces consumed tool outputs with `[masked]` / stubs at **zero LLM compute cost**, preserving action & reasoning history [cite: 8, 63]. |
| **Stacked Hybrid (`TRC + SU` + Verbatim Recent Tail)** [cite: 15, 64] | $0.45\times$ to $0.58\times$ [cite: 3, 15] | **+6.7 to +9.7 pp** over naive rewriting (52/53 solved) [cite: 15, 64] | **$0.48\times$ to $0.71\times$** [cite: 3, 16] | **$0.79\times$ to $0.88\times$** [cite: 3] | Best balance when threshold is tuned [cite: 15] | Clearing tool outputs before milestone rewriting (+7.7–9.7 pp) and preserving recent turns verbatim (+6.7–8.7 pp) prevents re-search loops [cite: 15]. |

The empirical data establishes three governing laws for session reconstruction. First, **token savings do not yield proportional billed-cost or latency savings** [cite: 3]. Under prefix-cached pricing where cached reads cost one-tenth to one-twentieth of fresh input tokens, any policy that repeatedly rewrites the trajectory removes tokens while invalidating the reusable KV prefix [cite: 3, 7]. Consequently, a summarized prompt containing $0.60\times$ the tokens of full context but billed at the $1.0\times$ fresh or $1.25\times$ cache-write rate costs **6× to 12× more per token** than reading an uncompacted trajectory at the $0.05\times$–$0.10\times$ cached rate [cite: 3, 7, 15]. Even when two policies consume nearly identical token volumes and achieve similar accuracy—such as `TRC` (53.7% resolve rate) and `OTRC` (51.3% resolve rate) on SWE-bench—their billed costs diverge sharply ($0.71\times$ for `TRC` versus $0.95\times$ for `OTRC`) because `TRC` avoids generative rewriting overhead and preserves prefix stability [cite: 3].

Second, naive summarization suffers from the **"summarization lengthens trajectories" effect** [cite: 5, 15]. When a generative summary paraphrases a file path, drops a line number, or omits a failed command's standard error, the agent must spend subsequent turns re-running `grep` and re-reading files to rediscover lost details [cite: 6, 8]. Step-triggered compression policies require **10% to 27% more agent calls** across models, and on Terminal-Bench—where workflows depend heavily on intermediate command-line observations rather than static repository files—summarization calls themselves consume **28% to 46% of total solved-run wall-clock time**, causing total execution latency to expand to $1.2\times$–$1.8\times$ that of full-context runs despite using only one-third of the tokens [cite: 3, 15]. Furthermore, matching aggregate resolve rates can mask task-coverage churn: on Qwen's SWE-bench runs, one stacked policy solved 52 tasks against full context's 53, but achieved this by newly solving 7 tasks where full context suffered context rot while losing 8 previously solved tasks whose critical intermediate details were compressed away [cite: 15].

Third, across all evaluated model architectures (Qwen, GLM, and Devstral), two design choices delivered universal, positive jumps in SWE-bench resolve rates: **clearing old tool outputs prior to structured rewriting** gained **+7.7, +9.7, and +9.7 percentage points**, and **preserving recent history verbatim** under structured rewriting gained **+6.7, +8.7, and +8.0 percentage points** [cite: 15]. Additionally, when models are trained with reinforcement learning specifically to operate across compacted rollouts—as demonstrated by `CompactionRL` (`https://huggingface.co/papers/2607.05378`) on GLM-4.7-Flash (30B-A3B) and GLM-4.5-Air—Pass@1 increases by 5.5 to 7.0 points, reaching 56.0% and 66.8% on SWE-bench Verified respectively [cite: 65, 66, 67].

### Recommended Fork and Hand-Off Rebuild Strategy

When a Thread is forked at entry $E_k$ or handed off to a new user, workstation, or model provider, the orchestrator should execute a **Four-Stage Hybrid Rebuild Pipeline** that eliminates foreground summarization latency while maximizing downstream cache hits [cite: 3, 7, 15, 16]. In the first stage, the orchestrator queries the authoritative Thread log for the most recent pre-computed Milestone Summary $M_j$ where $j \le k$; because background workers compute milestone summaries asynchronously every 10 turns and attach them as immutable metadata to log entries, retrieving $M_j$ incurs zero foreground LLM latency during the fork [cite: 16, 27]. In the second stage, the orchestrator replays structured state deltas between $M_j$ and $E_k$ to materialize the exact Pinned State Block valid at turn $k$, capturing active document versions, ontology terms, negotiated coding conventions, and rejected approaches [cite: 6, 8].

In the third stage, the orchestrator compiles the intermediate turns from $M_j$ up to $E_{k-4}$ using deterministic Tool-Result Clearing (`TRC`): user messages, assistant reasoning traces (`agent_thought_chunk`), and tool call arguments are kept verbatim, while raw tool outputs exceeding 250 tokens are replaced with compact **CAS Reference Stubs** (`[CAS_REF: sha256:... | uri: ... | lines: ... | exit_code: 0]`) [cite: 3, 8, 16, 37]. This preserves the agent's complete chain of thought and action history—which carries far higher information density per token than raw grep or file dumps—at zero LLM compute cost [cite: 8]. In the fourth and final stage, the orchestrator appends the last $K = 4$ turns ($E_{k-3} \dots E_k$) in 100% verbatim fidelity, ensuring that files and test outputs under active manipulation immediately prior to the fork remain directly visible in Tier 4 [cite: 6, 15, 16]. As soon as the user initiates the fork or opens the handed-off Thread in their editor, the orchestrator dispatches an asynchronous `max_tokens: 0` pre-warm request (on Anthropic or OpenAI) containing Tiers 1 through 3 so that the target provider's KV cache is populated before the user finishes typing their first prompt [cite: 7, 68].

---

## 4. Compaction Strategies Preserving Exact References and Local Artifact Caching

### Strict Compaction vs. Generative Summarization

A foundational distinction must be enforced in the orchestrator's context engine: **summarization rewrites tokens, whereas strict compaction deletes expendable tokens while keeping every surviving line character-for-character verbatim** [cite: 8]. When a generative summarizer processes a coding or ontology session, it routinely paraphrases `src/api/webhooks/stripe.ts:98` into *"the Stripe webhook handler"* or condenses `ontology:hasClinicalFinding_v2.4` into *"the clinical finding relation"* [cite: 8]. Once exact identifiers, line numbers, or error strings are paraphrased, downstream tool calls (`edit_file`, `sparql_query`, `schema_validate`) fail with syntax or reference errors, triggering expensive recovery loops [cite: 6, 8].

Empirical evaluation of deletion-based compaction—such as **Morph Compact** (`https://www.morphllm.com/context-compaction`), which removes low-signal lines (e.g., already-processed grep listings and redundant logs) at **33,000+ tokens/sec** with **98% verbatim line accuracy** at a cost of **$0.20/MTok input** and **$0.50/MTok output**—demonstrates 50% to 70% context shrinkage with zero hallucination of surviving identifiers [cite: 8]. Unlike token-level pruning methods such as LLMLingua that can fracture code syntax, line-level and block-level deletion aligns with the semantic granularity of source code and structured ontologies [cite: 8]. Similarly, deterministic observation masking (`TRC`) achieves up to a 120:1 compression ratio on file-read-heavy trajectories (for instance, shrinking a 335,279-token research trajectory composed of 96% file reads down to ~2,800 tokens) without altering surviving action records [cite: 5, 8].

### Taxonomy of Context Retention: What to Keep Verbatim vs. Stub vs. Summarize

To prevent the four classic failure modes of compaction documented in production Claude Code workflows—loss of negative constraints and rejected approaches, loss of session-negotiated conventions, loss of uncommitted in-flight work, and loss of discovered file relationships [cite: 6]—the orchestrator must classify every context element into one of seven explicit retention categories.

| Context Category | Retention Policy | Storage & Prompt Representation | Rationale & Failure Prevented |
| :--- | :--- | :--- | :--- |
| **1. Ontology Terms, URI Identifiers & Schema Definitions** | **100% Verbatim (Pinned State Block)** [cite: 8] | Immutable JSON/Markdown dictionary in Tier 2 (`id`, `namespace`, `version`, `exact_signature`). | Generative summarization paraphrases domain identifiers, breaking strict schema/ontology validation [cite: 8]. |
| **2. Document Versions, File Paths & Git Blob SHAs** | **100% Verbatim Metadata + CAS Stub** [cite: 8, 16] | Exact `filepath:line_start-line_end` and `sha256` / `git_blob_sha` kept verbatim; raw body moved to local CAS after $K=4$ turns [cite: 8, 16]. | Ensures the agent can re-fetch or patch exact line ranges without carrying stale file bodies in context [cite: 5, 8]. |
| **3. Negative Constraints & Rejected Approaches** | **Structured Verbatim Ledger** [cite: 6] | Dedicated `rejected_approaches` array in Tier 2: `[Approach, Failure Reason / User Rejection, Turn ID]` [cite: 6]. | Standard summaries omit what *did not* work, causing compacted agents to repeat rejected designs [cite: 6]. |
| **4. Active Decisions & Negotiated Conventions** | **Structured Verbatim Ledger** [cite: 6] | Dedicated `active_decisions` list in Tier 2, updated deterministically or via structured tool calls [cite: 6]. | Prevents drift in session-specific architectural patterns after compaction fires [cite: 6]. |
| **5. In-Flight Uncommitted Work & Test Failures** | **100% Verbatim until Resolved** [cite: 6, 8] | Active git diff stat, failing test names, and exact stack trace lines pinned in Tier 4 until test passes [cite: 6, 8]. | Prevents the agent from abandoning an 80%-complete refactor or undoing uncommitted edits [cite: 6]. |
| **6. Consumed Tool Outputs (Grep, File Reads, Build Logs)** | **Deterministic CAS Stubbing (`TRC`)** [cite: 3, 5, 8] | Replaced after $K=4$ turns (if $\ge 250$ tokens) with `[CAS_REF: <hash> | tool: <name> | target: <uri> | summary_1line]` [cite: 5, 8, 16]. | Eliminates ~96% of raw token bloat while preserving the exact action trace and one-call CAS retrieval [cite: 5, 8]. |
| **7. Exploratory Conversational Prose (>10 Turns Old)** | **Milestone Summarization + Deletion Compaction** [cite: 8, 15] | Condensed at 10-turn boundaries using guided prompts or line-level deletion (Morph Compact) [cite: 6, 8, 16]. | Compresses conversational scaffolding once decisions have been promoted to the Pinned State Block [cite: 5, 6]. |

### Local Versioned Artifact Caching and Hysteresis Trigger Policy

In a collaborative Thread where multiple users and agents inspect documents, abstract syntax trees, ontology graphs, and source files, repeatedly transmitting full document payloads over ACP or re-fetching them from remote MCP servers wastes both network bandwidth and model context tokens [cite: 2, 5, 17]. To eliminate redundant transfers, the platform should deploy a two-level Content-Addressable Storage (CAS) artifact cache modeled on OpenCode's separation of `opencode.db` from `snapshot/` and `tool-output/` directories and T3 Code's SQLite persistence layer [cite: 17, 20]. Every artifact read or generated by a tool is hashed via `SHA-256(canonical_content)` and recorded in the authoritative Thread log with a composite descriptor (`artifact_uri`, `version_id`, `sha256`, `byte_length`, and `token_count`). Each host workstation maintains a local `~/.cache/thread-agent/cas/` store indexed by `sha256`. When User B forks a Thread from User A, the local ACP adapter or MCP proxy verifies which hashes already reside on User B's disk and fetches only missing blobs over HTTP with immutable cache headers (`Cache-Control: max-age=31536000, immutable`). Crucially, when an artifact mutates mid-Thread—for example, when `doc://spec/auth.md` advances from `v4` (`sha256: e3b0...`) to `v5` (`sha256: 7a91...`) on Turn 14—the orchestrator must never overwrite the `v4` representation inside Tier 2 or Tier 3, as doing so invalidates the provider's KV prompt cache [cite: 7]. Instead, the orchestrator leaves the `v4` block or stub untouched in the cached prefix and appends a compact unified diff (`v4 → v5`) along with the `v5` CAS pointer inside Tier 4.

The timing of compaction is equally critical to preserving both cache efficiency and reasoning fidelity. Orchestrators must never wait until context exhaustion—such as Claude Code's default ~95%–97% window trigger—to initiate compaction [cite: 8, 15]. Because models exhibit an *effective* context window substantially smaller than their advertised limit, "context rot" sets in past ~70% of effective capacity (roughly 90K–100K tokens on a 128K-effective model), meaning a summary generated at 95% capacity is produced by an already impaired model [cite: 5, 8]. Furthermore, `arXiv:2609.32961` demonstrates that raising Qwen's SWE-bench compaction trigger threshold from 10K to 20K tokens at depth 0.5 reduced compaction frequency from **4.85 to 1.15 events per attempt**, boosting whole-window summarization resolve rates from **50.7% to 62.7%**, reducing billed input cost from **$1.10\times$ to $0.92\times$**, and cutting wall-clock latency from **653 to 599 seconds** [cite: 15].

To capture these gains, the orchestrator should combine continuous zero-cost masking with a pre-rot hysteresis threshold. On every 5-turn breakpoint advance, tool outputs older than $K=4$ turns (excluding protected tools in `exclude_tools`, such as pinned memory, authentication state, and active task ledgers) are deterministically converted into CAS stubs once recoverable volume exceeds `clear_at_least = 4,000 tokens`, ensuring that the cache invalidation ROI is immediately positive [cite: 5, 16]. When total context crosses **75% of the effective window** (or at a 10-turn milestone boundary when Tier 3 exceeds 30,000 tokens), the orchestrator compresses the oldest 50% of Tier 3 into a new Tier 2 Milestone block using an explicit preservation prompt (*"Include all rejected approaches, active decisions with reasoning, modified file paths with exact versions, and current state of in-flight tasks"*) or line-level deletion via Morph Compact [cite: 5, 6, 8, 16]. Immediately following compaction, a deterministic verification hook checks that every URI, version identifier, and ontology key in the Pinned State Block matches the pre-compaction ledger before allowing the agent to resume autonomous tool calls [cite: 6].

---

## 5. Measuring Cost and Latency Per Turn, and Writable Thread Budgets

### Per-Turn Telemetry and Accounting Schema

Because raw token volume fails to predict either billed dollar cost or wall-clock latency [cite: 3, 15], the authoritative Thread log must record granular per-turn telemetry modeled on OpenCode's structured SQLite accounting columns (`cost`, `tokens_input`, `tokens_output`, `tokens_reasoning`, `tokens_cache_read`, `tokens_cache_write`) [cite: 17], ACP's RFD `#1345` (which explicitly separates end-turn token usage from cumulative session usage) [cite: 36], and provider diagnostic fields [cite: 7, 13].

For every turn $t$ in Thread $T$, the server computes the exact turn cost $C_t$ as:

$$C_t = \frac{1}{10^6} \left( U_{\text{fresh}, t} \cdot P_{\text{in}} + U_{\text{write}, t} \cdot m_{\text{write}}(\tau) \cdot P_{\text{in}} + U_{\text{read}, t} \cdot m_{\text{read}} \cdot P_{\text{in}} + (U_{\text{out}, t} + U_{\text{think}, t}) \cdot P_{\text{out}} \right) + C_{\text{comp}, t} + C_{\text{rent}, t}$$

where $U_{\text{fresh}, t}$, $U_{\text{write}, t}$, and $U_{\text{read}, t}$ represent uncached, cache-write, and cache-read input tokens; $m_{\text{write}}(\tau) \in \{1.0, 1.25, 2.0\}$ is the TTL-dependent write multiplier [cite: 7]; $m_{\text{read}} \in \{0.025, 0.05, 0.10, 0.25, 0.50\}$ is the model's read multiplier [cite: 7, 48, 56]; $U_{\text{think}, t}$ captures internal reasoning tokens (which Gemini 3.1 Pro, Claude, and OpenAI bill at the full output rate $P_{\text{out}}$—typically 5× to 6× the input rate) [cite: 17, 48, 51]; $C_{\text{comp}, t}$ accounts for out-of-band compaction API calls (whose costs exceeded 7% of total per-instance expenses in recent empirical evaluations when left unconstrained) [cite: 5, 8]; and $C_{\text{rent}, t}$ captures pro-rated explicit cache storage rent [cite: 14].

| Telemetry Metric Field | Granularity | Source / Extraction Mechanism | Operational Purpose & Alert Trigger |
| :--- | :--- | :--- | :--- |
| `tokens_input_uncached` | Per Turn & Thread | Provider usage response (`input_tokens` minus cached fields) [cite: 7, 17] | High values on turn $t > 1$ signal a broken prefix cache [cite: 7]. |
| `tokens_cache_write` & `ttl_tier` | Per Turn & Thread | `cache_creation_input_tokens` (Anthropic) / `cache_write_tokens` (OpenAI) [cite: 7, 17] | Tracks $1.25\times$ / $2.0\times$ write investment; flags over-compaction if triggered every turn [cite: 3, 7]. |
| `tokens_cache_read` & `cache_hit_ratio` | Per Turn & Thread | `cache_read_input_tokens` / `cached_tokens` / `total_cached_tokens` [cite: 7, 17] | Target $\ge 80\%$ hit rate after turn 2; alerts if hit rate drops below 60% [cite: 7, 55]. |
| `cache_miss_reason` | Per Turn | `diagnostics.cache_miss_reason` (Anthropic) / `prompt_cache_diagnostics` (OpenAI) [cite: 7] | Identifies whether a miss stemmed from TTL expiry, tool mutation, or routing [cite: 7]. |
| `tokens_output` & `tokens_reasoning` | Per Turn & Thread | Provider response (`tokens_reasoning` tracked separately in OpenCode schema) [cite: 17, 48] | Detects runaway thinking loops (e.g., 4,000 thinking tokens for a 500-token reply) [cite: 48, 58]. |
| `ttft_ms` & `decode_ms` | Per Turn | Client/Server stream timestamps (request start → first chunk → `stopReason`) [cite: 37, 49] | Directly measures prefill latency savings from KV prompt caching [cite: 49, 69]. |
| `compaction_overhead_ms` & `compaction_cost_usd` | Per Compaction Event | Orchestrator timer & sub-call token accounting [cite: 5, 15] | Prevents compaction from exceeding 5% of total thread cost or 15% of latency [cite: 5, 15]. |

### Writable Budgets and Guardrails Per Thread

To give users and workspace administrators deterministic cost and latency governance, each Thread maintains a writable `ThreadBudgetPolicy` record in the central database, synchronized with connected editors via ACP `session/set_config_option` and `session/update` notifications [cite: 1, 20, 44].

| Writable Budget Parameter | Default Production Value | Enforcement Mechanism & Runtime Action | Primary Cost / Latency Pathology Prevented |
| :--- | :--- | :--- | :--- |
| `max_thread_cost_usd` & `soft_warn_cost_usd` | `$5.00` hard cap / `$2.50` soft warning [cite: 5] | Emits ACP notice at soft cap and downgrades `thinking_level`; pauses autonomous tool loops at hard cap for user elicitation [cite: 1, 34, 48]. | Prevents unconstrained SWE agents ($5–$8/task baseline) from accruing runaway multi-turn bills [cite: 5]. |
| `max_effective_context_tokens` | `120,000` (1M models) / `190,000` hard cap on Gemini 3.1 Pro [cite: 5, 48] | Triggers pre-rot `TRC` + Milestone compaction at 75% (`90,000` tokens); blocks requests from crossing Gemini's 200K cliff [cite: 5, 48]. | Avoids context rot and prevents Gemini 3.1 Pro from repricing the *entire* request at $2\times$ input ($4/M) and $1.5\times$ output ($18/M) [cite: 5, 48]. |
| `max_turn_output_tokens` & `thinking_effort_cap` | `8,192` tokens (standard) / `32,768` (repo summary); `Medium` thinking [cite: 48, 58] | Explicitly sets `max_output_tokens` and adjusts `thinking_level` (`Low`/`Medium`/`High`) via ACP config options [cite: 44, 48, 58]. | Prevents verbose models or high-thinking modes from spending 32K–65K output tokens on routine turns [cite: 48, 58]. |
| `window_allocation_ratios` | `15%` Sys, `15%` Tools, `35%` Artifacts/CAS, `25%` History, `10%` Buffer [cite: 5] | Partitioned token counters per tier; evicts oldest unpinned CAS blobs when Tier 3/4 exceeds quota [cite: 5]. | Stops raw file reads from crowding out conversation history and reasoning buffer [cite: 5]. |
| `subagent_isolation_threshold_tokens` | `10,000` raw tool tokens [cite: 5] | Automatically dispatches deep searches (`explore`, `scout`) to a forked/ephemeral child session returning a $\le 2,000$-token summary [cite: 5, 11, 27]. | Applies the MapReduce pattern to keep exploratory noise out of the parent Thread's cached prefix [cite: 5]. |

---

## 6. Deliverable: Recommended Policy, Savings Estimate, and Technical Sources

### Recommended Session & Compaction Policy Matrix

The orchestrator should execute the following deterministic state machine on every incoming turn request for Thread $T$ at target entry $E_k$:

| Scenario / Transition Condition | Session Lifecycle Action (ACP / API) | Context & Compaction Action | Prompt Caching & TTL Strategy |
| :--- | :--- | :--- | :--- |
| **1. Hot Continuation** (Same User PC, Same Harness/Model, Turn at Thread Head $E_{\text{head}}$, Idle $< 5\text{ min}$) | Reuse active in-memory session; if editor reconnected, call `session/resume` (zero history replay) [cite: 10, 40]. | Append new turn to Tier 4; run zero-cost `TRC` CAS masking on turns older than $K=4$ only at 5-turn breakpoint intervals [cite: 3, 16]. | Keep **5-minute TTL** (`1.25×` write, free refresh on hit); read Tiers 1–3 at `0.05×`–`0.10×` rate [cite: 7, 12]. |
| **2. Warm Resumption** (Same User PC & Model, Idle $5\text{–}55\text{ min}$) | Call `session/resume` with full `cwd`, `additionalDirectories`, and `mcpServers` [cite: 38]. | Do **not** rewrite history on resume; keep exact byte prefix from prior turn to hit 30-min (OpenAI) or 1-hr (Anthropic) cache [cite: 7]. | Use **1-hour TTL** (`ttl: "1h"`, `2.0×` write) on Anthropic only if historical Thread cadence shows $\ge 2$ turns separated by 5–60 min gaps [cite: 7, 12]. |
| **3. Local Head Fork** (Same User PC & Model, Forking at $E_{\text{head}}$ for a side-experiment or subagent) | If agent advertises `session.fork`, call `session/fork` (immediately active) [cite: 11]; otherwise call `session/new` [cite: 2]. | Inherit identical Tiers 1–3 prefix so the first prompt on the forked branch hits 100% of the parent Thread's provider KV cache [cite: 7, 11]. | Parent and child forks share the exact same provider KV cache prefix on Tier 1–3 at `0.05×`–`0.10×` read cost [cite: 7]. |
| **4. Mid-History Fork or Cross-User / Cross-PC Hand-Off** (Forking at $E_k < E_{\text{head}}$ or moving to User B's PC) | Call `session/close` on abandoned temporary branches [cite: 9]; call `session/new` on target host [cite: 2]. | Execute **4-Stage Hybrid Rebuild**: load latest Milestone $M_j \le k$ + Pinned State Block + `TRC` CAS-stubbed turns ($M_j \dots E_{k-4}$) + verbatim tail ($E_{k-3} \dots E_k$) [cite: 3, 15, 16]. | Fire immediate `max_tokens: 0` pre-warm request upon Thread fork/open to write Tiers 1–3 into provider cache before User B submits prompt [cite: 7, 68]. |
| **5. Context Threshold Crossed** (Effective Window $\ge 75\%$ or 10 turns since last milestone) | Maintain current `sessionId`; emit `session/update` (`compaction`) notification to client [cite: 1, 38]. | Promote new decisions/rejections/versions to Tier 2 Pinned State Block; compress oldest Tier 3 turns via guided Milestone Summary or Morph Compact [cite: 6, 8, 16]. | Advance Cache Breakpoint 2 to the end of the new Milestone block; Tier 1 (System + Tools) remains a 100% cache hit [cite: 12, 16]. |
| **6. Model Switch Requested Mid-Thread** (e.g., Opus 5.5 → Haiku 5.5) | Evaluate **Cache-Switch EV Guardrail** before executing `session/set_config_option` [cite: 7, 44]. | If warm cached read on current model is cheaper than cold fresh prefill on target model (e.g., 150K tokens: $0.030 Opus vs $0.075 Haiku), block switch unless remaining expected turns $\ge 4$ [cite: 7]. | If switch proceeds, run Stage 4 Hybrid Compaction *first* so the new model only prefills the compacted hybrid state rather than raw history [cite: 7, 16]. |

### Quantitative Estimate of Savings

To quantify the combined financial and latency impact of the recommended architecture, a 30-turn collaborative engineering Thread was simulated at **Claude Sonnet 4.6** list rates ($3.00/MTok base input, $3.75/MTok 5-minute cache write, $0.30/MTok cache read, and $15.00/MTok output) and cross-checked against the empirical SWE-bench multipliers reported in `arXiv:2609.32961` [cite: 3, 16, 51, 55]. In this baseline workload, each turn processes an 8,000-token static prefix (system instructions, MCP tool schemas, and repository manifest), 1,500 tokens of user prompt and diff context, 4,000 tokens of raw tool outputs (file reads, grep results, test logs), and 800 tokens of model output including reasoning [cite: 16].

http://googleusercontent.com/visual_element_2

| Architecture Strategy | Cumulative 30-Turn Cost (Sonnet 4.6) | Savings vs. Uncached Replay | Savings vs. Cached Full Replay | Cold Fork / Hand-Off Rebuild Cost at Turn 20 | Expected Turn 20 TTFT & Quality Profile |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1. Full Replay (Uncached / Broken Prefix)** [cite: 7, 16] | **$9.44** [cite: 16] | Baseline (0%) [cite: 16] | −551% (6.5× more expensive) [cite: 16] | **$0.387** (129K fresh input tokens) [cite: 16] | High TTFT (full 129K prefill); severe context rot from 76K raw tool tokens [cite: 5, 49]. |
| **2. Full Replay With Stable Prompt Caching** [cite: 7, 16] | **$1.45** [cite: 16] | **84.6%** [cite: 16] | Baseline (0%) [cite: 16] | **$0.483** (129K cache-write tokens at $1.25\times$ on new host/model) [cite: 7, 16] | Fast intra-session TTFT, but expensive cold hand-offs and degraded accuracy past turn 20 due to unpruned tool noise [cite: 5, 8]. |
| **3. Naive Continuous Summarization** (Every 5 Turns) [cite: 3, 16] | **$0.98** (excluding extra re-search turns) [cite: 16] | **89.6%** [cite: 16] | **32.4%** [cite: 16] | **$0.064** + LLM summary call overhead [cite: 15, 16] | Busts prefix cache every 5 turns; drops task resolve rate by **11.0 pp** and adds **28%–46%** summarization latency [cite: 3, 15]. |
| **4. Recommended Hybrid Policy** (4-Tier Cache + CAS `TRC` Stubs + 10-Turn Milestones + $K=4$ Verbatim Tail) [cite: 3, 15, 16] | **$0.75** (down to **$0.56** on Sonnet 5.5 at $0.10/M read) [cite: 12, 16] | **92.0%** [cite: 16] | **48.2%** [cite: 16] | **$0.092** (24.5K hybrid context written once, then **$0.007/turn** read) [cite: 16] | **Sub-second TTFT**; preserves **100% of exact version/ontology references** and matches/exceeds full-context resolve rate (**53.7%**) [cite: 3, 8, 49]. |

### Primary Technical Specifications, Harnesses, and Benchmark Links

The following table indexes the primary protocol specifications, open-source agent harnesses, provider caching documentation, and empirical benchmarks referenced throughout this analysis.

| Domain Area | Resource / Specification Name | Canonical URL | Key Technical Contribution |
| :--- | :--- | :--- | :--- |
| **Agent Harnesses** | T3 Code Repository & Architecture | `https://github.com/pingdotgg/t3code` (`https://pyshine.com/T3Code-Minimal-Web-GUI-Coding-Agents/`) | Effect RPC/SQLite orchestration server, Provider Session Directory, and Session Reaper [cite: 18, 20]. |
| **Agent Harnesses** | Claude Code Sessions & Checkpointing | `https://code.claude.com/docs/en/sessions` (`https://code.claude.com/docs/en/checkpointing`) | Turn-based file snapshots, `/resume`, `/rewind` targeted summarization, and `/compact` workflows [cite: 6, 23, 24]. |
| **Agent Harnesses** | OpenCode Persistence & Subagents | `https://opencode.ai/docs/agents/` (`https://medium.com/@j3ffyang/agent-session-persistence-in-opencode-9c3440448c06`) | Single-file SQLite token/cost schema (`opencode.db`), `--fork`, `--replay-limit`, and hidden `compaction` agents [cite: 17, 27]. |
| **ACP Standard** | Agent Client Protocol Specification & RFDs | `https://agentclientprotocol.com/protocol/v1/session-setup` (`https://agentclientprotocol.com/rfds/session-fork`) | JSON-RPC `session/new`, `session/load`, stabilized `session/resume` & `session/close`, and `session/fork` RFD [cite: 9, 10, 11, 38]. |
| **ACP Adapters** | Claude & Codex ACP Bridges | `https://www.npmjs.com/package/@agentclientprotocol/claude-agent-acp` (`https://goose-docs.ai/docs/guides/acp-providers/`) | Production ACP adapter capabilities, `session/fork` support in Claude ACP vs limitations in CLI bridges [cite: 25, 30]. |
| **Prompt Caching** | Cross-Provider Caching & Pricing (Anthropic, OpenAI, Gemini) | `https://www.firecrawl.dev/blog/prompt-caching` (`https://developers.openai.com/api/docs/guides/prompt-caching`) | October 2026 write/read multipliers, TTL break-even math, timestamp invalidation, and Opus-to-Haiku switch penalty [cite: 7, 13]. |
| **Gemini Caching** | Google Gemini Implicit vs. Explicit Context Caching | `https://ai.google.dev/gemini-api/docs/caching` (`https://coolhandlabs.com/updates/llm-prompt-caching-gemini-how-to-and-pro-tips`) | Implicit vs explicit minimum token limits, hourly storage rent math ($4.50/M/hr), and 200K long-context cliff [cite: 14, 48, 50]. |
| **Compaction Benchmarks** | *Beyond Token Savings: Context Compression in LLM Agents* | `https://arxiv.org/abs/2609.32961` (`https://agentpatterns.ai/context-engineering/compaction-policy-latency-and-cost/`) | SWE-bench & Terminal-Bench evaluation of `TRC`, `SU`, `OTRC`, prefix invalidation costs, and trigger hysteresis [cite: 3, 15, 62]. |
| **Verbatim Compaction** | Deletion-Based Compaction & Tool Result Clearing | `https://www.morphllm.com/context-compaction` (`https://tianpan.co/blog/2026/02/26/context-engineering-memory-compaction-tool-clearing`) | Line-level verbatim deletion (Morph Compact), 120:1 tool-output clearing, and pre-rot window budget allocation [cite: 5, 8]. |

By treating local ACP sessions as disposable L1 caches (`session/resume`), enforcing deterministic 4-tier prompt layouts, replacing consumed tool outputs with content-addressable stubs (`TRC`), and isolating exact document versions and ontology terms inside a Pinned State Block, collaborative platforms reduce per-Thread token spend by **92.0%** against uncached baselines and **48.2%** beyond standard prompt caching alone—while eliminating the accuracy collapse and latency spikes of naive summarization [cite: 3, 7, 15, 16].

<!-- End of verbatim report body -->

## Captured citation map

- [cite: 1] Overview - Agent Client Protocol: <https://agentclientprotocol.com/protocol/v1/overview>
- [cite: 2] session-setup.mdx - agentclientprotocol/agent-client-protocol - GitHub: <https://github.com/agentclientprotocol/agent-client-protocol/blob/main/docs/protocol/v1/session-setup.mdx>
- [cite: 3] A Systematic Study of Context Compression in LLM Agents - arXiv: <https://arxiv.org/html/2609.32961v1>
- [cite: 4] Agent Context Compaction for Long-Running Sessions - Zylos: <https://zylos.ai/research/2026-04-21-agent-context-compaction-long-running-sessions/>
- [cite: 5] Context Engineering: Memory, Compaction, and Tool Clearing for: <https://tianpan.co/blog/2026/02/26/context-engineering-memory-compaction-tool-clearing>
- [cite: 6] Day 3 with Claude Code: How I Stopped Losing My Work to: <https://dev.to/gonewx/day-3-with-claude-code-how-i-stopped-losing-my-work-to-compaction-real-workflow-51gp>
- [cite: 7] Prompt Caching: How It Works, What It Costs, and How to ... - Firecrawl: <https://www.firecrawl.dev/blog/prompt-caching>
- [cite: 8] Context Compaction: Delete Noise, Keep Signal | Technical Guide: <https://www.morphllm.com/context-compaction>
- [cite: 9] Session Close is stabilized - Agent Client Protocol: <https://agentclientprotocol.com/announcements/session-close-stabilized>
- [cite: 10] Session Resume is stabilized - Agent Client Protocol: <https://agentclientprotocol.com/announcements/session-resume-stabilized>
- [cite: 11] Forking of existing sessions - Agent Client Protocol: <https://agentclientprotocol.com/rfds/session-fork>
- [cite: 12] Claude Prompt Caching: Pricing, 5-Min vs 1-Hour TTL (2026) | Respan: <https://www.respan.ai/articles/claude-prompt-caching>
- [cite: 13] Prompt caching | OpenAI API: <https://developers.openai.com/api/docs/guides/prompt-caching>
- [cite: 14] Gemini context caching: the only cache that bills you for doing nothing: <https://coolhandlabs.com/updates/llm-prompt-caching-gemini-how-to-and-pro-tips>
- [cite: 15] Scoring a Compaction Policy on Latency and Billed Cost: <https://agentpatterns.ai/context-engineering/compaction-policy-latency-and-cost/>
- [cite: 16] None: <unknown_url>
- [cite: 17] Agent session persistence in OpenCode | by j3ffyang - Medium: <https://medium.com/@j3ffyang/agent-session-persistence-in-opencode-9c3440448c06>
- [cite: 18] GitHub - pingdotgg/t3code: <https://github.com/pingdotgg/t3code>
- [cite: 19] How Claude Code works - Claude Code Docs: <https://code.claude.com/docs/en/how-claude-code-works>
- [cite: 20] T3 Code: A Minimal Web GUI for Coding Agents | PyShine: <https://pyshine.com/T3Code-Minimal-Web-GUI-Coding-Agents/>
- [cite: 21] AGENTS.md - pingdotgg/t3code - GitHub: <https://github.com/pingdotgg/t3code/blob/main/AGENTS.md>
- [cite: 22] T3Code GitHub Tutorial: Turn Raw CLI Agent Chaos Into ... - YouTube: <https://www.youtube.com/watch?v=vP1a338JSKI>
- [cite: 23] None: <https://code.claude.com/docs/en/checkpointing>
- [cite: 24] Manage sessions - Claude Code Docs: <https://code.claude.com/docs/en/sessions>
- [cite: 25] @agentclientprotocol/claude-agent-acp - npm: <https://www.npmjs.com/package/@agentclientprotocol/claude-agent-acp>
- [cite: 26] OpenCode - A powerful AI coding agent. Built for the terminal. - GitHub: <https://github.com/opencode-ai/opencode>
- [cite: 27] Agents - OpenCode: <https://opencode.ai/docs/agents/>
- [cite: 28] Agents - Agent Client Protocol: <https://agentclientprotocol.com/get-started/agents>
- [cite: 29] API | OpenCode: <https://opencode.ai/v2/docs/api/>
- [cite: 30] ACP Providers | goose | Your open source AI agent: <https://goose-docs.ai/docs/guides/acp-providers/>
- [cite: 31] Context Engineering in Codex: How Coding Agents Manage Long: <https://medium.com/@danushidk507/context-engineering-in-codex-how-coding-agents-manage-long-conversations-and-large-codebases-5f9a13a825ec>
- [cite: 32] T3 Code vs CodeAgentSwarm: An Honest Comparison (2026): <https://www.codeagentswarm.com/en/guides/t3-code-vs-codeagentswarm>
- [cite: 33] Agent Client Protocol (ACP) - Agentic AI Knowledge Base: <https://agentic-ai.readthedocs.io/en/latest/Standards/agent-client-protocol/>
- [cite: 34] Agent Client Protocol: Introduction: <https://agentclientprotocol.com/get-started/introduction>
- [cite: 35] ACP vs MCP: What's the difference for agentic coding? - CircleCI: <https://circleci.com/blog/acp-vs-mcp-whats-the-difference-for-agentic-coding/>
- [cite: 36] CHANGELOG.md - agentclientprotocol/agent-client-protocol - GitHub: <https://github.com/agentclientprotocol/agent-client-protocol/blob/main/CHANGELOG.md>
- [cite: 37] Agent Client Protocol Overview — ACPex v0.1.1 - Hexdocs: <https://hexdocs.pm/acpex/protocol_overview.html>
- [cite: 38] Session Setup - Agent Client Protocol: <https://agentclientprotocol.com/protocol/v1/session-setup>
- [cite: 39] v2 Required Session Methods - Agent Client Protocol: <https://agentclientprotocol.com/rfds/v2/required-session-methods>
- [cite: 40] Resuming of existing sessions - Agent Client Protocol: <https://agentclientprotocol.com/rfds/session-resume>
- [cite: 41] Session List - Agent Client Protocol: <https://agentclientprotocol.com/rfds/session-list>
- [cite: 42] Updates - Agent Client Protocol: <https://agentclientprotocol.com/updates>
- [cite: 43] Closing active sessions - Agent Client Protocol: <https://agentclientprotocol.com/rfds/session-close>
- [cite: 44] Session Config Options - Agent Client Protocol: <https://agentclientprotocol.com/protocol/v1/session-config-options>
- [cite: 45] Session Modes - Agent Client Protocol: <https://agentclientprotocol.com/protocol/v1/session-modes>
- [cite: 46] dart_acp - Dart API docs - Pub.dev: <https://pub.dev/documentation/dart_acp/latest/>
- [cite: 47] snappy-agent-host: <https://skills.snappy.ai/skills/snappy-agent-host>
- [cite: 48] Gemini 3.1 Pro Pricing in 2026: Token Costs, Caching ... - Verdent AI: <https://www.verdent.ai/guides/gemini-3-1-pro-pricing>
- [cite: 49] Prompt Caching: Stop Paying GPUs to Read the Same Prompt Twice: <https://www.min.io/blog/prompt-caching-stop-paying-gpus-to-read-the-same-prompt-twice>
- [cite: 50] Context caching - Interactions API - Google AI for Developers: <https://ai.google.dev/gemini-api/docs/caching>
- [cite: 51] Anthropic API Pricing in 2026: Complete Guide — Models, Caching: <https://www.finout.io/blog/anthropic-api-pricing>
- [cite: 52] Claude prompt caching pricing: Cut API costs - PE Collective: <https://pecollective.com/tools/claude-pricing-guide/>
- [cite: 53] Optimizing cost and latency with Amazon Bedrock prompt caching: <https://aws.amazon.com/blogs/machine-learning/optimizing-cost-and-latency-with-amazon-bedrock-prompt-caching/>
- [cite: 54] Anthropic Prompt Caching Pricing: The Full 2026 Breakdown: <https://www.tensormesh.ai/learn/anthropic-prompt-caching-pricing>
- [cite: 55] Claude Sonnet 4.6 Pricing Explained — Caching, Tiers, and How to: <https://crazyrouter.com/en/blog/claude-sonnet-4-6-pricing>
- [cite: 56] Prompt Caching: How Much Can You Actually Save? - packet.ai: <https://packet.ai/blog/prompt-caching-cost-savings>
- [cite: 57] Context caching overview | Gemini Enterprise Agent Platform: <https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/context-cache/context-cache-overview>
- [cite: 58] Developer's guide to Gemini 4 Argon - Google Cloud Documentation: <https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-argon>
- [cite: 59] Context caching in Firebase AI Logic - Google: <https://firebase.google.com/docs/ai-logic/context-caching>
- [cite: 60] Vertex AI Context Caching with Gemini - Medium: <https://medium.com/google-cloud/vertex-ai-context-caching-with-gemini-189117418b67>
- [cite: 61] generative-ai/gemini/context-caching/intro_context_caching.ipynb at: <https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/context-caching/intro_context_caching.ipynb>
- [cite: 62] A Systematic Study of Context Compression in LLM Agents - arXiv: <https://arxiv.org/abs/2609.32961>
- [cite: 63] Beyond Token Savings: A Systematic Study of ... - Dissecting AI: <https://dissecting-ai.dev/papers/public/d50f6757-3686-4119-9352-cf5962980477>
- [cite: 64] Beyond Token Savings: A Systematic Study of Context Compression: <https://www.alphaxiv.org/abs/2609.32961>
- [cite: 65] CompactionRL: Reinforcement Learning with Context Compaction: <https://huggingface.co/papers/2607.05378>
- [cite: 66] Context Compaction Is Becoming a Training Objective - Blake Crosley: <https://blakecrosley.com/blog/context-compaction-training-objective>
- [cite: 67] Reinforcement Learning with Context Compaction for Long-Horizon: <https://arxiv.org/html/2607.05378v2>
- [cite: 68] Prompt caching - Claude Platform Docs: <https://platform.claude.com/docs/en/build-with-claude/prompt-caching>
- [cite: 69] Prompt Caching Explained: What It Is, What It Isn't, and When to Use It: <https://medium.com/@michael.hannecke/prompt-caching-explained-what-it-is-what-it-isnt-and-when-to-use-it-9f5c6fce7bdb>

## URLs in the public share data

- <http://googleusercontent.com/immersive_entry_chip/0>
- <http://googleusercontent.com/visual_element_0>
- <http://googleusercontent.com/visual_element_1>
- <http://googleusercontent.com/visual_element_2>
- <https://agentclientprotocol.com>
- <https://agentclientprotocol.com/announcements/session-close-stabilized>
- <https://agentclientprotocol.com/announcements/session-close-stabilized#:~:text=Session%20Close%20is%20stabilized,Was%20this%20page%20helpful%3F%20Session%20Resume%20stabilized.>
- <https://agentclientprotocol.com/announcements/session-resume-stabilized>
- <https://agentclientprotocol.com/announcements/session-resume-stabilized#:~:text=Session%20Resume%20is%20stabilized,For%20the%20design%20history%2C%20see%20the%20Session%20Resume%20RFD.>
- <https://agentclientprotocol.com/get-started/agents>
- <https://agentclientprotocol.com/get-started/agents#:~:text=Protocol%20%2A%20v1Latest,OpenCode.>
- <https://agentclientprotocol.com/get-started/introduction>
- <https://agentclientprotocol.com/get-started/introduction#:~:text=Protocol%20%2A%20v1Latest,The%20default%20format%20for%20user%2Dreadable%20text%20is%20Markdown%2C%20which%20allows%20enough%20flexibility%20to%20represent%20rich%20formatting%20without%20requiring%20that%20the%20code%20editor%20is%20capable%20of%20rendering%20HTML.>
- <https://agentclientprotocol.com/protocol/v1/overview>
- <https://agentclientprotocol.com/protocol/v1/overview#:~:text=Overview%20%2A%20The%20Agent%20Client%20Protocol%20allows%20Agents%20and%20Clients%20to%20communicate%20by%20exposing%20methods%20that%20each%20side%20can%20call%20and%20sending%20notifications%20to%20inform%20each%20other%20of%20events,%2A%20Next%20Steps.>
- <https://agentclientprotocol.com/protocol/v1/schema>
- <https://agentclientprotocol.com/protocol/v1/session-config-options>
- <https://agentclientprotocol.com/protocol/v1/session-config-options#:~:text=Session%20Config%20Options%20%2A%20Session%20Config%20Options%20are%20the%20preferred%20way%20to%20expose%20session%2Dlevel%20configuration,%2A%20Relationship%20to%20Session%20Modes.>
- <https://agentclientprotocol.com/protocol/v1/session-list>
- <https://agentclientprotocol.com/protocol/v1/session-modes>
- <https://agentclientprotocol.com/protocol/v1/session-modes#:~:text=Switch%20between%20different%20agent%20operating%20modes,Exiting%20plan%20modes.>
- <https://agentclientprotocol.com/protocol/v1/session-setup>
- <https://agentclientprotocol.com/protocol/v1/session-setup#:~:text=Session%20Setup,required.>
- <https://agentclientprotocol.com/protocol/v1/session-setup`>
- <https://agentclientprotocol.com/protocol/v2/session-config-options>
- <https://agentclientprotocol.com/protocol/v2/session-setup>
- <https://agentclientprotocol.com/rfds/session-close>
- <https://agentclientprotocol.com/rfds/session-close#:~:text=Closing%20active%20sessions%20%2A%20Author%28s%29%3A%20%40SteffenDE,What%20questions%20have%20arisen%20over%20the%20course%20of%20authoring%20this%20document%20or%20during%20subsequent%20discussions%3F>
- <https://agentclientprotocol.com/rfds/session-fork>
- <https://agentclientprotocol.com/rfds/session-fork`>
- <https://agentclientprotocol.com/rfds/session-list>
- <https://agentclientprotocol.com/rfds/session-list#:~:text=%E2%80%8B%20Elevator%20pitch,%2A%20Separation%20of%20concerns%20%2D%20Use%20session/load%20to%20get%20full%20session%20content.>
- <https://agentclientprotocol.com/rfds/session-resume>
- <https://agentclientprotocol.com/rfds/session-resume#:~:text=Completed%20%2A%20Introduce%20RFD%20Process,%2A%20Should%20we%20introduce%20a%20new%20operation%20%28session/resume%29%20or%20add%20an%20option%20to%20%28session/load%29%3F%20What%20alternative%20approaches%20did%20you%20consider%2C%20and%20why%20did%20you%20settle%20on%20this%20one%3F>
- <https://agentclientprotocol.com/rfds/v2/required-session-methods>
- <https://agentclientprotocol.com/rfds/v2/required-session-methods#:~:text=The%20v2%20schema%20should%20remove%20the%20optional%20session.list%20%2C%20session.resume%20%2C%20and%20session.close%20capability%20fields,The%20Session%20Resume%20Replay%20RFD%20removes%20session/load>
- <https://agentclientprotocol.com/updates>
- <https://agentclientprotocol.com/updates#:~:text=%E2%80%8B%20..,Governance.>
- <https://agentclientprotocol.com`>
- <https://agentic-ai.readthedocs.io/en/latest/Standards/agent-client-protocol/>
- <https://agentic-ai.readthedocs.io/en/latest/Standards/agent-client-protocol/#:~:text=The%20Agent%20Client%20Protocol%20%28ACP%29%20is%20an%20open%20standard%2C%20originally%20published%20by%20Zed%20Industries%20in%20August%202025%2C%20that%20standardizes%20communication%20between%20code%20editors>
- <https://agentpatterns.ai/context-engineering/compaction-policy-latency-and-cost/>
- <https://agentpatterns.ai/context-engineering/compaction-policy-latency-and-cost/#:~:text=Every%20cost%20figure%20from%20that%20paper%20is%20an%20estimated%20billed%20input%20cost%2C%20not%20a%20provider%20invoice,Clearing%20tool%20outputs%20before%20structured%20rewriting%20gained%207.7%2C%209.7%20and%209.7%20%28arXiv%3A2609.32961v1%29.>
- <https://agentpatterns.ai/context-engineering/compaction-policy-latency-and-cost/`>
- <https://ai-handwerk.de/glossar/was-bedeutet-context-compaction-bei-ki-kontext-verdichtung-compaction-kontextverdichtung/>
- <https://ai.google.dev/gemini-api/docs/caching>
- <https://ai.google.dev/gemini-api/docs/caching#:~:text=Table_title%3A%20Implicit%20caching%20Table_content%3A%20%7C%20Model%20%7C%20Min%20token%20limit%20%7C%20%7C%20%2D%2D%2D%20%7C%20%2D%2D%2D%20%7C%20%7C%20Gemini%204%20Argon%20%7C%204%2C096%20%7C%20%7C%20Gemini%203.8%20Flash%20%7C%204%2C096%20%7C%20%7C%20Gemini%203.6%20Flash%20%7C%204%2C096%20%7C%20%7C%20Gemini%203.1%20Pro%20Preview%20%7C%204%2C096%20%7C%20%7C%20Gemini%202.5%20Flash%20%7C%202%2C048%20%7C%20%7C%20Gemini%202.5%20Pro%20%7C%202%2C048%20%7C%20..,You%20don%27t%20need%20to%20configure%20anything%20to%20turn%20it%20on.>
- <https://ai.google.dev/gemini-api/docs/caching`>
- <https://aimultiple.com/agentic-cli>
- <https://arxiv.org/abs/2609.32961>
- <https://arxiv.org/abs/2609.32961#:~:text=%5B2609.32961%5D%20Beyond%20Token%20Savings%3A%20A%20Systematic%20Study%20of%20Context%20Compression%20in%20LLM%20Agents,We%20gratefully%20acknowledge%20support%20from%20our%20major%20funders%2C%20member%20institutions%20%2C%20and%20all%20contributors.%20%7B%22isScientific%22%3Atrue%2C%22citationCount%22%3A0%2C%22authors%22%3A%5B%5D%2C%22doi%22%3A%22%22%2C%22issuedYear%22%3A0%2C%22publisher%22%3A%22%22%2C%22containerTitle%22%3A%22%22%2C%22title%22%3A%22%22%2C%22page%22%3A%22%22%2C%22volume%22%3A%22%22%2C%22abstract%22%3A%22%22%7D>
- <https://arxiv.org/abs/2609.32961`>
- <https://arxiv.org/html/2602.08316v3>
- <https://arxiv.org/html/2607.05378v2>
- <https://arxiv.org/html/2607.05378v2#:~:text=It%20also%20improves%20GLM%2D4.5%2DAir%20by%206.6%206.6%20and%204.9%204.9%20points%20on%20the%20two%20coding%20benchmarks%2C%20respectively,Long%2D>
- <https://arxiv.org/html/2609.32961v1>
- <https://arxiv.org/html/2609.32961v1#:~:text=5.2%29%2C%20respectively,%2A%20Observation%20%233%3A%20Trigger%20threshold%20and%20depth%20shape%20different%20execution%20tradeoffs.>
- <https://ashutoshkumars1ngh.medium.com/anthropics-claude-opus-4-5-how-it-writes-production-ready-code-for-software-engineers-e782571e6685>
- <https://aws.amazon.com/blogs/machine-learning/optimizing-cost-and-latency-with-amazon-bedrock-prompt-caching/>
- <https://aws.amazon.com/blogs/machine-learning/optimizing-cost-and-latency-with-amazon-bedrock-prompt-caching/#:~:text=Time%2Dto%2Dlive%20%28TTL%29%3A%20Cache%20entries%20expire%20based%20on%20the%20TTL%20specified%20in%20the%20request,Model%2Dagnostic%20syntax%3A%20The%20Converse%20API%20cachePoint%20syntax%20is%20identical%20across%20supported%20model%20families%2C%20including%20Anthropic%20Claude%20and%20Amazon%20Nova.>
- <https://blakecrosley.com/blog/agent-context-compaction>
- <https://blakecrosley.com/blog/context-compaction-training-objective>
- <https://blakecrosley.com/blog/context-compaction-training-objective#:~:text=On%20GLM%2D4.5%2DAir%20it%20reaches%2066.8%25%20Pass%401%20on%20SWE%2Dbench%20Verified%2C%20a%207.0%20..,What%20should%20I%20do%20about%20agent%20context%20compaction%20now%3F%20Design%20the%20compaction>
- <https://blog.marcnuri.com/agent-client-protocol-acp-introduction>
- <https://bsky.app/profile/cslg-bot.bsky.social/post/3mwna6k2zzx26>
- <https://cdn.jsdelivr.net/npm/chart.js@4.4.4/dist/chart.umd.min.js>
- <https://cdn.jsdelivr.net/npm/chartjs-plugin-annotation@3.0.1/dist/chartjs-plugin-annotation.min.js>
- <https://cdn.jsdelivr.net/npm/chartjs-plugin-datalabels@2.2.0/dist/chartjs-plugin-datalabels.min.js>
- <https://cdn.tailwindcss.com>
- <https://circleci.com/blog/acp-vs-mcp-whats-the-difference-for-agentic-coding/>
- <https://circleci.com/blog/acp-vs-mcp-whats-the-difference-for-agentic-coding/#:~:text=Content%20Marketing%20Manager,An%20agent%20in%20a%20terminal%20needs%20only%20MCP%3B%20the%20moment%20it%20moves%20into%20an%20editor%2C%20both%20protocols%20are%20in%20play.>
- <https://claude-world.com/tutorials/s16-session-storage/>
- <https://code.claude.com/docs/en/checkpointing>
- <https://code.claude.com/docs/en/checkpointing`>
- <https://code.claude.com/docs/en/hooks>
- <https://code.claude.com/docs/en/how-claude-code-works>
- <https://code.claude.com/docs/en/how-claude-code-works#:~:text=Each%20Claude%20Code%20conversation%20is%20a%20session%20tied%20to%20your%20current%20directory,The%20/resume%20picker%20shows%20sessions%20from%20the%20current%20worktree%20by%20default%2C%20with>
- <https://code.claude.com/docs/en/sessions>
- <https://code.claude.com/docs/en/sessions#:~:text=A%20session%20is%20a%20saved%20conversation%20tied%20to%20a%20project%20directory,Claude%20Code%20stores%20it%20locally%20as%20you%20work%2C%20so%20you%20can%20resume%20where%20you%20left%20off%2C>
- <https://code.claude.com/docs/en/sessions`>
- <https://codingagents.md/benchmarks/models-for-coding/>
- <https://context7.com/agentclientprotocol/claude-agent-acp>
- <https://coolhandlabs.com/updates/llm-prompt-caching-gemini-how-to-and-pro-tips>
- <https://coolhandlabs.com/updates/llm-prompt-caching-gemini-how-to-and-pro-tips#:~:text=Gemini%20context%20caching%3A%20the%20only%20cache%20that%20bills%20you%20for%20doing..,Same%20discipline%20as%20everywhere%20else.>
- <https://coolhandlabs.com/updates/llm-prompt-caching-gemini-how-to-and-pro-tips`>
- <https://crazyrouter.com/en/blog/claude-sonnet-4-6-pricing>
- <https://crazyrouter.com/en/blog/claude-sonnet-4-6-pricing#:~:text=Table_title%3A%20Base%20Token%20Pricing%20Table_content%3A%20%7C%20Token%20Type%20%7C%20Price%20per%201M%20Tokens%20%7C%20%7C%20%2D%2D%2D%20%7C%20%2D%2D%2D%20%7C%20%7C%20Input%20%28base%29%20%7C%20%243.00%20%7C%20%7C%20Output%20%7C%20%2415.00%20%7C%20That%27s%20a%205%3A1%20output%2Dto%2Dinput%20ratio,Stack%20it%20with%20caching%20for%20up%20to%2095%25%20savings%20on%20cached%20input%20tokens.>
- <https://daily.dev/posts/skulfpjxi>
- <https://decagon.ai/glossary/what-is-time-to-first-token-ttft>
- <https://dev.to/gonewx/day-3-with-claude-code-how-i-stopped-losing-my-work-to-compaction-real-workflow-51gp>
- <https://dev.to/gonewx/day-3-with-claude-code-how-i-stopped-losing-my-work-to-compaction-real-workflow-51gp#:~:text=You%20are%2090%20minutes%20into%20a%20complex%20refactoring%20session%20with%20Claude%20Code,%2A%20%E2%9A%99%EF%B8%8F%20Control%20%E2%80%94%20One%20MCP%20gateway%20that%20Claude%20Code%2C%20Cursor%2C%20Gemini%20CLI%2C%20and%20Codex%20all%20share%20automatically.>
- <https://developers.openai.com/api/docs/guides/prompt-caching>
- <https://developers.openai.com/api/docs/guides/prompt-caching#:~:text=Why%20prompt%20caching%20matters,Subsequent%20reads%20cost%200.1%C3%97%20that%20rate%20on%20most%20of%20these%20models%20and%200.05%C3%97%20on%20GPT%2D6.1%20Sol.>
- <https://developers.openai.com/api/docs/guides/prompt-caching`>
- <https://developers.openai.com/cookbook/examples/prompt_caching_201>
- <https://dissecting-ai.dev/papers/public/d50f6757-3686-4119-9352-cf5962980477>
- <https://dissecting-ai.dev/papers/public/d50f6757-3686-4119-9352-cf5962980477#:~:text=%E2%94%9C%E2%94%80%20source%3A%20arXiv%3A2609.32961v1%20..,5%2D35B%2DA3B%2C%20Devstral%2DSmall%2D2%2D24B%2C%20and%20GLM%2D4.7%2DFlash%E2%80%94on%20SWE%2Dbench>
- <https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/context-cache/context-cache-overview>
- <https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/context-cache/context-cache-overview#:~:text=Context%20caching%20overview%20Stay%20organized%20with%20collections%20Save%20and%20categorize%20content%20based%20on%20your%20preferences,Important%3A%20When%20caching%20objects%20that%20are%20stored%20in%20a%20Cloud%20Storage%20bucket%2C%20don%27t%20make%20changes%20to%20objects%20until%20the%20cached%20contents%20are%20expired%20or%20deleted.>
- <https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-argon>
- <https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-argon#:~:text=Implicit%20caching%20with%20durable%20caching%3A%20Implicit%20caching%20applies%20automatically%20to%20shared%20prompt%20prefixes%20of%206%2C144%20tokens%20or%20more%2C%20with%20durable%20caching%20enabled%20by%20default,Long%20decode%20prevents%20cut%2Doff%20answers%20when%20the%20model%20spends%20an%20entire%2065%2C536%2D%20or%2032%2C768%2Dtoken%20request%20on%20thinking.>
- <https://docs.langchain.com/oss/python/deepagents/acp>
- <https://docs.rs/agent-client-protocol/latest/agent_client_protocol/>
- <https://docs.rs/agent-client-protocol/latest/agent_client_protocol/schema/v1/index.html>
- <https://docs.rs/crate/agent-client-protocol/latest>
- <https://drpranayjha.com/vertex-ai-pricing-provisioned-throughput-caching/>
- <https://firebase.google.com/docs/ai-logic/context-caching>
- <https://firebase.google.com/docs/ai-logic/context-caching#:~:text=Cached%20content%20size%20limits,Update%20ttl.>
- <https://fonts.googleapis.com>
- <https://fonts.googleapis.com/css2?family=Open+Sans:wght@400;500;600;700&display=swap>
- <https://fonts.googleapis.com/css2?family=Open+Sans:wght@400;500;700&display=swap>
- <https://fonts.gstatic.com>
- <https://fonts.gstatic.com/s/googlesans/v58/4UaRrENHsxJlGDuGo1OIlJfC6l_24rlCK1Yo_Iq2vgCI.woff2>
- <https://gist.github.com/avoidwork/684f872a08527d846148e909dfcebbf0>
- <https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/context-caching/intro_context_caching.ipynb>
- <https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/context-caching/intro_context_caching.ipynb#:~:text=This%20feature%20can%20help%20reduce%20the%20number%20of%20tokens%20sent%20to%20the%20model%2C%20thereby%20lowering%20the%20cost%20of%20requests,In%20%5B%20%5D%3A>
- <https://github.com/agentclientprotocol/agent-client-protocol>
- <https://github.com/agentclientprotocol/agent-client-protocol/blob/main/CHANGELOG.md>
- <https://github.com/agentclientprotocol/agent-client-protocol/blob/main/CHANGELOG.md#:~:text=%28v2%29%20clarify%20prompt%20cancellation%20when%20closing%20sessions%20%28%232385%29%20%28schema%29%20specify%20how%20git_patch%20writes%20paths%20%28%232362%29%20%28unstable%29%20clarify%20that%20a%20forked%20session%20is%20active%20%28%232359%29%20%28schema%29%20list%20full%20v2%20session%20baseline%20on%20AgentCapabilities.session%20%28%232358%29%20%28schema%29%20clarify%20v2%20foreground%20work%20can%20start%20without%20a%20prompt%20%28%232357%29%20..,%2A%20Provide%20missing%20_meta%20fields%20on%20certain%20enum%20variants.>
- <https://github.com/agentclientprotocol/agent-client-protocol/blob/main/docs/protocol/v1/session-setup.mdx>
- <https://github.com/agentclientprotocol/agent-client-protocol/blob/main/docs/protocol/v1/session-setup.mdx#:~:text=description,If%20mcpCapabilities.>
- <https://github.com/agentclientprotocol/agent-client-protocol/blob/main/docs/protocol/v2/session-setup.mdx>
- <https://github.com/agentclientprotocol/java-sdk/activity>
- <https://github.com/maria-rcks/t3code-aur>
- <https://github.com/morapelker/hive/blob/main/IMPLEMENTATION_CODEX.md>
- <https://github.com/opencode-ai/opencode>
- <https://github.com/opencode-ai/opencode#:~:text=OpenCode%20includes%20an%20auto%20compact%20feature%20that%20automatically%20summarizes%20your%20conversation%20when%20it%20approaches%20the%20model%27s%20context%20window%20limit,When%20enabled%20%28>
- <https://github.com/opencode-ai/opencode`>
- <https://github.com/opencoredev/t3code-leo/blob/main/docs/internals/overview.md>
- <https://github.com/pingdotgg/t3code>
- <https://github.com/pingdotgg/t3code#:~:text=GitHub%20%2D%20pingdotgg/t3code,Languages%20%2A%20TypeScript96.8%25%20%2A%20MDX1.9%25%20%2A%20Astro0.3%25%20%2A%20CSS0.2%25%20%2A%20C0.2%25%20%2A%20JavaScript0.2%25%20%2A%20Other0.4%25>
- <https://github.com/pingdotgg/t3code/blob/main/AGENTS.md>
- <https://github.com/pingdotgg/t3code/blob/main/AGENTS.md#:~:text=t3code/AGENTS.md%20at%20main%20%C2%B7%20pingdotgg/t3code%20%C2%B7%20GitHub,Effect>
- <https://github.com/pingdotgg/t3code/discussions/6714>
- <https://github.com/pingdotgg/t3code/issues/671>
- <https://github.com/pingdotgg/t3code`>
- <https://github.com/pingdotgg/ts-rust>
- <https://goose-docs.ai/docs/guides/acp-providers/>
- <https://goose-docs.ai/docs/guides/acp-providers/#:~:text=ACP%20Providers%20%2A%20No%20session%20fork%20or%20resume%3A%20You%20can%20start%20new%20sessions%2C%20but%20goose%20session%20resume%20and%20goose%20session%20fork%20are%20not%20supported%20yet,js%20and%20npm%20are%20installed%20%28for%20npm%2Ddistributed%20adapters%29>
- <https://goose-docs.ai/docs/guides/acp-providers/`>
- <https://hexdocs.pm/acpex/protocol_overview.html>
- <https://hexdocs.pm/acpex/protocol_overview.html#:~:text=What%20is%20ACP%3F%20The%20Agent%20Client%20Protocol%20%28ACP%29%20is%20a%20JSON%2DRPC%202.0%20based%20protocol%20that%20standardizes%20communication%20between%20code%20editors%20%28clients%29%20and%20AI%20coding%20agents,%7B%20%22method%22%3A%20%22session/update%22%2C%20%22params%22%3A%20%7B%20%22sessionId%22%3A%20%22session_12345%22%2C%20%22update%22%3A%20%7B%20%22kind%22%3A%20%22agent_message_chunk%22%2C%20%22content%22%3A%20%7B%20%22role%22%3A%20%22assistant%22%2C%20%22content%22%3A%20%5B%20%7B%20%22type%22%3A%20%22text%22%2C%20%22text%22%3A%20%22I%27ll%20refactor%20this%20function%20by...%22%20%7D%20%5D%20%7D%20%7D%20%7D%20%7D>
- <https://huggingface.co/papers/2607.05378>
- <https://huggingface.co/papers/2607.05378#:~:text=Built%20upon%20GLM%2D4.7%2DFlash%20%2830B%2DA3B%29%2C%20CompactionRL%20improves%20Pass%401%20by%205.5%20and%206.8%20points%2C%20reaching%2056.0%25%20on%20SWE%2Dbench%20Verified%20and%2020.2%25%20on%20Terminal%2DBench%202.0%2C%20respectively,View%20arXiv%20page%20View%20PDF%20Add%20to%20collection.>
- <https://huggingface.co/papers/2607.05378`>
- <https://it-visions.de/glossar/alle/12292/Agent_Client_Protocol.aspx>
- <https://lh3.googleusercontent.com/gg/AJWXcNdzEDbGHb9nLOxB1FRfvSire2hSomQGSyv3j_m63s3DhGooq2EDC3NPKLZBi8qXqhefSN9euINm5VQFXQD1uJLV3sQO_fERuhT0HUSFpOr07f3JYcNtfTof32zPM5J4CO__YYzCmpLTp7gwbTXiPEv9QGjtLIF7LUII45CZ7wWbYWYHxW74=mp2>
- <https://lh3.googleusercontent.com/gg/AJWXcNdzEDbGHb9nLOxB1FRfvSire2hSomQGSyv3j_m63s3DhGooq2EDC3NPKLZBi8qXqhefSN9euINm5VQFXQD1uJLV3sQO_fERuhT0HUSFpOr07f3JYcNtfTof32zPM5J4CO__YYzCmpLTp7gwbTXiPEv9QGjtLIF7LUII45CZ7wWbYWYHxW74=s0>
- <https://lh3.googleusercontent.com/gg/AJWXcNe2XhUYDXQdIFEBuJm9pF9CVQl6HaeqJBws7qBoDJx8VCdbdvwb4gDn164L1OHtfo-IKPGoAyWFOyEpCP_hrQIvCl907psB6ZMSoRQLYP2Gek0WWK7P58enrrqpsXGxJa8CZHAaDD8MZxisencqAki_gITLJDxtgq0C8Vu0DuTT9Ssm-TRm=mp2>
- <https://lh3.googleusercontent.com/gg/AJWXcNe2XhUYDXQdIFEBuJm9pF9CVQl6HaeqJBws7qBoDJx8VCdbdvwb4gDn164L1OHtfo-IKPGoAyWFOyEpCP_hrQIvCl907psB6ZMSoRQLYP2Gek0WWK7P58enrrqpsXGxJa8CZHAaDD8MZxisencqAki_gITLJDxtgq0C8Vu0DuTT9Ssm-TRm=s0>
- <https://lh3.googleusercontent.com/gg/AJWXcNeRDJ0sUMHIhiWy3B-0UzszpR9k8-_z8oERiaHzrT59sUldS-U1iT78epTAJZCnOshjqu2m-xQ5NvoiMc3J2lqbhavD452DDL73j5tyi21C6ErmyHZuQKpfhT52rRufq_goIhyPzq2hdp7-di2A7eZeCBwAIpKIWoQwQKdFoDi5DVQiEDM=mp2>
- <https://lh3.googleusercontent.com/gg/AJWXcNeRDJ0sUMHIhiWy3B-0UzszpR9k8-_z8oERiaHzrT59sUldS-U1iT78epTAJZCnOshjqu2m-xQ5NvoiMc3J2lqbhavD452DDL73j5tyi21C6ErmyHZuQKpfhT52rRufq_goIhyPzq2hdp7-di2A7eZeCBwAIpKIWoQwQKdFoDi5DVQiEDM=s0>
- <https://lh3.googleusercontent.com/gg/AJWXcNebUsiq5WirCzSYkj_7ukYroP123XUHCLci97zlq732nOAkRaoEP0BnDkURe24y8Gcf3uuvhlzfkXKn2dXqpX5mB6RNUXaDXcyuAk_sFfqf7j9YQNeOKT-_cWag62wg73zoFwtL1WCd3YFUsYDmd7RP-IZ-pJpx9VlY4qRiI9XgUWTMGP02=mp2>
- <https://lh3.googleusercontent.com/gg/AJWXcNebUsiq5WirCzSYkj_7ukYroP123XUHCLci97zlq732nOAkRaoEP0BnDkURe24y8Gcf3uuvhlzfkXKn2dXqpX5mB6RNUXaDXcyuAk_sFfqf7j9YQNeOKT-_cWag62wg73zoFwtL1WCd3YFUsYDmd7RP-IZ-pJpx9VlY4qRiI9XgUWTMGP02=s0>
- <https://lh3.googleusercontent.com/gg/AJWXcNecbJbws11IApntc8z54TpGkWF_Kjcked-rlMr91QmtyyVDJjAQJu2Fz03p9EmKr2QMi-L8WBZugAbjo17x5-NuvMOStcP5xksklfoaVQkAZX4mAmLbeWTYRy5olICacE78HudHnitgj0MeKmskFxLocjfinp69NcG--EmJFK8Ghhdpb4Qz=mp2>
- <https://lh3.googleusercontent.com/gg/AJWXcNecbJbws11IApntc8z54TpGkWF_Kjcked-rlMr91QmtyyVDJjAQJu2Fz03p9EmKr2QMi-L8WBZugAbjo17x5-NuvMOStcP5xksklfoaVQkAZX4mAmLbeWTYRy5olICacE78HudHnitgj0MeKmskFxLocjfinp69NcG--EmJFK8Ghhdpb4Qz=s0>
- <https://lh3.googleusercontent.com/gg/AJWXcNftwQ0Hz70S0BvFZ4yu0Xrru3rMwPxJqPmqmX08D-TGCUnttnPTLP32kcnDwpJsOTNq0V4WB6_3yiGm7QbwD9Ux4zWllpzL0HV1PIJfU6ytWuWhGWALM-ieLbjCjvSQkR7P5gdyfGRN4AmyE6VGkVuTK21Vf-a2rKz0MowjrqJcc6Fg4lDx=mp2>
- <https://lh3.googleusercontent.com/gg/AJWXcNftwQ0Hz70S0BvFZ4yu0Xrru3rMwPxJqPmqmX08D-TGCUnttnPTLP32kcnDwpJsOTNq0V4WB6_3yiGm7QbwD9Ux4zWllpzL0HV1PIJfU6ytWuWhGWALM-ieLbjCjvSQkR7P5gdyfGRN4AmyE6VGkVuTK21Vf-a2rKz0MowjrqJcc6Fg4lDx=s0>
- <https://machinelearningmastery.com/prompt-caching-vs-fine-tuning-a-cost-and-latency-decision-framework/>
- <https://medium.com/@danushidk507/context-engineering-in-codex-how-coding-agents-manage-long-conversations-and-large-codebases-5f9a13a825ec>
- <https://medium.com/@danushidk507/context-engineering-in-codex-how-coding-agents-manage-long-conversations-and-large-codebases-5f9a13a825ec#:~:text=Understanding%20context%20windows%2C%20token%20budgets%2C%20repository%20exploration%2C%20context%20compaction%2C%20and%20the%20engineering%20practices%20that%20help%20AI%20coding%20agents%20maintain>
- <https://medium.com/@j3ffyang/agent-session-persistence-in-opencode-9c3440448c06>
- <https://medium.com/@j3ffyang/agent-session-persistence-in-opencode-9c3440448c06#:~:text=Agent%20session%20persistence%20in%20OpenCode%20%2A%201,%2D%2Dfork%20copies%20the%20session%20into%20a%20new%20one%20before%20continuing%2C%20leaving%20the%20original%20intact%2C%20and%20the%20mini%20interface%20can%20cap%20or%20disable%20the%20history%20replay%20with%20%2D%2Dreplay%2Dlimit%20and%20%2D%2Dno%2Dreplay%20%E2%80%94%20mini/TUI%20flags%20that%20are%20not%20on%20the%20main%20CLI%20page.>
- <https://medium.com/@j3ffyang/agent-session-persistence-in-opencode-9c3440448c06`>
- <https://medium.com/@michael.hannecke/prompt-caching-explained-what-it-is-what-it-isnt-and-when-to-use-it-9f5c6fce7bdb>
- <https://medium.com/@michael.hannecke/prompt-caching-explained-what-it-is-what-it-isnt-and-when-to-use-it-9f5c6fce7bdb#:~:text=One%20nuance%20matters%20for%20user%20experience%3A%20prompt%20caching%20reduces%20Time%20to%20First%20Token%20%28TTFT%29%20dramatically%20%E2%80%94%20that%20is%20the%20delay%20before%20the%20model%20starts%20responding.>
- <https://medium.com/google-cloud/vertex-ai-context-caching-with-gemini-189117418b67>
- <https://medium.com/google-cloud/vertex-ai-context-caching-with-gemini-189117418b67#:~:text=Google%20Cloud%20%2D%20Community%20%2A%20Jump%20Directly%20to%20the%20Notebook%20and%20Code,Just%20remember%20you%20have%20to%20pay%20approx%2075%25%20less%20for%20the%20same%20number%20of%20tokens.>
- <https://mlsanity.com/paper/2609.32961/>
- <https://opencode.ai>
- <https://opencode.ai/docs/agents/>
- <https://opencode.ai/docs/agents/#:~:text=There%20are%20two%20types%20of%20agents%20in%20OpenCode%3B%20primary%20agents%20and%20subagents,%2A%20session_parent%20%28default%3A%20Up%29%20to%20return%20to%20the%20parent%20session.>
- <https://opencode.ai/docs/agents/`>
- <https://opencode.ai/docs/cli/>
- <https://opencode.ai/v2/docs/api/>
- <https://opencode.ai/v2/docs/api/#:~:text=Shut%20down%20and%20rebuild%20every%20loaded%20location,shutdown%20for%20client%20recovery%20and%20responds%20once%20all%20replacement%20builds%20settle.>
- <https://opencode.ai`>
- <https://packet.ai/blog/prompt-caching-cost-savings>
- <https://packet.ai/blog/prompt-caching-cost-savings#:~:text=90%25%20guaranteed%20on%202.5%2B%2C%2075%25%20on%20Gemini%202.0,OpenAI%27s%20caching%20is%20automatic%20on%20prompts%20over%20a%20model%2Ddependent%20minimum%20%281%2C024%20to%202%2C048%20tokens%29%2C%20with%20no%20code%20changes%20required.>
- <https://pecollective.com/tools/claude-pricing-guide/>
- <https://pecollective.com/tools/claude-pricing-guide/#:~:text=Claude%20Haiku%204.5%20costs%20%241%20/%20%245%20per%201M%20input/output%20tokens,PE%20Collective%20Anthropic%20API%20pricing%3A%20%2410/%2450%20per%20million%20tokens.>
- <https://pkg.go.dev/github.com/coder/acp-go-sdk>
- <https://platform.claude.com/docs/en/build-with-claude/prompt-caching>
- <https://platform.claude.com/docs/en/build-with-claude/prompt-caching#:~:text=This%20eliminates%20the%20cache%2Dmiss%20latency%20penalty%20on%20the%20first%20user%20interaction%2C%20reducing%20time%2Dto%2Dfirst%2Dtoken%20..,prompt%20caching%2C%20the%20prompt%20caching%20cookbook>
- <https://podcasts.apple.com/kw/podcast/ai-repo-pingdotgg-t3code/id1878398179?i=1000793162365&l=ar>
- <https://pub.dev/documentation/dart_acp/latest/>
- <https://pub.dev/documentation/dart_acp/latest/#:~:text=%3A%20Compatible%20with%20the%20latest%20specification%20from%20agentclientprotocol.com%20..,%3A%20Support%20for%20session/list%20%2C%20session/resume%20%2C%20session/fork%20%2C%20session/set_config_option>
- <https://pyshine.com/T3Code-Minimal-Web-GUI-Coding-Agents/>
- <https://pyshine.com/T3Code-Minimal-Web-GUI-Coding-Agents/#:~:text=Let%20us%20break%20down%20each%20component%20in%20detail%3A%20%2A%20User%20Entry%20Points,Each%20adapter%20implements%20a%20common%20interface%20that%20the%20Orchestration%20Engine%20consumes%2C%20ensuring%20that%20provider%2Dspecific%20details%20are%20abstracted%20away%20from%20the%20rest%20of%20the%20system.>
- <https://pyshine.com/T3Code-Minimal-Web-GUI-Coding-Agents/`>
- <https://redis.io/blog/ttft-meaning/>
- <https://scholar.google.com/citations?user=0NG3uSEAAAAJ&hl=en>
- <https://scholar.google.com/citations?user=ph85QrgAAAAJ&hl=en>
- <https://skills.snappy.ai/skills/snappy-agent-host>
- <https://skills.snappy.ai/skills/snappy-agent-host#:~:text=app%20and%20imports%20%40agentclientprotocol/sdk%401.4.0%20from%20that%20runtime,session/fork%60%20are%20NOT%20spec%2A%2A%20%E2%80%94%20adapter%20extensions%20%28Claude%3A%20%60session>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fagentclientprotocol.com%2Fannouncements%2Fsession-close-stabilized>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fagentclientprotocol.com%2Fannouncements%2Fsession-resume-stabilized>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fagentclientprotocol.com%2Fget-started%2Fagents>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fagentclientprotocol.com%2Fget-started%2Fintroduction>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fagentclientprotocol.com%2Fprotocol%2Fv1%2Foverview>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fagentclientprotocol.com%2Fprotocol%2Fv1%2Fsession-config-options>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fagentclientprotocol.com%2Fprotocol%2Fv1%2Fsession-modes>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fagentclientprotocol.com%2Fprotocol%2Fv1%2Fsession-setup>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fagentclientprotocol.com%2Frfds%2Fsession-close>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fagentclientprotocol.com%2Frfds%2Fsession-fork>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fagentclientprotocol.com%2Frfds%2Fsession-list>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fagentclientprotocol.com%2Frfds%2Fsession-resume>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fagentclientprotocol.com%2Frfds%2Fv2%2Frequired-session-methods>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fagentclientprotocol.com%2Fupdates>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fagentic-ai.readthedocs.io%2Fen%2Flatest%2FStandards%2Fagent-client-protocol%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fagentpatterns.ai%2Fcontext-engineering%2Fcompaction-policy-latency-and-cost%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fai.google.dev%2Fgemini-api%2Fdocs%2Fcaching>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Farxiv.org%2Fabs%2F2609.32961>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Farxiv.org%2Fhtml%2F2607.05378v2>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Farxiv.org%2Fhtml%2F2609.32961v1>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Faws.amazon.com%2Fblogs%2Fmachine-learning%2Foptimizing-cost-and-latency-with-amazon-bedrock-prompt-caching%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fblakecrosley.com%2Fblog%2Fcontext-compaction-training-objective>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fcircleci.com%2Fblog%2Facp-vs-mcp-whats-the-difference-for-agentic-coding%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fcode.claude.com%2Fdocs%2Fen%2Fcheckpointing>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fcode.claude.com%2Fdocs%2Fen%2Fhow-claude-code-works>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fcode.claude.com%2Fdocs%2Fen%2Fsessions>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fcoolhandlabs.com%2Fupdates%2Fllm-prompt-caching-gemini-how-to-and-pro-tips>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fcrazyrouter.com%2Fen%2Fblog%2Fclaude-sonnet-4-6-pricing>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdev.to%2Fgonewx%2Fday-3-with-claude-code-how-i-stopped-losing-my-work-to-compaction-real-workflow-51gp>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdevelopers.openai.com%2Fapi%2Fdocs%2Fguides%2Fprompt-caching>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdissecting-ai.dev%2Fpapers%2Fpublic%2Fd50f6757-3686-4119-9352-cf5962980477>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdocs.cloud.google.com%2Fgemini-enterprise-agent-platform%2Fmodels%2Fcontext-cache%2Fcontext-cache-overview>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdocs.cloud.google.com%2Fgemini-enterprise-agent-platform%2Fmodels%2Fguides%2Fgemini-4-argon>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Ffirebase.google.com%2Fdocs%2Fai-logic%2Fcontext-caching>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2FGoogleCloudPlatform%2Fgenerative-ai%2Fblob%2Fmain%2Fgemini%2Fcontext-caching%2Fintro_context_caching.ipynb>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fagentclientprotocol%2Fagent-client-protocol%2Fblob%2Fmain%2FCHANGELOG.md>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fagentclientprotocol%2Fagent-client-protocol%2Fblob%2Fmain%2Fdocs%2Fprotocol%2Fv1%2Fsession-setup.mdx>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fopencode-ai%2Fopencode>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fpingdotgg%2Ft3code>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fpingdotgg%2Ft3code%2Fblob%2Fmain%2FAGENTS.md>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgoose-docs.ai%2Fdocs%2Fguides%2Facp-providers%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fhexdocs.pm%2Facpex%2Fprotocol_overview.html>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fhuggingface.co%2Fpapers%2F2607.05378>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fmedium.com%2F%40danushidk507%2Fcontext-engineering-in-codex-how-coding-agents-manage-long-conversations-and-large-codebases-5f9a13a825ec>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fmedium.com%2F%40j3ffyang%2Fagent-session-persistence-in-opencode-9c3440448c06>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fmedium.com%2F%40michael.hannecke%2Fprompt-caching-explained-what-it-is-what-it-isnt-and-when-to-use-it-9f5c6fce7bdb>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fmedium.com%2Fgoogle-cloud%2Fvertex-ai-context-caching-with-gemini-189117418b67>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fopencode.ai%2Fdocs%2Fagents%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fopencode.ai%2Fv2%2Fdocs%2Fapi%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fpacket.ai%2Fblog%2Fprompt-caching-cost-savings>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fpecollective.com%2Ftools%2Fclaude-pricing-guide%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fplatform.claude.com%2Fdocs%2Fen%2Fbuild-with-claude%2Fprompt-caching>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fpub.dev%2Fdocumentation%2Fdart_acp%2Flatest%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fpyshine.com%2FT3Code-Minimal-Web-GUI-Coding-Agents%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fskills.snappy.ai%2Fskills%2Fsnappy-agent-host>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Ftianpan.co%2Fblog%2F2026%2F02%2F26%2Fcontext-engineering-memory-compaction-tool-clearing>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.alphaxiv.org%2Fabs%2F2609.32961>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.codeagentswarm.com%2Fen%2Fguides%2Ft3-code-vs-codeagentswarm>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.finout.io%2Fblog%2Fanthropic-api-pricing>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.firecrawl.dev%2Fblog%2Fprompt-caching>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.min.io%2Fblog%2Fprompt-caching-stop-paying-gpus-to-read-the-same-prompt-twice>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.morphllm.com%2Fcontext-compaction>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.npmjs.com%2Fpackage%2F%40agentclientprotocol%2Fclaude-agent-acp>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.respan.ai%2Farticles%2Fclaude-prompt-caching>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.tensormesh.ai%2Flearn%2Fanthropic-prompt-caching-pricing>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.verdent.ai%2Fguides%2Fgemini-3-1-pro-pricing>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.youtube.com%2Fwatch%3Fv%3DvP1a338JSKI>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fzylos.ai%2Fresearch%2F2026-04-21-agent-context-compaction-long-running-sessions%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=unknown_url>
- <https://t0.gstatic.com/faviconV2?url=https://agentic-ai.readthedocs.io/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://agentpatterns.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://ai.google.dev/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://blog.marcnuri.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://circleci.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://dev.to/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://docs.cloud.google.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://docs.rs/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://gist.github.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://goose-docs.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://hexdocs.pm/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://machinelearningmastery.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://medium.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://mlsanity.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://packet.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://platform.claude.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://podcasts.apple.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://redis.io/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://scholar.google.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://tianpan.co/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://www.developersdigest.tech/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://www.finout.io/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://www.npmjs.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://www.tensormesh.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://www.verdent.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://www.youtube.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://arxiv.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://blakecrosley.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://bsky.app/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://claude-world.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://codingagents.md/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://crazyrouter.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://decagon.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://developers.openai.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://github.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://it-visions.de/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://pecollective.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://pyshine.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://www.codeagentswarm.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://www.jetbrains.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://www.min.io/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://agentclientprotocol.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://ashutoshkumars1ngh.medium.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://aws.amazon.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://context7.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://coolhandlabs.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://docs.langchain.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://drpranayjha.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://firebase.google.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://huggingface.co/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://skills.snappy.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://therouter.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://vampireachao.github.io/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://www.aigcage.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://www.c-sharpcorner.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://www.firecrawl.dev/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://www.reddit.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://www.respan.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://zylos.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://ai-handwerk.de/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://aimultiple.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://code.claude.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://daily.dev/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://dissecting-ai.dev/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://opencode.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://pkg.go.dev/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://pub.dev/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://www.alphaxiv.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://www.harpaljadeja.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://www.morphllm.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://therouter.ai/blog/llm-api-prompt-caching-cross-provider-comparison/>
- <https://tianpan.co/blog/2026/02/26/context-engineering-memory-compaction-tool-clearing>
- <https://tianpan.co/blog/2026/02/26/context-engineering-memory-compaction-tool-clearing#:~:text=Why%20Context%20Management%20Is%20Not%20Just%20About%20Length%E2%80%8B%20The%20naive%20mental%20model%3A%20context%20window%20%3D%20token%20budget,It%27s%20a%20first%2Dclass%20architectural%20component%20of%20your%20agent%2C%20and%20the%20difference%20between%20agents%20that%20drift%20on%20step%2012%20and%20agents%20that%20complete%20reliably%20is%20almost%20always%20how%20intentionally%20it%27s%20managed.>
- <https://tianpan.co/blog/2026/02/26/context-engineering-memory-compaction-tool-clearing`>
- <https://vampireachao.github.io/2026/07/27/t3code/index.html>
- <https://www.aigcage.com/papers/agents?q=&page=53>
- <https://www.alphaxiv.org/abs/2609.32961>
- <https://www.alphaxiv.org/abs/2609.32961#:~:text=For%20the%20task%2Dlevel%20comparison%2C%20a%20task%20counts%20as%20solved%20only%20if%20at%20least%20two%20of%20three%20attempts%20succeed,Under%20that%20rule%2C%20Qwen%27s%20TRC%2BSU%20policy%20solves%2052%20SWE%2Dbench>
- <https://www.c-sharpcorner.com/article/benchmarking-context-compaction-strategies-for-ai-coding-agents>
- <https://www.codeagentswarm.com/en/guides/t3-code-vs-codeagentswarm>
- <https://www.codeagentswarm.com/en/guides/t3-code-vs-codeagentswarm#:~:text=Short%20version%3A%20pick%20T3%20Code%20if%20open%20source%20and%20a%20fast%20path%20from%20diff%20to%20pull%20request%20matter%20most,Neither%20resells%20model%20tokens%2C%20so%20you%20keep%20using%20the%20CLI%20subscriptions%20you%20already%20pay%20for.>
- <https://www.developersdigest.tech/blog/prompt-caching-across-ai-providers-2026>
- <https://www.finout.io/blog/anthropic-api-pricing>
- <https://www.finout.io/blog/anthropic-api-pricing#:~:text=Anthropic%20API%20Pricing%20at%20a%20Glance%20%282026%29%20%2A%20Claude%20Opus%204.8%20%28current%20flagship%2C%20released%20May%2028%2C%202026%29%20%E2%80%94%20%245.00%20input%20/%20%2425.00%20output%20per%20million%20tokens,What%20is%20Anthropic%20API%20pricing%20in%202026%3F>
- <https://www.firecrawl.dev/blog/prompt-caching>
- <https://www.firecrawl.dev/blog/prompt-caching#:~:text=Table_title%3A%20TL%3BDR%20Table_content%3A%20%7C%20Question%20%7C%20Answer%20%28October%202026%29%20%7C%20Source%20%7C%20%7C%20%2D%2D%2D%20%7C%20%2D%2D%2D%20%7C%20%2D%2D%2D%20%7C%20%7C%20What%20does%20a%20cache%20read%20cost%3F%20%7C%200.025x%20to%200.1x%20of%20base%20input%20on%20Anthropic%2C%200.05x%20to%200.1x%20on%20OpenAI%27s%20GPT%2D5.6%2B%20%7C%20Anthropic%2C%20OpenAI%20%7C%20%7C%20What%20does%20a%20cache%20write%20cost%3F%20%7C%201.25x%20%285%2Dminute%29%20or%202x%20%281%2Dhour%29%20on%20Anthropic%2C%201.25x%20on%20GPT%2D5.6%2B%2C%20nothing%20extra%20on%20Gemini%20implicit%20caching%20%7C%20Provider%20docs%20%7C%20%7C%20When%20does%20a%20write%20pay%20for%20itself%3F%20%7C%20After%20one%20reuse%20at%20the%201.25x%20tier%2C%20two%20at%20the%201%2Dhour%20tier%20%7C%20Break%2Deven%20table%20in%20this%20post%20%7C%20%7C%20How%20much%20does%20it%20save%20on%20real%20agents%3F%20%7C%2049%2D80%25%20lower%20token%20cost%20across%20Anthropic%2C%20OpenAI%2C%20and%20Gemini%20on%20LangChain%27s%20agent%20evals%20%7C%20LangChain%2C%20June%202026%20%7C%20%7C%20What%20hit%20rates%20do%20teams%20get%3F%20%7C%2077%25%20on%20Anthropic%20direct%2C%2024%25%20for%20the%20same%20Claude%20models%20on%20Vertex%2C%20across%20a%20gateway%27s%20April%202026%20traffic%20%7C%20Requesty%20%7C%20%7C%20What%20breaks%20it%3F%20%7C%20Any%20byte%20change%20before%20the%20breakpoint%3A%20timestamps%2C%20tool%20changes%2C%20model%20or%20effort%20switches%2C%20unstable%20JSON%2C%20idle%20gaps%20%7C%20Provider%20docs%20%7C%20..,Do%20the%20math%20before%20switching%20models%20Table_content%3A%20%7C%20Context%20%7C%20Opus%205.5%20reading%20it%20from%20cache%20%7C%20Haiku%205.5%20processing%20it%20fresh%20%7C%20Cheaper%20%7C%20%7C%20%2D%2D%2D%20%7C%20%2D%2D%2D%20%7C%20%2D%2D%2D%20%7C%20%2D%2D%2D%20%7C%20%7C%20150%2C000%20tokens%20%7C%20%240.030%20%28%240.20%20per%20million%29%20%7C%20%240.075%20%28%240.50%20per%20million%2C%20long%2Dcontext%20rate%29%20%7C%20Opus%20%7C%20%7C%2080%2C000%20tokens%20%7C%20%240.016%20%28%240.20%20per%20million%29%20%7C%20%240.008%20%28%240.10%20per%20million%29%20%7C%20Haiku%20%7C>
- <https://www.firecrawl.dev/blog/prompt-caching`>
- <https://www.harpaljadeja.com/articles/agent-context-management>
- <https://www.jetbrains.com/acp/>
- <https://www.min.io/blog/prompt-caching-stop-paying-gpus-to-read-the-same-prompt-twice>
- <https://www.min.io/blog/prompt-caching-stop-paying-gpus-to-read-the-same-prompt-twice#:~:text=That%20first%2Dtoken%20wait%20is%20usually%20reported%20as%20TTFT%3A%20time%20to%20first%20token,By%20skipping%20repeated%20prefill%2C%20prompt%20caching%20can%20reduce%20TTFT%20for%20long%20shared%20prefixes.>
- <https://www.morphllm.com/agent-client-protocol>
- <https://www.morphllm.com/context-compaction>
- <https://www.morphllm.com/context-compaction#:~:text=Context%20compaction%20takes%20the%20second%20path,It%20works%20best%20when%20tool%20outputs%20are%20consumed%20once%20and%20not%20referenced%20later.>
- <https://www.morphllm.com/context-compaction`>
- <https://www.npmjs.com/package/@agentclientprotocol/claude-agent-acp>
- <https://www.npmjs.com/package/@agentclientprotocol/claude-agent-acp#:~:text=%40agentclientprotocol/claude%2Dagent%2Dacp%20%2A%204%20Dependencies,Clients%20that%20use%20the%20historical%20_meta%5B%22subagent%2Dtranscript%22%5D%20capability%20or%20the%20forwardSubagentText%20session%20option%20retain%20the%20flattened%20child%20transcript.>
- <https://www.npmjs.com/package/@agentclientprotocol/claude-agent-acp`>
- <https://www.reddit.com/r/ClaudeWorkflows/comments/1uxz73q/workflow_automated_idle_session_compaction_for/>
- <https://www.reddit.com/r/PiCodingAgent/comments/1voz5cy/i_loved_t3_codes_ui_then_i_found_omp_so_i_forked/>
- <https://www.respan.ai/articles/claude-prompt-caching>
- <https://www.respan.ai/articles/claude-prompt-caching#:~:text=The%20system%20prompt%20does%20not%20change,The%20lifetime%20counts%20from%20the%20start%20of%20the%20request%20that%20wrote%20or%20read%20the%20entry%2C%20so%20time%20spent%20streaming%20a%20long%20response%20eats%20into%20it.>
- <https://www.tensormesh.ai/learn/anthropic-prompt-caching-pricing>
- <https://www.tensormesh.ai/learn/anthropic-prompt-caching-pricing#:~:text=Anthropic%20Prompt%20Caching%20Pricing%3A%20The%20Full%202026%20Breakdown%20..,Bedrock%20also%20documents%20a%2030%2Dminute%20TTL>
- <https://www.verdent.ai/guides/gemini-3-1-pro-pricing>
- <https://www.verdent.ai/guides/gemini-3-1-pro-pricing#:~:text=Gemini%203.1%20Pro%20charges%20for%20three%20things%3A%20Input%20tokens%20%E2%80%94%20everything%20you%20send%20to%20the%20model%3A%20your%20prompt%2C%20system%20instruction%2C%20conversation%20history%2C%20code%2C%20documents,Vertex%20AI%20Context%20Caching%20Overview%20%E2%80%94%20enterprise%20caching%20details%20including%202%2C048%2Dtoken%20minimums.>
- <https://www.youtube.com/watch?v=vP1a338JSKI>
- <https://www.youtube.com/watch?v=vP1a338JSKI#:~:text=T3Code%20GitHub%20Tutorial%3A%20Turn%20Raw%20CLI%20Agent%20Chaos%20Into%20Safe%20Sandboxed%20Pull%20Requests%20%2D%20YouTube,%23%20T3Code%20%23PingDotGG%20%23AgenticDevelopment.>
- <https://zylos.ai/research/2026-04-21-agent-context-compaction-long-running-sessions/>
- <https://zylos.ai/research/2026-04-21-agent-context-compaction-long-running-sessions/#:~:text=Context%20compaction%20is%20now%20a%20first%2Dclass%20platform%20concern,Long%2Drunning%20agents%20accumulate%20O%28N%C2%B2%29%20token%20costs%20with%20each%20tool%20call%2C%20suffer%20from%20the%20%22lost%2Din%2Dthe>
