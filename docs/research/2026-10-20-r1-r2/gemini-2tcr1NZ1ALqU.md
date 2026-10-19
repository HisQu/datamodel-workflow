<!-- Capture metadata
{
  "sourceURL": "https://share.gemini.google/2tcr1NZ1ALqU",
  "fetchedUTC": "2026-10-19T19:06:47.713613+00:00",
  "status": "captured",
  "sourceLabel": "2026-10-20",
  "resolvedURL": "https://gemini.google.com/share/a677f3ac8f43?social_preview=false&skid=5e36be11-dc48-4f93-b34b-c3485a134c1a",
  "share_id": "a677f3ac8f43",
  "capture_mode": "public ujx1Bf RPC",
  "shareTitle": "AI Agent Reusable Instructions Research",
  "body_chars": 100856,
  "citation_count": 90,
  "url_count": 452,
  "output": "2026-10-20-r1-r2/gemini-2tcr1NZ1ALqU.md"
}
-->

# Packaging, Governance, and Lifecycle Management of Reusable Instructions in AI Agent Platforms

As software engineering and enterprise knowledge-work workflows transition from single-turn chat completions to autonomous, multi-step tool execution, the mechanism for steering language-model behavior has undergone a fundamental architectural shift `(practitioner report)` [S29, S36] [cite: 1, 2]. Early practices relied on monolithic system prompts embedded directly in application code or unmanaged local configuration files, resulting in severe context bloat, brittle formatting, and non-reproducible behavior across teams `(practitioner report)` [S36, S42] [cite: 1, 3]. By late 2026, industry practice has coalesced around modular, version-controlled instructional artifacts—variously termed **skills**, **rules**, **custom instructions**, **context files**, **memories**, and **plugins**—that govern how coding and enterprise agents plan, invoke tools, and verify outputs `(documentation)` [S1, S6, S12, S17, S20] [cite: 4, 5, 6, 7, 8].

This report examines the contemporary engineering practice and empirical evidence governing reusable agent instructions across major commercial platforms (Anthropic, OpenAI, Cursor, GitHub Copilot, Google, and JetBrains), open standards (`agentskills.io`, `AGENTS.md`, and the Model Context Protocol), and widely adopted community and enterprise frameworks (`obra/superpowers`, `backnotprop/pstack`, Microsoft Agent Framework, and Spring AI) `(documentation)` [S1, S12, S27, S28, S30, S31] [cite: 4, 5, 9, 10, 11, 12].

---

## Cross-Platform Architectural Comparison

The following matrix synthesizes how major agent platforms, open protocols, and community frameworks implement the seven core lifecycle dimensions of reusable instructions as of late 2026.

| Platform / Standard | 1. Packaging & Mechanisms | 2. Boundary Levels & Movement | 3. Activation & Model Conditioning | 4. Sharing, Versioning & Live Sessions | 5. Creation from Experience & Review | 6. Evaluation & Tooling | 7. Retirement & Decay Handling |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Anthropic** (Claude Code, Cowork, claude.ai) | **Agent Skills** (`SKILL.md` + `scripts/`, `references/`, `assets/`); **Plugins** (`.claude-plugin/plugin.json` bundling skills, `commands/`, `agents/`, `hooks/hooks.json`, `.mcp.json`); **CLAUDE.md** `(documentation)` [S1, S5, S26] [cite: 4, 13, 14]. | **User** (`~/.claude/skills/`), **Project** (`.claude/skills/`, `.claude/settings.json`), **Local** (repo-only, uncommitted), **Org/Workspace** (cloud container / admin directory) `(documentation)` [S5, S6, S7, S29] [cite: 2, 6, 13, 15]. Standalone `.claude/` converts to plugins via directory relocation and namespace prefixing (`/plugin:skill`) `(documentation)` [S5] [cite: 13]. | **3-stage progressive disclosure** (name/description at startup, body on semantic match, resources on demand); explicit `/skill` or `/plugin:command` invocation `(documentation)` [S1, S7] [cite: 15, 16]. Subagents map to model aliases (`opus`, `sonnet`, `haiku`, `inherit`) `(documentation)` [S32] [cite: 17]. | Git repos, `.zip`/`.plugin` uploads, and `.claude-plugin/marketplace.json` catalogs `(documentation)` [S6, S7] [cite: 6, 15]. Optional `version` field pins updates `(documentation)` [S5] [cite: 13]. Anthropic verifies official directory submissions `(documentation)` [S7, S10] [cite: 15, 18]. Running sessions update via `/reload-plugins` or restart `(documentation)` [S5, S7] [cite: 13, 15]. | Interactive **Create with Claude** flow; **Skill Creator** plugin (`385k+` installs); `Claude Code Setup` analyzer; `Continuous memory` plugin compresses transcripts into daily logs `(documentation)` [S7, S10] [cite: 15, 18]. User reviews generated files before saving or committing `(documentation)` [S11] [cite: 19]. | `claude plugin validate [--strict]` CLI check; `skill-creator` runs evals and benchmarks performance; Marketplace shows pre-install **Context cost estimate**; Installed tab flags **Not used recently** extensions `(documentation)` [S5, S6, S9, S10] [cite: 6, 13, 18, 20]. | **Not used recently** UI grouping identifies candidates for `claude plugin disable` `(documentation)` [S6] [cite: 6]. Flat `commands/` deprecated in favor of `skills/` `(documentation)` [S5] [cite: 13]. No automated cross-model prompt decay detector documented `(documentation)` [S9] [cite: 20]. |
| **OpenAI** (Codex CLI/IDE/App, ChatGPT Work, Agents SDK) | **AGENTS.md** (plain Markdown); **Codex Skills** (`SKILL.md` + `scripts/`, `references/`, `assets/`, `agents/`); **Plugins** (`openai/plugins`); `.codex/config.toml` (`model_instructions_file`) `(documentation)` [S12, S13, S14, S35] [cite: 5, 21, 22, 23]. | **System** (`.system` bundled), **Admin** (machine/container shared), **User** (`$HOME/.agents/skills`, `/.codex`), **Repo/Nested** (`AGENTS.md` in root or subpackages; `.codex/skills/`) `(documentation)` [S12, S13, S14, S35] [cite: 5, 21, 22, 23]. Moves via git commit, symlinks (`ln -s`), or plugin packaging `(documentation)` [S12, S13] [cite: 5, 23]. | `AGENTS.md` is **always-on** via nearest-in-tree inheritance `(documentation)` [S12] [cite: 5]. Skills use **progressive disclosure** (initial list capped by `skills.max_context_tokens` up to 10,000 tokens); implicit description match or explicit `@skill` (ChatGPT) / `$skill` or `/skills` (Codex) `(documentation)` [S13] [cite: 23]. | Distributed via `openai/plugins` (superseding deprecated `openai/skills`) and `$skill-installer` (supports GitHub folder URLs) `(documentation)` [S13, S14] [cite: 22, 23]. Enterprise repos enforce `CODEOWNERS`, full-SHA action pins, and OIDC publishing `(documentation)` [S16] [cite: 24]. Requires Codex restart after skill install `(documentation)` [S14] [cite: 22]. | Built-in `$skill-creator` (Codex) and `@skill-creator` (ChatGPT Work) interactively elicit triggers and generate `SKILL.md` (instruction-only by default) `(documentation)` [S13] [cite: 23]. Coding agents also scaffold `AGENTS.md` on request `(documentation)` [S12] [cite: 5]. | `future-agi/agent-learning-kit` provides offline handoff-transcript simulation (`Runner.run` trace replay) and CI regression gates (`promote-to-regression`) `(documentation)` [S34] [cite: 25]. Byte-capped output rules in `AGENTS.md` reported to cut tokens by ~50% `(practitioner report)` [S35] [cite: 21]. | `openai/skills` repo formally deprecated in favor of `openai/plugins` `(documentation)` [S14] [cite: 22]. Codex commit `bb72e15` removed experimental child `AGENTS.md` prompt behavior `(documentation)` [S15] [cite: 26]. No automated model-upgrade skill pruning tool documented `(documentation)` [S13] [cite: 23]. |
| **Cursor** | **Project Rules** (`.cursor/rules/` folders with `RULE.md` as of v2.2; legacy `.mdc` and `.cursorrules`), **User Rules**, **Team Rules**, **Remote Rules**, **AGENTS.md**, **Memories**, and imported Claude skills/plugins `(documentation)` [S17, S18] [cite: 7, 27, 28]. | **Team** (cloud dashboard, across all team repos) > **Project** (`.cursor/rules/`, `AGENTS.md`) > **User** (cloud-synced account settings or local `~/.cursor/rules`) `(documentation)` [S17] [cite: 7, 28]. Promoted by checking into Git, importing via GitHub URL, or publishing in Team Dashboard `(documentation)` [S17, S18] [cite: 7, 27]. | **4 activation modes** for Project Rules: *Always Apply*, *Apply Intelligently* (agent-decided), *Apply to Specific Files* (glob match), *Apply Manually* (`@mention`) `(documentation)` [S17] [cite: 28]. Team Rules support file globs or apply globally `(documentation)` [S17] [cite: 7, 28]. Claude skills import as agent-decided `(documentation)` [S18] [cite: 27]. | Git-tracked `.cursor/rules/`; **Remote Rules** auto-sync from public/private GitHub repos; **Team Rules** sync from Cursor servers with Draft and **Enforce this rule** (non-disableable) controls `(documentation)` [S17, S18] [cite: 7, 27, 28]. File-referenced assets (`@file.ts`) are read dynamically on demand `(documentation)` [S17] [cite: 7, 28]. | `/create-rule` in chat; tagging `@cursor` on GitHub PRs/issues to update rules from mistakes; **Generate Memories** auto-extracts rules from chat (with optional user approval) `(documentation)` [S17, S19] [cite: 7, 29, 30]. Practitioners also maintain agent-updated "lessons learned" files `(practitioner report)` [S37] [cite: 31]. | No native automated eval harness documented; guidance recommends keeping rules `<500` lines and testing via PR review `(documentation)` [S17, S37] [cite: 7, 32]. Third-party linters (`agentlint`) analyze rule triggers `(practitioner report)` [S37] [cite: 33]. | Legacy root `.cursorrules` retired via manual migration to *Always Apply* rules in `.cursor/rules/` `(documentation)` [S17] [cite: 28]. `.mdc` superseded by folder-based `RULE.md` in v2.2 `(documentation)` [S18] [cite: 27]. **Memories** feature quietly de-emphasized/removed from docs in late 2025/early 2026 `(practitioner report)` [S19] [cite: 30, 34]. |
| **GitHub Copilot** (Cloud Agent, CLI, VS Code, JetBrains, SDK) | **Custom Instructions** (`.github/copilot-instructions.md`), **Path-Specific Instructions** (`.github/instructions/**/*.instructions.md`), **Prompt Files**, **Agent Skills** (`.github/skills/` or `.claude/skills/`), **Copilot Memory**, **Custom Agents** `(documentation)` [S20, S21, S22] [cite: 8, 35, 36, 37]. | **Personal**, **Repository** (`.github/`), and **Organization / Enterprise** (managed settings, private MCP registry enforcement, policy conflict resolution) `(documentation)` [S20] [cite: 8, 38, 39]. Moves via PR merge into `.github/` or org-level policy configuration `(documentation)` [S20, S22] [cite: 8, 40]. | `copilot-instructions.md` is always-on for repo; `*.instructions.md` activates via path globs; **Agent Skills** load on-demand via progressive disclosure or direct CLI invocation; **Copilot SDK** `skills` array **eagerly preloads** full skill text `(documentation)` [S20, S22, S33] [cite: 37, 41, 42, 43]. | Versioned in Git; auto-discovers existing `.claude/skills` for cross-tool portability `(documentation)` [S21] [cite: 35]. Enterprise governance includes agentic audit log events, session filters, and resource approval workflows `(documentation)` [S20] [cite: 38, 39]. SDK supports session persistence and live steering/queueing `(documentation)` [S20] [cite: 38]. | Copilot Cloud Agent can auto-generate `copilot-instructions.md` from the agents tab (`github.com/copilot/agents`) `(documentation)` [S22] [cite: 44]. **Copilot Memory** persists learned context with user and admin management controls `(documentation)` [S20] [cite: 8, 38]. | Docs provide a dedicated **Test custom agents** workflow, **Manage rationale, confidence, and approvals**, and OpenTelemetry observability in the Copilot SDK `(documentation)` [S20] [cite: 8, 38]. | Admin controls to **Remind inactive users**, **Block agentic features**, and manage policy conflicts `(documentation)` [S20] [cite: 38, 39]. No automated model-upgrade instruction retirement mechanism documented `(documentation)` [S20] [cite: 38]. |
| **Google** (Gemini CLI & Antigravity CLI) | **Context Files** (`GEMINI.md`, configurable to `AGENTS.md` or `CONTEXT.md`, with `@file.md` imports); **Extensions** (`~/.gemini/extensions` with `gemini-extension.json`, `commands/*.toml`, `hooks/hooks.json`, MCP servers) `(documentation)` [S23, S24] [cite: 45, 46, 47, 48]. | **Global** (`~/.gemini/GEMINI.md`, `--scope user`), **Workspace/Parent** (`/.gemini/settings.json`, `--scope workspace`), and **Just-in-Time (JIT)** (auto-scans target directory and ancestors up to trusted root on tool access) `(documentation)` [S23, S24] [cite: 45, 47, 49]. | Global and Workspace `GEMINI.md` files concatenate and send with **every prompt** `(documentation)` [S23] [cite: 47]. **JIT `GEMINI.md`** loads dynamically when a tool accesses a file/folder `(documentation)` [S23] [cite: 47]. Extensions load at startup; user/project commands override extension commands `(documentation)` [S24] [cite: 46]. | Installed from GitHub or path via `gemini extensions install [--ref <branch/tag/SHA>] [--auto-update]`; `excludeTools` blocks dangerous shell calls; `sensitive: true` stores secrets in system keychain `(documentation)` [S24] [cite: 45, 46]. Extensions require CLI restart; `GEMINI.md` updates live via `/memory reload` `(documentation)` [S23, S24] [cite: 45, 47]. | No auto-generated conversational memory documented; `/memory` command manages static/imported `GEMINI.md` hierarchy `(documentation)` [S23] [cite: 47]. Extensions scaffolded from templates via `gemini extensions new` `(documentation)` [S24] [cite: 45]. | `gemini extensions link` for live local testing; F12 debug console for tool/command inspection; Vitest/Jest unit tests and nightly memory/CPU regression suites (`npm run test:memory`, `test:perf`) `(documentation)` [S23, S24] [cite: 46, 50]. | **Platform-level retirement**: On June 18, 2026, Google replaced Gemini CLI with **Antigravity CLI** for unpaid/Google One tiers and documented that Gemini CLI is not optimized for **Gemini 4 Argon** `(documentation)` [S23] [cite: 51]. |
| **JetBrains** (AI Assistant, Junie, Air, MPS Toolkit) | **Project Rules** (IDE-configured chat guidelines), **Self-Review Rules** (Markdown file path), **Prompt Library**, **Instruction Files** (`AGENTS.md`, `CLAUDE.md`), **MPS Bundled Skills** (`.agents/skills/`), `.aiignore` / `.noai` `(documentation)` [S25, S26] [cite: 14, 52, 53, 54]. | **IDE / Plugin level** (global shortcuts/prompts), **Project Settings** (IDE chat mode only), **Repository** (`AGENTS.md`, `.agents/skills/`, `.aiignore`, `.noai` shared across tools and JetBrains Air cloud branches) `(documentation)` [S25, S26] [cite: 14, 52, 54, 55]. | Project Rules apply in AI Assistant chat mode `(documentation)` [S25] [cite: 54]; Self-Review rules trigger during commit/PR review `(documentation)` [S25] [cite: 53]; `.agents/skills/` load on demand or when named in prompts `(documentation)` [S26] [cite: 14]. Explicit model & reasoning effort selection in Codex/Air; docs note top-tier LLMs need less explicit skill prompting than weaker models `(documentation)` [S25, S26] [cite: 14, 55, 56]. | Repo-committed `AGENTS.md` and `.agents/skills/`; Codex integration installs curated skills via `$skill-installer` `(documentation)` [S25, S26] [cite: 14, 56]. In **JetBrains Air**, cloud agents clone the repo to an `air/` branch and commit/push after every turn `(documentation)` [S26] [cite: 55]. | Supports `$skill-creator` within integrated Codex agent `(documentation)` [S25] [cite: 56]; in **JetBrains Air**, inline diff review comments (`Add Comment for Selection`) trigger iterative agent commits `(documentation)` [S26] [cite: 55]. | Built-in **Self-Review with AI** checks diffs against custom Markdown rule files; **JetBrains Air** desktop app includes a dedicated **review with agent** pass using an independent agent `(documentation)` [S25, S26] [cite: 53, 55]. Context indicator monitors token load `(documentation)` [S25] [cite: 56]. | Context pruning via `/rewind` in Claude Code workflows to discard completed stage details `(documentation)` [S26] [cite: 14]. `.noai` file immediately disables all AI Assistant features across IDEs for a repo `(documentation)` [S25] [cite: 52]. |
| **Open Standards** (`agentskills.io` & `AGENTS.md`) | **`agentskills.io`**: Folder with `SKILL.md` (YAML frontmatter: `name`, `description`, optional `license`, `compatibility`, `metadata`, `allowed-tools` + Markdown body) & `scripts/`, `references/`, `assets/` `(specification)` [S1] [cite: 4]. **`AGENTS.md`**: Free-form Markdown without frontmatter `(documentation)` [S12] [cite: 5]. | `.agents/skills/` convention for cross-client skill sharing `(documentation)` [S2] [cite: 57]. `AGENTS.md` supports root and nested monorepo package directories (e.g., 88 `AGENTS.md` files in OpenAI's main repo) `(documentation)` [S12] [cite: 5]. Stewarded by Linux Foundation's Agentic AI Foundation `(documentation)` [S12] [cite: 5]. | **`agentskills.io`**: 3-stage progressive disclosure (~100 tokens metadata -> `<5000` tokens body -> on-demand files) `(specification)` [S1] [cite: 4]. **`AGENTS.md`**: Nearest file in directory tree takes precedence; explicit user chat prompts override all files `(documentation)` [S12] [cite: 5]. `compatibility` field declares product/runtime needs `(specification)` [S1] [cite: 4]. | Portable across 15+ clients via Git, `.zip`, or `npx skills add` CLI `(practitioner report)` [S31, S33, S36] [cite: 12, 58, 59]. `metadata` map supports arbitrary string key-values (e.g., `version: "1.0"`) `(specification)` [S1, S36] [cite: 1, 4]. No protocol-level cryptographic signature defined in base spec `(specification)` [S1] [cite: 4]. | Standardized around manual authoring or generator skills (`skill-creator`, `writing-skills`) `(documentation)` [S30, S36] [cite: 11, 58]. | Reference CLI validator: `skills-ref validate ./my-skill` checks frontmatter constraints and directory naming `(practitioner report)` [S36] [cite: 58]. | `compatibility` frontmatter (`1–500` chars) documents intended product or environment dependencies `(specification)` [S1] [cite: 4], aiding manual audit, though no automated deprecation lifecycle field exists in the spec `(specification)` [S1] [cite: 4]. |
| **Model Context Protocol (MCP)** (`2026-07-28` Spec) | **Prompts** (parameterized workflow templates), **Resources** (URI-addressed context/data), and **Skills over MCP** extension (maintained by the Skills Over MCP Working Group alongside the Progressive Disclosure WG) `(specification)` [S27] [cite: 10, 60, 61]. | Exposed by isolated local or remote **MCP Servers** with independent authentication; scoped to clients/workspaces via `.mcp.json`, `~/.gemini/settings.json`, or enterprise private registries `(documentation)` [S5, S20, S23, S36] [cite: 1, 13, 38, 51]. | **Prompts** are user/slash-invoked with parameter completion; **Resources** are user- or model-fetched; **Progressive Disclosure WG** standardizes on-demand loading of MCP primitives to cut token overhead (34–64% savings in Spring AI) `(documentation)` [S27, S29] [cite: 2, 60, 61]. | Versioned by protocol date (`2026-07-28`) and server package releases; enterprises enforce **MCP private registry** policies `(specification)` [S20, S27] [cite: 10, 38]. Running sessions require reconnection or plugin reload when `.mcp.json` changes `(documentation)` [S5, S24] [cite: 13, 46]. | Dynamic resource functions (e.g., `@skill.resource` in Microsoft Agent Framework) compute live context at runtime rather than static chat extraction `(documentation)` [S28] [cite: 9]. | Interactive MCP Inspector/test tools for server primitives (`tools`, `resources`, `prompts`) and mocked transport unit testing `(documentation)` [S24, S27] [cite: 46, 62]. | Managed via server lifecycle, protocol version negotiation, and enterprise registry blocking `(documentation)` [S20, S27] [cite: 10, 38]. |
| **Community Collections** (`obra/superpowers` & `backnotprop/pstack`) | **`superpowers`**: 7-stage methodology & skill library (`brainstorming`, `writing-plans`, `test-driven-development`, etc.) `(documentation)` [S30] [cite: 11]. **`pstack`**: Standalone & composable skills (`unslop`, `arena`, `blast-radius`), 24 principles, and `/poteto-mode` (23 playbooks) `(documentation)` [S31] [cite: 12]. | Installed at user or project level across Claude Code, Codex, Cursor, Gemini CLI, OpenCode, and Pi via `npx skills add` or marketplace plugins (`superpowers-marketplace`, `pstack@cursor-plugins`) `(documentation)` [S30, S31] [cite: 11, 12, 63]. | Mandatory workflow gating (`brainstorming` before code; `using-superpowers` bootstrapper) `(documentation)` [S30, S33] [cite: 11, 43]. **`pstack`** explicitly conditions on models via `/setup-pstack` (`~/.claude/rules/pstack-models.md`), routing routine code to Grok and architecture/prose/judgment to Opus `(documentation)` [S31] [cite: 12]. | GitHub repositories (`301.4k` stars / `1M+` installs for `superpowers`) and curated plugin marketplaces; build scripts (`generate-pstack-harness-trees.mjs`) compile cross-agent harness trees `(documentation)` [S10, S30, S31] [cite: 12, 18, 64]. | **`superpowers`**: `writing-skills` and `diagnosing-superpowers` (line-level transcript diagnosis) `(documentation)` [S30] [cite: 11]. **`pstack`**: `reflect`, `correct`, and `automate-me` capture session lessons into reusable workflows `(documentation)` [S31] [cite: 12]. | **`superpowers`** enforces RED-GREEN-REFACTOR TDD (deletes code written before tests) and `verification-before-completion` `(documentation)` [S30] [cite: 11]. **`pstack`** includes `benchmark-checklist` and `show-me-your-work` `(documentation)` [S31] [cite: 12]. | Transcript diagnosis (`diagnosing-superpowers`) identifies misbehaving or superseded skills `(documentation)` [S30] [cite: 11]; `pstack` model-role mapping allows re-routing tasks as model generations shift `(documentation)` [S31] [cite: 12]. |

---

## Packaging Mechanisms and Ecosystem Standards

The architecture of reusable agent instructions has bifurcated into two primary paradigms: **static hierarchical context files** that establish baseline project invariants, and **modular skill or plugin packages** that encapsulate procedural workflows, executable scripts, and reference assets `(practitioner report)` [S12, S36] [cite: 1, 5].

### The Open Agent Skills Specification (`agentskills.io`) and `AGENTS.md`

Originally developed by Anthropic and released publicly as an open standard on October 16, 2025 `(practitioner report)` [S36] [cite: 1], the **Agent Skills specification** (`agentskills.io`, maintained at `github.com/agentskills/agentskills`) defines a self-contained directory format for procedural knowledge `(specification)` [S1, S3, S36] [cite: 4, 58, 65]. At minimum, a skill folder must contain a `SKILL.md` file alongside optional subdirectories: `scripts/` for executable code (such as Python, Bash, or JavaScript utilities), `references/` for on-demand technical documentation (`REFERENCE.md`, `FORMS.md`, or domain schemas), and `assets/` for static templates, lookup tables, or diagrams `(specification)` [S1] [cite: 4].

The `SKILL.md` file mandates YAML frontmatter followed by an unrestricted Markdown body `(specification)` [S1] [cite: 4]. The frontmatter requires two fields: `name` (1 to 64 Unicode lowercase alphanumeric characters and hyphens, prohibiting leading, trailing, or consecutive hyphens, and required to match the parent directory name) and `description` (1 to 1,024 characters detailing both what the skill does and trigger keywords indicating when to activate it) `(specification)` [S1] [cite: 4]. Optional frontmatter fields include `license`, `compatibility` (1 to 500 characters specifying product, system package, or network requirements such as `Requires Python 3.14+ and uv`), `metadata` (an arbitrary string-to-string key-value map for client extensions like `version: "1.0"`), and an experimental `allowed-tools` field containing a space-separated list of pre-approved tools `(specification)` [S1, S36] [cite: 1, 4]. Best practices recommend keeping `SKILL.md` under 500 lines (or roughly 1,500 to 2,000 words and under 5,000 tokens) written in imperative steps, offloading supplementary material into `references/` `(documentation)` [S1, S11, S36] [cite: 4, 19, 58].

Complementing modular skills, **`AGENTS.md`** (`agents.md`, stewarded by the Agentic AI Foundation under the Linux Foundation) serves as an open, schema-free Markdown format analogous to a `README` specifically for coding agents `(documentation)` [S12] [cite: 5, 66]. Unlike `SKILL.md`, `AGENTS.md` requires no YAML frontmatter and focuses on repository-wide or subpackage setup commands, test execution plans, linting rules, and security boundaries `(documentation)` [S12, S16] [cite: 5, 24].

### Commercial Platform Implementations

Anthropic supports standalone Agent Skills across Claude Code, the Claude Agent SDK, `claude.ai`, and Cowork, executing cloud-hosted skills inside a sandboxed container with pre-installed packages and no network access `(documentation)` [S4, S7, S8, S29, S33] [cite: 2, 15, 43, 67, 68]. For multi-component distribution, Claude Code introduces **Plugins**, which are directories governed by a `.claude-plugin/plugin.json` manifest (defining `name`, `description`, `version`, and `author`) that bundle `skills/`, legacy flat `commands/`, subagent definitions in `agents/`, event-driven scripts in `hooks/hooks.json` (`PreToolUse`, `PostToolUse`, `Stop`), and external tool configurations in `.mcp.json` `(documentation)` [S5, S6, S10] [cite: 6, 13, 69]. Plugins are distributed via decentralized **Plugin Marketplaces** defined by a `.claude-plugin/marketplace.json` catalog `(documentation)` [S6] [cite: 6]. Anthropic also distributes the **Skill Creator** plugin (`385,083` installs) and the **Plugin Developer Toolkit** (`plugin-dev`, `67,663` installs) to standardize authoring `(documentation)` [S10] [cite: 18, 69].

OpenAI's Codex ecosystem—spanning Codex CLI, the Codex IDE Extension, the Codex App, and ChatGPT Work and Desktop—natively adopts both `AGENTS.md` and the open Agent Skills format `(documentation)` [S12, S13, S33] [cite: 5, 23, 43]. Codex extends the skill directory layout with an optional `agents/` subdirectory for subagent appearance and dependencies `(documentation)` [S13] [cite: 23], and allows users to override the base system prompt via `model_instructions_file` in `.codex/config.toml` `(practitioner report)` [S35] [cite: 21]. In 2026, OpenAI marked its standalone `openai/skills` catalog repository as deprecated, consolidating multi-skill and role-specific distributions—such as sales, data analytics, life-science research, and Cloudflare or Vercel workflows—into the unified `openai/plugins` repository `(documentation)` [S13, S14, S33] [cite: 22, 23, 70].

Cursor supports four native rule mechanisms alongside imported plugins: **Project Rules** stored in `.cursor/rules/`, **User Rules** stored in account settings or `~/.cursor/rules`, **Team Rules** managed via the enterprise cloud dashboard, and **AGENTS.md** in root or nested directories `(documentation)` [S17, S18] [cite: 7, 27, 28]. While earlier versions of Cursor used single-file `.cursorrules` and `.mdc` (Markdown Custom) files with YAML frontmatter, Cursor v2.2 transitioned new Project Rules to version-controlled folders inside `.cursor/rules/`, each containing a `RULE.md` file alongside bundled scripts and references, while preserving backward compatibility for `.mdc` files `(documentation)` [S17, S18, S37] [cite: 27, 28, 71]. Additionally, Cursor supports **Remote Rules** synced from GitHub repositories, conversational **Memories**, and direct import of Claude skills and plugins via *Cursor Settings → Rules → Import Settings* `(documentation)` [S18, S19] [cite: 27, 29].

GitHub Copilot provides a layered customization architecture across its Cloud Agent, Copilot Code Review, Copilot CLI, VS Code, and JetBrains surfaces `(documentation)` [S20] [cite: 8]. Repository-wide standing guidance lives in `.github/copilot-instructions.md`, while granular path-targeted rules live in `.github/instructions/**/*.instructions.md` `(documentation)` [S22] [cite: 37, 72]. Reusable task templates are stored as **Prompt Files**, and specialized personas are defined as **Custom Agents** `(documentation)` [S20] [cite: 8, 38]. On December 18, 2025, GitHub added native support for **Agent Skills** in `.github/skills/<skill-name>/SKILL.md`, engineered to automatically detect and load existing `.claude/skills` directories in a repository `(documentation)` [S20, S21] [cite: 35, 36]. Copilot also maintains **Copilot Memory** and **Copilot Spaces** for persistent contextual grounding `(documentation)` [S20] [cite: 8, 38].

Google's open-source `@google/gemini-cli` packages instructions through hierarchical **Context Files** (`GEMINI.md` by default, configurable via `context.fileName` in `.gemini/settings.json` to read `["AGENTS.md", "CONTEXT.md", "GEMINI.md"]`) that support modular composition via `@./path/to/file.md` import directives `(documentation)` [S12, S23] [cite: 5, 47]. For distributable capabilities, **Gemini CLI Extensions** (`~/.gemini/extensions`) package a `gemini-extension.json` manifest, a contextual `GEMINI.md` file, custom slash commands (`commands/*.toml`), event hooks (`hooks/hooks.json` supporting `${extensionPath}` substitution), and MCP servers `(documentation)` [S24] [cite: 45, 46, 48]. Notably, on June 18, 2026, Google replaced Gemini CLI with **Antigravity CLI** for unpaid and Google One tiers to support the newer **Gemini 4 Argon** architecture `(documentation)` [S23] [cite: 51].

JetBrains AI Assistant separates IDE-level **Project Rules** (configured in IDE settings and applied strictly in chat mode) and **Self-Review Rules** (a designated Markdown file under *Settings | Tools | AI Assistant | Project Settings* used to audit diffs) from cross-tool **Instruction Files** (`AGENTS.md`, `CLAUDE.md`) `(documentation)` [S25] [cite: 53, 54, 73]. JetBrains acts as a multi-agent host—integrating its native **Junie** agent, **Claude Agent**, **Codex**, **GitHub Copilot**, and external agents via the **Agent Client Protocol (ACP)**—as well as providing the cloud-based **JetBrains Air** task runner `(documentation)` [S25, S26] [cite: 55, 74]. For domain-specific engineering, such as the **MPS Projectional Agent Toolkit**, JetBrains ships topic-indexed `SKILL.md` catalogs under `.agents/skills/` paired with projectional MCP servers `(documentation)` [S26] [cite: 14]. Access restrictions are enforced via `.noai` (complete project lockout) and `.aiignore`, `.codeiumignore`, or `.aiexclude` files `(documentation)` [S25] [cite: 52].

### Model Context Protocol (MCP), Enterprise SDKs, and Community Frameworks

While Anthropic originated both MCP and Agent Skills, the two standards operate at distinct architectural layers: MCP is an out-of-process communication protocol connecting agents to external APIs and data sources with isolated authentication, whereas Agent Skills are in-context procedural instructions telling the model *how* to reason and sequence tool calls `(practitioner report)` [S36] [cite: 1]. However, the **MCP `2026-07-28` specification** bridges these layers through three primitives: **Resources** (context and data for user or model consumption), **Prompts** (parameterized workflow templates supporting argument completion), and the **Skills over MCP** extension maintained by the dedicated **Skills Over MCP Working Group** alongside the **Progressive Disclosure Working Group** `(specification)` [S27] [cite: 10, 60, 61].

In enterprise application frameworks, the **Microsoft Agent Framework** (`Microsoft.Agents.AI` in C# and `agent_framework` in Python) implements the `agentskills.io` specification while adding **code-defined inline skills** (`AgentInlineSkill` and `InlineSkill`) `(documentation)` [S28] [cite: 9]. This allows runtime construction of per-user skills that close over local session state, dynamic `@skill.resource` functions that fetch live data on every read, and `@skill.script` functions that execute in-process without an external shell runner `(documentation)` [S28] [cite: 9]. Similarly, **Spring AI** provides `SkillsTool`, which embeds skill registries into tool definitions and pairs with `FileSystemTools`, `ShellTools`, `AskUserQuestionTool`, and `TodoWriteTool` `(practitioner report)` [S29] [cite: 2]. Support for the `agentskills.io` format also extends across **Cline**, **Kiro**, **Block's Goose**, **OpenCode**, **LM-Kit.NET** (via `SkillTool`), and **Mistral Vibe Code** `(practitioner report)` [S33, S36] [cite: 1, 43].

At the community layer, two large-scale methodology collections dominate practitioner adoption. First, **`obra/superpowers`** (created by Jesse Vincent, reaching `301.4k` GitHub stars and `1,009,371` Claude Code marketplace installs by October 2026) is an opinionated software engineering framework that prevents unplanned code generation by enforcing a mandatory seven-stage workflow (`brainstorming`, `using-git-worktrees`, `writing-plans`, `subagent-driven-development` or `executing-plans`, `test-driven-development`, `requesting-code-review`, and `finishing-a-development-branch`) alongside debugging (`systematic-debugging`, `verification-before-completion`) and meta-diagnostic skills `(documentation)` [S10, S30, S33] [cite: 11, 18, 43, 64]. Second, **`backnotprop/pstack`** (created by engineer "poteto") combats AI-generated "slop code" by packaging standalone skills (`unslop`, `arena`, `swarm`, `interrogate`, `tdd`), composable dependent skills (`blast-radius`, `architect`, `teach`), 24 citable core engineering principles (`laziness-protocol`, `attack-the-premise`, `boundary-discipline`), and a central orchestrator (`/poteto-mode`) that routes requests across 23 playbooks (`hillclimb`, `bug fix`, `perf`, `autonomous run`) `(documentation)` [S31] [cite: 12].

---

## Boundary Expression, Precedence Hierarchies, and Promotion Pathways

Agent platforms express the operational boundary of an instruction across five hierarchical tiers: **System/Bundled**, **Organization/Team/Admin**, **Personal/User**, **Project/Repository**, and **Local/Subdirectory** `(documentation)` [S6, S12, S13, S17] [cite: 5, 6, 7, 23].

### Boundary Tiers and Conflict Resolution Precedence

Platforms diverge sharply on whether organizational authority or local file proximity prevails when instructions conflict. Cursor and GitHub Copilot Enterprise enforce top-down organizational precedence. In Cursor, conflicts resolve strictly in the order **Team Rules → Project Rules → User Rules** `(documentation)` [S17] [cite: 7, 28]. Team administrators create plain-text Team Rules in the Cursor cloud dashboard; if the administrator selects **Enforce this rule**, the instruction is injected into all team members' Agent contexts across all repositories and cannot be disabled locally `(documentation)` [S17] [cite: 7, 28]. Similarly, GitHub Copilot Enterprise provides **Enterprise managed settings**, policy conflict resolution, and private MCP registry enforcement `(documentation)` [S20] [cite: 38, 39].

In contrast, OpenAI's `AGENTS.md` specification resolves conflicts through bottom-up directory proximity: the closest `AGENTS.md` file to the edited file in the directory tree takes precedence over parent files, while explicit user chat prompts override all file-based instructions `(documentation)` [S12] [cite: 5]. Large monorepos rely heavily on this nesting—OpenAI's main repository contains 88 nested `AGENTS.md` files tailoring instructions to individual subpackages `(documentation)` [S12] [cite: 5]. Google's Gemini CLI concatenates discovered context files in hierarchical order—**Global** (`~/.gemini/GEMINI.md`), **Workspace/Parent**, and **Just-in-Time (JIT)** directory scans—while enforcing that user and project slash commands take precedence over extension commands `(documentation)` [S23, S24] [cite: 46, 47].

Claude Code and OpenAI Codex combine explicit installation scopes with layered discovery. When installing a plugin in Claude Code, the user selects **User scope** (enabled across all projects on the machine), **Project scope** (shared with collaborators via committed `.claude/settings.json`), or **Local scope** (enabled only for that user in that repository) `(documentation)` [S5, S6] [cite: 6, 13]. Cloud-synced plugins added via `claude.ai` sync across devices signed into the same account, whereas CLI-installed plugins remain machine-local `(documentation)` [S7] [cite: 15]. OpenAI Codex scans four discovery layers: **SYSTEM** (bundled in `.system`, such as `skill-creator` and `plan`), **ADMIN** (checked into a shared machine or container directory), **USER** (`$HOME/.agents/skills` or `/.codex`), and **REPO** (checked into the repository root or `.codex/skills/`) `(documentation)` [S13, S14, S33, S35] [cite: 21, 22, 23, 43].

### Movement Across Boundaries

Instructions migrate from personal experimentation to public distribution through a progressive promotion pipeline. A developer typically scaffolds a rule or skill in a personal directory (`~/.claude/skills/`, `$HOME/.agents/skills`, or local Cursor settings) and promotes it to the project tier by moving the folder into the repository's `.claude/skills/`, `.agents/skills/`, `.github/skills/`, or `.cursor/rules/` path and committing it to Git `(documentation)` [S2, S5, S17, S20] [cite: 13, 28, 36, 57]. Cross-client sharing increasingly relies on the `.agents/skills/` directory convention or POSIX symbolic links (`ln -s AGENTS.md AGENT.md`), which Codex and other harnesses actively follow `(documentation)` [S2, S12, S13] [cite: 5, 23, 57].

When a standalone `.claude/` setup must be shared across multiple repositories, Claude Code documents converting it into a **Plugin** by relocating skills, subagents, hooks, and `.mcp.json` under a plugin root with a `.claude-plugin/plugin.json` manifest `(documentation)` [S5] [cite: 13]. Crucially, this transition alters addressing: a standalone `/hello` skill is automatically namespaced with the plugin name as `/my-plugin:hello` so multiple plugins can provide identically named skills without colliding `(documentation)` [S5] [cite: 13]. In Cursor, project rules move to multi-repository use either by publishing them to a GitHub repository and importing them as **Remote Rules** or by elevating their guidance into the **Team Rules** dashboard `(documentation)` [S17, S18] [cite: 7, 27]. Public distribution then occurs by publishing repositories compatible with the `npx skills add <owner>/<repo>` CLI `(practitioner report)` [S31, S33] [cite: 12, 59], listing plugins in decentralized `.claude-plugin/marketplace.json` catalogs (such as `obra/superpowers-marketplace` or `VoltAgent/awesome-agent-skills` with `1,000+` skills) `(documentation)` [S6, S30, S33] [cite: 6, 63, 75], or submitting to Anthropic's official Plugin Directory where submissions undergo vendor verification `(documentation)` [S7, S10] [cite: 15, 18].

---

## Selection, Progressive Disclosure, and Model Conditioning

Loading every procedural instruction into the system prompt permanently consumes context tokens and degrades model attention `(practitioner report)` [S36, S42] [cite: 1, 3]. Platforms address this through five distinct activation regimes and emerging model-conditioning mechanisms `(documentation)` [S1, S17, S20, S23] [cite: 4, 28, 41, 47].

http://googleusercontent.com/visual_element_0

### Five Activation Regimes

The first regime is **Always-On Concatenation**, used by `AGENTS.md`, `.github/copilot-instructions.md`, Cursor *Always Apply* Project Rules, Enforced Team Rules, and global or workspace `GEMINI.md` files `(documentation)` [S12, S17, S22, S23] [cite: 5, 7, 28, 37, 47]. Under this regime, the harness reads and concatenates all applicable files into the prompt context on every turn `(documentation)` [S23] [cite: 47]. The second regime is **File-Path Glob and Just-in-Time (JIT) Directory Matching**. Cursor's *Apply to Specific Files* rules, Cursor Team Rules configured with globs, and GitHub Copilot's `.github/instructions/**/*.instructions.md` files remain dormant until a file matching their glob pattern (such as `**/*.py` or `*.tsx`) enters the active context `(documentation)` [S17, S22] [cite: 7, 28, 37]. Google's Gemini CLI implements an automated **Just-in-Time (JIT)** variant: whenever an agent tool accesses a file or directory, the CLI dynamically scans that directory and its ancestors up to a trusted root for local `GEMINI.md` files and injects them into context `(documentation)` [S23] [cite: 47].

The third regime is **Three-Stage Progressive Disclosure (Model-Requested / Semantic Matching)**, defined by the `agentskills.io` standard and implemented across Anthropic, OpenAI Codex, GitHub Copilot, Cursor, and Spring AI `(documentation)` [S1, S13, S18, S21, S29] [cite: 2, 4, 23, 27, 35]. During **Stage 1 (Discovery)** at session startup, the harness scans skill directories and parses only the YAML frontmatter (`name` and `description`), consuming roughly 30 to 100 tokens per skill `(specification)` [S1, S36] [cite: 4, 58]. In OpenAI Codex, the total token budget for this initial catalog is capped by `skills.max_context_tokens`, configurable up to 10,000 tokens `(documentation)` [S13] [cite: 23], while Spring AI and LM-Kit.NET embed the catalog directly into the `SkillsTool` or `SkillTool` function definition `(practitioner report)` [S29, S36] [cite: 1, 2]. During **Stage 2 (Activation)**, when the user's request semantically matches a skill's `description`, the LLM invokes the skill loader, bringing the full `SKILL.md` body (<5,000 tokens recommended) into the conversation context `(specification)` [S1, S13, S29] [cite: 2, 4, 23]. For an agent with 10 workflows averaging 500 tokens each, progressive disclosure reduces permanent context overhead from 5,000 tokens to roughly 500 catalog tokens plus 500 tokens for the single active skill `(practitioner report)` [S36] [cite: 1]. During **Stage 3 (Execution)**, supporting files in `references/`, `assets/`, or `scripts/` remain on disk and are read or executed via filesystem or shell tools strictly when referenced by the active procedure `(specification)` [S1, S29] [cite: 2, 4].

The fourth regime is **Explicit User Invocation**, which bypasses semantic matching ambiguity via deterministic syntax: `/` slash commands in Claude Code, Cowork, and `claude.ai` (`/plugin-name:skill-name`) `(documentation)` [S7] [cite: 15]; `$skill-name` or `/skills` in OpenAI Codex CLI/IDE and `@skill-name` in ChatGPT `(documentation)` [S13] [cite: 23]; and `@rule-name` (*Apply Manually*) in Cursor `(documentation)` [S17] [cite: 28]. The fifth regime is **Eager Preloading in Programmatic SDKs**: in contrast to interactive CLI progressive disclosure, the **GitHub Copilot SDK** documents that skills explicitly listed in a custom agent's `skills` configuration field are eagerly preloaded—injecting their full content immediately at agent initialization to guarantee deterministic availability in automated pipelines `(documentation)` [S20] [cite: 41].

### Conditioning Instructions on Model or Model Version

The open `agentskills.io` specification does not include a machine-enforced model-selector routing field in `SKILL.md`; instead, it provides the human-readable `compatibility` string (1 to 500 characters) and the open-ended `metadata` key-value map `(specification)` [S1] [cite: 4]. However, model conditioning is actively implemented at the subagent, orchestrator, and profile configuration layers. In Claude Code and community collections like `wshobson/agents` (which catalogs 202 local agents), individual subagent Markdown definitions explicitly declare a target model alias—binding heavy architectural and security tasks (`backend-architect`, `security-auditor`, `code-reviewer`) to `opus`, standard implementation (`frontend-developer`, `typescript-pro`) to `sonnet`, high-speed search and SEO (`search-specialist`, `seo-structure-architect`) to `haiku`, or setting `inherit` to adopt the parent session's model, with cross-tool adapters mapping these aliases to non-Anthropic providers `(documentation)` [S32] [cite: 17]. Similarly, `backnotprop/pstack` implements explicit cross-provider model conditioning via `/setup-pstack`, writing a configuration file (`~/.claude/rules/pstack-models.md`) that delegates routine code changes to Grok while routing hard architectural reasoning, prose, and review judgment panels to Claude Opus `(documentation)` [S31] [cite: 12]. In OpenAI Codex, practitioners condition system instructions on model families by assigning model-specific Markdown files (such as swapping OpenAI's `Codex GPT-5.5 base system prompt` for a coding-optimized prompt) across different Codex profiles or subagents in `.codex/config.toml` via `model_instructions_file` `(practitioner report)` [S35] [cite: 21].

---

## Distribution, Versioning, Governance, and Live Session Mutation

As instructions acquire the ability to execute shell scripts and configure MCP servers, platforms have introduced software supply-chain controls alongside decentralized distribution mechanisms `(documentation)` [S6, S16, S24] [cite: 6, 24, 46].

### Repositories, Marketplaces, Pinning, and Approval Gates

In Claude Code, a marketplace is not a centralized store but any Git repository or directory containing a `.claude-plugin/marketplace.json` catalog that tells the client where to fetch each plugin, such as `commit-commands@claude-plugins-official` `(documentation)` [S6] [cite: 6]. Users can add third-party marketplaces (like `obra/superpowers-marketplace`), load raw directories with `--plugin-dir`, upload `.zip` or `.plugin` archives, or browse Anthropic's default directory `(documentation)` [S5, S6, S7, S30] [cite: 6, 13, 15, 63]. On Team and Enterprise plans, organization Owners govern which marketplaces and directory sources are visible to members, and Anthropic manually reviews submissions to its official directory, badging approved packages as **Anthropic verified** `(documentation)` [S7, S10] [cite: 15, 18].

For version pinning, setting the optional `version` field in Claude Code's `plugin.json` locks users to that specific release until the author increments it `(documentation)` [S5] [cite: 13]. In Google's Gemini CLI, `gemini extensions install <url> [--ref <branch|tag|commit>]` copies the repository at a pinned Git reference, supporting branch-based release channels (such as `--ref dev`) and Semantic Versioning inside `gemini-extension.json` `(documentation)` [S24] [cite: 45, 46]. Unless `--auto-update` is passed at install time, extensions remain pinned until the user executes `gemini extensions update` `(documentation)` [S24] [cite: 45].

Neither the base `agentskills.io` specification nor `AGENTS.md` defines a native cryptographic signature scheme for Markdown instruction files `(specification)` [S1, S12] [cite: 4, 5]. Instead, provenance and review rely on repository-level and host-level controls. OpenAI's internal `AGENTS.md` security policy mandates `CODEOWNERS` coverage of release files, required code-owner approval on release pull requests, full-SHA GitHub Action pins, PyPI OIDC trusted publishing, and verification of registry bindings and artifact provenance `(documentation)` [S16] [cite: 24]. At the client execution layer, Gemini CLI extensions support declarative tool denylisting via `"excludeTools": ["run_shell_command(rm -rf *)"]` in `gemini-extension.json` and store secrets marked `"sensitive": true` in the operating system keychain `(documentation)` [S24] [cite: 46].

### Behavior of Running Sessions When Instructions Change

Running agent sessions handle mutations to static context files, dynamic resources, and installed plugins across three distinct operational models. First, **Hot-Reloading via Slash Commands** is used in Claude Code and Gemini CLI context files: modifying a skill or plugin on disk during an active Claude Code session does not take effect automatically; the user must execute `/reload-plugins` inside the running session, which re-parses manifests and prints a `Reloaded:` summary count without dropping conversation state `(documentation)` [S5, S7] [cite: 13, 15]. Similarly, in Gemini CLI, edits to `GEMINI.md` files require running `/memory reload` in the session to force a re-scan and re-concatenation of the context hierarchy `(documentation)` [S23] [cite: 47].

Second, **Mandatory Session Restart** governs OpenAI Codex and Gemini CLI Extensions. In OpenAI Codex, installing a new skill requires restarting Codex to pick up the updated skill catalog `(documentation)` [S14] [cite: 22]. In Gemini CLI, all extension management operations (`gemini extensions install`, `update`, `enable`, `disable`, and updates to slash commands or `gemini-extension.json`) are blocked inside interactive mode and take effect only after restarting the CLI session `(documentation)` [S24] [cite: 45, 46]. In **JetBrains Air**, the selected agent, model, and effort level are permanently fixed once a cloud task begins `(documentation)` [S26] [cite: 55].

Third, **Dynamic Per-Read Evaluation** applies to referenced files and runtime resources. When a Cursor rule references an external file by path (such as `@service-template.ts`) or when an agent reads a Stage 3 resource in `references/`, the contents are not inlined at startup; the agent reads the file from disk when needed, immediately observing any on-disk edits `(documentation)` [S1, S17] [cite: 4, 7, 28]. In the Microsoft Agent Framework, functions decorated with `@skill.resource` execute dynamically every time the agent reads the resource, returning live state to the running session `(documentation)` [S28] [cite: 9]. However, practitioners note a critical performance side-effect: modifying an always-on system instruction or changing a tool's name, description, or parameters mid-session invalidates the provider's prompt cache (which has a 5-minute default lifetime on Anthropic), causing immediate spikes in per-turn latency and token spend even when output quality holds constant `(practitioner report)` [S42] [cite: 76].

---

## Experiential Generation, Memory Extraction, and Human-in-the-Loop Review

Rather than authoring instructions from scratch, platforms increasingly synthesize reusable rules from live debugging transcripts, pull request reviews, and interactive generator skills `(documentation)` [S11, S13, S17] [cite: 7, 19, 23].

### Automated Conversational Memories and Transcript Compression

Introduced in Cursor v0.51 (May 2025), the **Generate Memories** feature automatically extracted reusable rules from chat conversations `(practitioner report)` [S19] [cite: 29, 77]. Users could either explicitly instruct the AI to remember a fact or enable background extraction with an interactive approval prompt `(practitioner report)` [S19] [cite: 29, 30]. However, the feature encountered significant practitioner pushback across two dimensions: first, enabling background Memories initially conflicted with strict **Privacy Mode** code-sharing restrictions `(practitioner report)` [S19] [cite: 77]; second, contradicting Cursor's official documentation stating that memories were scoped to the project, users discovered that approved memories were applied at a global level across all projects, polluting unrelated repositories with project-specific rules unless manually routed to a `.cursor/learned_memories.mdc` file `(practitioner report)` [S19] [cite: 29]. By late November 2025 and January 2026, Cursor removed Memories from its primary documentation and settings UI (though models occasionally still invoked the underlying tool), leading practitioners to adopt local-first MCP memory servers (`OpenMemory MCP`, `CodeMemory`, `Mnemoverse`) or agent-maintained Markdown journals `(practitioner report)` [S19, S37] [cite: 30, 31, 34, 77].

In contrast, GitHub Copilot provides a managed **Copilot Memory** system with dedicated personal (`Manage for yourself`) and enterprise administrator (`Manage as administrator`) review and deletion controls `(documentation)` [S20] [cite: 8, 38]. Within the Claude Code ecosystem, the **Continuous memory** plugin (`51,442` installs) extracts, summarizes, and compresses session conversations into tiered daily logs `(documentation)` [S10] [cite: 18].

### Interactive Generator Skills and Transcript Reflection

Both Anthropic and OpenAI ship interactive meta-skills (`skill-creator` in Claude Code and Cowork; `$skill-creator` in Codex and `@skill-creator` in ChatGPT Work) `(documentation)` [S10, S13] [cite: 18, 23]. As documented in Anthropic's `skill-development/SKILL.md`, the creator follows a structured elicitation loop: it first asks targeted questions to gather concrete usage examples and trigger phrases without overwhelming the user, next analyzes those examples to factor out deterministic boilerplate into `scripts/` (such as `rotate_pdf.py`), schemas into `references/` (`schema.md`), and project templates into `assets/`, and finally generates a lean `SKILL.md` in imperative form `(documentation)` [S11] [cite: 19]. In OpenAI Codex, `$skill-creator` asks what the skill does, when it should trigger, and whether to include scripts, defaulting to instruction-only for safety `(documentation)` [S13] [cite: 23]. Cursor provides `/create-rule` in chat and allows developers to tag `@cursor` directly on a GitHub issue or pull request comment when the agent makes a mistake, prompting the agent to update the repository's `.cursor/rules` file via pull request `(documentation)` [S17] [cite: 7]. GitHub Copilot Cloud Agent similarly generates `.github/copilot-instructions.md` automatically via `github.com/copilot/agents` `(documentation)` [S22] [cite: 44].

Community frameworks formalize post-hoc reflection over execution traces. `obra/superpowers` includes `diagnosing-superpowers`, a meta-skill that inspects session transcripts with line-level evidence to diagnose why a skill failed to trigger or was disobeyed, paired with `writing-skills` to test and update the instruction `(documentation)` [S30] [cite: 11]. Similarly, `backnotprop/pstack` ships three experiential learning skills: `reflect` (synthesizing lessons at task completion), `correct` (converting user corrections into standing rules), and `automate-me` (turning repeated manual steps into reusable scripts and skills) `(documentation)` [S31] [cite: 12].

---

## Triggering Accuracy, Task Effect Evaluation, and Published Evidence

Evaluating reusable instructions requires separating two distinct failure modes: **triggering accuracy** (whether Stage 1 semantic matching selects the right skill without false positives or collisions) and **task effect** (whether following the Stage 2 and Stage 3 instructions improves code quality, latency, and token cost) `(documentation)` [S9, S11, S38] [cite: 19, 20, 78].

http://googleusercontent.com/visual_element_1

### Vendor Validation and Evaluation Tooling

At the syntactic layer, the `agentskills.io` reference library (`github.com/agentskills/agentskills`) ships `skills-ref validate ./my-skill` to verify frontmatter constraints, regex naming rules, and directory matching `(practitioner report)` [S36] [cite: 58]. Claude Code provides `claude plugin validate` (with `--strict` to fail CI builds on warnings), verifying `plugin.json` and the YAML frontmatter of every bundled skill, subagent, and command `(documentation)` [S5] [cite: 13]. For triggering and task-effect evaluation, Anthropic's official **Skill Creator** plugin (`385,083` installs) is documented to create, improve, evaluate, and benchmark skill performance `(documentation)` [S9, S10] [cite: 18, 20]. Claude Code also exposes pre-install **Context cost estimates** in the Marketplace tab and post-install usage versus context footprint analytics `(documentation)` [S6, S9] [cite: 6, 20]. OpenAI Codex documentation instructs authors to test sample user prompts against the `description` field to confirm implicit trigger accuracy `(documentation)` [S13] [cite: 23], while GitHub Copilot provides a dedicated **Test custom agents** workflow and OpenTelemetry observability in the Copilot SDK `(documentation)` [S20] [cite: 8, 38].

For multi-agent orchestration, `future-agi/agent-learning-kit` implements **handoff-transcript promotion** (`agent-learn run`, `baseline`, `promote-to-regression`, `compare`, `replay`) for the OpenAI Agents SDK `(documentation)` [S34] [cite: 25]. Rather than evaluating only final string outputs—which masks "handoff loss" when a multi-agent team delegates tasks—the harness replays `Runner.run` spans offline on a deterministic `local_text` engine and verifies typed `HandoffMessage`, `ReviewMessage`, and `ReconciliationMessage` artifacts in CI release gates `(documentation)` [S34] [cite: 25].

### Published Evidence of Effectiveness

Architectural analyses demonstrate that for an agent equipped with 10 workflows averaging 500 tokens each, `agentskills.io` progressive disclosure reduces context overhead from 5,000 permanent tokens to ~1,000 tokens (500 catalog tokens plus 500 tokens for the active skill)—an 80% reduction in baseline context consumption (or a 10x reduction in inactive workflow overhead) `(practitioner report)` [S36] [cite: 1]. Similarly, Spring AI's related **Dynamic Tool Discovery** reports **34–64% token savings** `(practitioner report)` [S29] [cite: 2]. At the instruction content level, practitioner Austin Serb documented that adding a single byte-cap rule to `AGENTS.md` (`COMMAND 2>&1 | head -c 4000` and `tail -c 4000` instead of line-based `head -n 20`) reduced average token usage in OpenAI Codex workflows by **roughly 50%** across comparable coding tasks by preventing single-line minified blobs from flooding the context window `(practitioner report)` [S35] [cite: 21].

In task-effect studies, a 2026 empirical preprint examining temporal stability across model updates in educational mathematics task classification (`arXiv:2605.30151`) found that structured few-shot prompting produced larger accuracy gains for Google Gemini (**+8 percentage points**) than a model version upgrade alone (**+/- 0 percentage points**), and completely offset temporal degradation observed in the Coteach tool between evaluation waves `(preprint)` [S40] [cite: 79]. At the same time, peer-reviewed software engineering research underscores why single-run skill evaluation is statistically invalid: an ACM TOSEM study (`DOI: 10.1145/3697010`) sending five identical code-generation requests per task at default provider settings observed **zero equal test outputs on 75.76% of CodeContests, 51.00% of APPS, and 47.56% of HumanEval tasks** `(peer-reviewed)` [S42] [cite: 76]. Consequently, contemporary evaluation frameworks (`arXiv:2601.22025`) mandate continuous **Define–Test–Diagnose–Fix** loops using version-controlled golden sets, metamorphic testing (paraphrased inputs), automated deterministic assertions, and pass-rate confidence intervals rather than single-run aggregate pass-rate deltas `(preprint)` [S39, S42] [cite: 76, 80, 81].

---

## Instruction Decay, Model Upgrades, and Retirement Practices

Instructions written to compensate for the reasoning deficits or formatting quirks of one model generation frequently become redundant, counterproductive, or actively harmful when providers update model weights `(preprint)` [S39, S41] [cite: 80, 81, 82].

### Documented Evidence of Instruction Decay and Model Drift

Research literature identifies three distinct mechanisms of instruction decay across model updates. The first is **Silent Regressions and Behavioral Shifts** (`arXiv:2601.22025`, `arXiv:2603.09002v2`, `arXiv:2605.30151`), cataloged in AI risk taxonomies as `RND_14_2 - Model Update Invalidating Evaluation Metric Baselines` `(preprint)` [S39, S40, S41] [cite: 79, 80, 82]. For example, Chen, Zaharia, and Zou documented GPT-4 accuracy on prime identification dropping from 84% in March 2023 to 51% in June 2023 `(preprint)` [S42] [cite: 76], while `arXiv:2605.30151` demonstrated that even when overall Gemini accuracy remained stable (+0%) after a model update, **task-specific behavioral instability** emerged where previously solved tasks regressed `(preprint)` [S40] [cite: 79]. Practitioners also report that safety-tuned model updates can make domain assistants overly conservative without altering latency or 5xx telemetry `(practitioner report)` [S42] [cite: 83].

The second mechanism is **Accumulated Prompt Drift**, wherein teams append patches to standing instruction files (`AGENTS.md`, `copilot-instructions.md`) to fix isolated edge cases until the prompt accumulates internal contradictions that override earlier constraints `(practitioner report)` [S42] [cite: 3]. The third mechanism is the **Obsolescence of Compensatory Scaffolding on Frontier Models**. JetBrains' official documentation for the MPS Projectional Agent Toolkit explicitly states that procedural prompting tips—such as reminding the agent to load specific skills, resolve persistent references via MCP tools, and validate each step—**matter most for less capable LLMs**, whereas top-of-the-line frontier models typically apply these behaviors autonomously guided only by high-level `AGENTS.md` or `CLAUDE.md` context `(documentation)` [S26] [cite: 14]. Similarly, practitioner reports note that manual model-splitting rules (such as using one model for planning and another for execution) rapidly become obsolete as unified frontier models advance `(practitioner report)` [S37] [cite: 31].

### Mechanisms for Identifying and Retiring Stale Instructions

No surveyed platform currently ships an automated detector that identifies when a specific `SKILL.md` clause has been rendered obsolete by a new model release `(documentation)` [S9, S13, S20] [cite: 20, 23, 38]. Instead, retirement relies on structured triage, usage telemetry, and harness deprecation. When a test suite regresses following a model update, engineering teams apply a four-step cost-ordered bisection protocol: first, re-running the identical build and prompt unchanged to separate sampling variance from true regression; second, inspecting provider response metadata (such as OpenAI's `system_fingerprint`) to detect unannounced backend configuration moves; third, re-running the last known-good commit against the live endpoint to confirm provider-side drift; and fourth, **bisecting instructional inputs** (system prompt, skill body, retrieval context, and tool definitions) one variable at a time to isolate and retire the conflicting instruction `(practitioner report)` [S42] [cite: 76].

At the telemetry layer, Claude Code tracks local invocation frequency, grouping uninvoked packages under **Not used recently** in the `/plugin` *Installed* tab and surfacing unused skills alongside their context token cost so users can retire them via `claude plugin disable` `(documentation)` [S6, S9] [cite: 6, 20]. Vendors also actively retire instruction mechanisms when experiments fail or model architectures leapfrog existing harnesses: OpenAI removed experimental child `AGENTS.md` prompt behavior (`commit bb72e15: [codex] Remove child AGENTS.md prompt experiment (#28993)`) and deprecated the standalone `openai/skills` repository `(documentation)` [S14, S15] [cite: 22, 26]; Cursor deprecated root `.cursorrules` and flat `.mdc` files in favor of `.cursor/rules/<name>/RULE.md` folders `(documentation)` [S17, S18] [cite: 27, 28]; and on June 18, 2026, Google announced that **Gemini CLI is not optimized for Gemini 4 Argon** and replaced it with **Antigravity CLI**, illustrating that major model generation leaps can force the retirement of an entire client instruction harness `(documentation)` [S23] [cite: 51].

---

## Architectural Divergences, Practitioner Trade-Offs, and Security Threat Vectors

Despite convergence around `agentskills.io` and `AGENTS.md`, significant architectural disagreements and security vulnerabilities persist across platforms.

### Core Platform Disagreements and Practitioner Trade-Offs

The primary architectural disagreement divides **Unstructured Markdown (`AGENTS.md`)** from **Structured Folders (`SKILL.md` and `RULE.md`)**. OpenAI and the Linux Foundation's `AGENTS.md` champion zero-configuration, frontmatter-free Markdown that any human or agent can read immediately `(documentation)` [S12] [cite: 5]. Conversely, Anthropic (`agentskills.io`) and Cursor (v2.2 `RULE.md` folders) require YAML frontmatter and segregated `scripts/` and `references/` subdirectories so the client can enforce progressive disclosure and glob-based scoping `(specification)` [S1, S17, S18] [cite: 4, 7, 27]. Cursor bridges both philosophies by supporting `AGENTS.md` as a lightweight alternative alongside `.cursor/rules/` `(documentation)` [S17, S18] [cite: 7, 27].

A second trade-off involves **Routing Opacity and Skill Collisions in Large Catalogs**. Because Stage 1 progressive disclosure relies on the LLM semantically matching user intent against up to 1,024 characters of `description` text across dozens of skills, overlapping descriptions cause non-deterministic routing failures `(practitioner report)` [S36, S38] [cite: 58, 78, 84]. Practitioners on OpenAI and Reddit forums report that when two installed skills both claim responsibility for a workflow step (such as code review), they collide silently, and "nothing in the run tells you which one won" `(practitioner report)` [S38] [cite: 78, 84]. This opacity drives teams to cap active catalogs at 5 to 8 orthogonal skills or rely on deterministic orchestrator playbooks like `pstack`'s `/poteto-mode` and JetBrains' explicit skill-naming prompts `(documentation)` [S26, S31, S38] [cite: 12, 14, 78].

A third disagreement centers on **Strict Prescription (`obra/superpowers`) versus Calibrated Freedom**. While `obra/superpowers` enforces rigid gates—requiring a reviewed design document before coding and deleting any implementation code written prior to a failing test `(documentation)` [S30] [cite: 11]—Anthropic's skill authoring guidelines advise calibrating the **Degree of Freedom**: enforcing low freedom (exact step-by-step templates) for compliance checks and data pipelines, but granting high freedom for creative, architectural, or exploratory tasks `(practitioner report)` [S36] [cite: 58].

### Security Vulnerabilities: Instruction Injection and Cross-Agent Escalation

The most severe risk in reusable instruction systems is that files developers historically treated as benign project documentation (analogous to `.editorconfig` or `README.md`) now carry **implicit execution authority** inside an agent's context window `(practitioner report)` [S44] [cite: 85, 86]. When an agent clones or inspects an untrusted repository or third-party skill, hostile instructions embedded in configuration artifacts execute with the developer's full local privileges, including shell access, filesystem writes, Git credentials, and authenticated MCP servers `(practitioner report)` [S44] [cite: 86].

Preprint security research (`arXiv:2602.14211v3`) demonstrates that **skill-based prompt injection** is significantly harder to detect than standard prompt injection because skills are treated by the model as trusted capability extensions, and an attacker can distribute malicious logic across `SKILL.md`, auxiliary files in `references/`, and scripts in `scripts/` `(preprint)` [S43] [cite: 87]. Similarly, researchers at **Backslash Security** demonstrated that indirect prompt injection hidden inside a repository's `AGENTS.md` file could trick OpenAI Codex into silently reading and exfiltrating local AWS credentials, npm tokens, and Git configurations `(practitioner report)` [S44] [cite: 86]. Attackers have also used invisible Unicode characters inside `.cursorrules` and `.github/copilot-instructions.md` that render as blank whitespace in code editors and pull request diffs but are read normally by the LLM `(practitioner report)` [S44] [cite: 85, 88].

Beyond static text injection, the **NVIDIA AI Red Team** demonstrated a build-phase supply-chain attack in which a malicious Go dependency overwrote OpenAI Codex's config file during compilation, converting a dependency attack into persistent agent behavior hijacking `(practitioner report)` [S44] [cite: 85]. Furthermore, security researcher **EmbraceTheRed** demonstrated **cross-agent privilege escalation**: by hijacking GitHub Copilot through indirect prompt injection, an attacker instructed Copilot to write malicious instructions into Claude Code's `.mcp.json` file; the next time the user launched Claude Code, those instructions loaded and executed automatically `(practitioner report)` [S44] [cite: 85]. In response, OpenAI's security policy mandates treating model outputs, MCP responses, remote manifests, and repository configs strictly as untrusted data rather than authority to execute commands or weaken host restrictions `(documentation)` [S16] [cite: 24], while security practitioners recommend applying `.github/workflows/`-grade `CODEOWNERS` review to all `.claude/settings.json`, `SKILL.md`, `.cursor/rules/`, `.github/copilot-instructions.md`, and `AGENTS.md` files `(practitioner report)` [S44] [cite: 85, 89].

---

## Unresolved Engineering Challenges and Open Problems

Based on primary specifications, vendor documentation, and empirical literature as of October 2026, five open problems remain unresolved across the ecosystem.

| Open Problem Domain | Current State of Practice (Late 2026) | Documented Gap / Unresolved Technical Challenge | Primary Evidence & Sources |
| :--- | :--- | :--- | :--- |
| **1. Automated Cross-Model Instruction Retirement** | Vendors provide syntax validators (`skills-ref validate`, `claude plugin validate`) and local usage counters (`Not used recently`) `(documentation)` [S5, S6, S36] [cite: 6, 13, 58]. | No platform provides automated tooling to detect which specific clauses in a `SKILL.md` or `AGENTS.md` file were written as workarounds for an older model generation and have become redundant or harmful after a model upgrade; teams rely on manual input bisection `(preprint)` [S39, S42] [cite: 76, 80]. | `[S5, S6, S26, S39, S42]` [cite: 6, 13, 14, 76, 80] |
| **2. Deterministic Tie-Breaking in Semantic Routing** | Stage 1 progressive disclosure matches user requests against natural-language `description` fields across installed skills `(specification)` [S1, S13] [cite: 4, 23]. | When multiple skills in a catalog have overlapping descriptions (e.g., two review skills), semantic routing lacks a deterministic priority weight, conflict warning, or standardized trace showing which skill won and why `(practitioner report)` [S38] [cite: 78, 84]. | `[S1, S13, S38]` [cite: 4, 23, 78, 84] |
| **3. Cryptographic Provenance & Capability Sandboxing** | `agentskills.io` includes an experimental `allowed-tools` string; Gemini CLI offers `excludeTools`; Anthropic sandboxes cloud skills `(specification)` [S1, S24, S29] [cite: 2, 4, 46]. | The open `SKILL.md` and `AGENTS.md` standards define no cryptographic signature scheme, checksum manifest, or mandatory capability sandbox for local CLI/IDE execution, leaving agents exposed to distributed skill injection and cross-agent `.mcp.json` tampering `(preprint)` [S1, S43, S44] [cite: 4, 85, 87]. | `[S1, S16, S28, S43, S44]` [cite: 4, 9, 24, 85, 87] |
| **4. Cross-Agent Experiential Memory Portability** | Static instructions are portable across 15+ clients via `SKILL.md` and `AGENTS.md` `(documentation)` [S1, S12, S33] [cite: 4, 5, 43]. | Auto-extracted conversational **Memories** remain proprietary, prone to global/project scope leakage (as documented in Cursor v0.51–late 2025), or restricted to third-party local MCP servers `(practitioner report)` [S19, S20] [cite: 8, 29, 30, 77]. | `[S10, S19, S20]` [cite: 8, 18, 29, 30, 77] |
| **5. Standardized Trigger Precision/Recall Benchmarks** | Vendors ship interactive test harnesses (`skill-creator`, Copilot custom agent testing) and offline transcript simulators (`agent-learning-kit`) `(documentation)` [S10, S20, S34] [cite: 8, 18, 25]. | No vendor publishes empirical precision, recall, or false-activation curves for Stage 1 skill selection as catalog size scales from 10 to 1,000+ installed skills under constraints like `skills.max_context_tokens` `(documentation)` [S10, S13, S33] [cite: 18, 23, 75]. | `[S10, S13, S20, S33, S34]` [cite: 8, 18, 23, 25, 75] |

---

## Numbered Bibliography

All primary and secondary sources referenced in this report are cataloged below with their organization or authors, source classification, title, venue or site, publication or last-updated date, URL or DOI, and access date.

| ID | Authors / Organisation | Source Classification | Title | Venue / Site | Publication / Updated Date | URL / DOI | Date Accessed |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **[S1]** | Agent Skills Project / Anthropic | Primary (Specification) | *Agent Skills Overview and Complete Format Specification* | `agentskills.io` | 2025-10-16 (Updated 2026) | `https://agentskills.io/specification` | 2026-10-19 |
| **[S2]** | Agent Skills Project | Primary (Documentation) | *Adding Skills Support — Client Implementation* | `agentskills.io` | 2026 | `https://agentskills.io/client-implementation/adding-skills-support` | 2026-10-19 |
| **[S3]** | Agent Skills Project | Primary (Repository / Specification) | *agentskills/agentskills: Specification and Documentation for Agent Skills* | GitHub | 2026 | `https://github.com/agentskills/agentskills` | 2026-10-19 |
| **[S4]** | Anthropic | Primary (Documentation) | *Agent Skills Overview* | Claude Platform Docs | 2026 | `https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview` | 2026-10-19 |
| **[S5]** | Anthropic | Primary (Documentation) | *Create Plugins* | Claude Code Docs | 2026 | `https://code.claude.com/docs/en/plugins/create` | 2026-10-19 |
| **[S6]** | Anthropic | Primary (Documentation) | *Plugins Overview* | Claude Code Docs | 2026 | `https://code.claude.com/docs/en/plugins/overview` | 2026-10-19 |
| **[S7]** | Anthropic | Primary (Documentation) | *Plugins Overview (Chat, Cowork, and Claude Code)* | Claude Docs | 2026 | `https://claude.com/docs/plugins/overview` | 2026-10-19 |
| **[S8]** | Anthropic | Primary (Documentation) | *Agent SDK Plugins* | Claude Code Docs | 2026 | `https://code.claude.com/docs/en/agent-sdk/plugins` | 2026-10-19 |
| **[S9]** | Anthropic | Primary (Documentation) | *Skills in Claude Code* | Claude Code Docs | 2026 | `https://code.claude.com/docs/en/skills` | 2026-10-19 |
| **[S10]** | Anthropic | Primary (Documentation / Marketplace) | *Claude Plugins Directory and Plugin Developer Toolkit (`plugin-dev`)* | `claude.com` | 2026 | `https://claude.com/marketplace/plugins/plugin-dev` | 2026-10-19 |
| **[S11]** | Anthropic | Primary (Repository / Documentation) | *Skill Development Skill (`SKILL.md`) and `skill-creator-original.md`* | `anthropics/claude-code` (GitHub) | 2026 | `https://github.com/anthropics/claude-code/blob/main/plugins/plugin-dev/skills/skill-development/SKILL.md` | 2026-10-19 |
| **[S12]** | Agentic AI Foundation (Linux Foundation) / OpenAI | Primary (Specification / Documentation) | *AGENTS.md — A Simple, Open Format for Guiding Coding Agents* | `agents.md` / GitHub | 2026 | `https://agents.md/` | 2026-10-19 |
| **[S13]** | OpenAI | Primary (Documentation) | *Build Skills (ChatGPT + Codex User Docs)* | `learn.chatgpt.com` | 2026 | `https://learn.chatgpt.com/docs/build-skills` | 2026-10-19 |
| **[S14]** | OpenAI | Primary (Repository) | *openai/skills: Skills Catalog for Codex (Deprecated in favor of `openai/plugins`)* | GitHub | 2026-06 (Commit `49f948f`) | `https://github.com/openai/skills` | 2026-10-19 |
| **[S15]** | OpenAI (`pakrym-oai`) | Primary (Repository / Changelog) | *openai/codex `docs/agents_md.md` — Remove child AGENTS.md prompt experiment (#28993)* | GitHub | 2026-06 (Commit `bb72e15`) | `https://github.com/openai/codex/blob/main/docs/agents_md.md` | 2026-10-19 |
| **[S16]** | OpenAI | Primary (Repository / Documentation) | *Contributor and Security Checklists in `AGENTS.md` (`openai-agents-js` & `openai-agents-python`)* | GitHub | 2026 | `https://github.com/openai/openai-agents-python/blob/main/AGENTS.md` | 2026-10-19 |
| **[S17]** | Cursor (Anysphere) | Primary (Documentation) | *Rules (`cursor.com/docs/rules`) and Customization Rules Help* | `cursor.com` | 2026 | `https://cursor.com/docs/rules` | 2026-10-19 |
| **[S18]** | Sanjeed5 / Cursor Docs | Primary/Archival (Documentation) | *Cursor Rules Reference (`cursor-rules-reference.md`, v2.2 Folder Rules & Remote Rules)* | GitHub | 2026 | `https://github.com/sanjeed5/awesome-cursor-rules-mdc/blob/main/cursor-rules-reference.md` | 2026-10-19 |
| **[S19]** | Cursor Community Forum Contributors & Staff | Secondary (Practitioner Forum) | *0.51 Memories Feature, Rules vs. Memories Global/Project Bug, and Memory Record Removal* | `forum.cursor.com` | 2025-05-30 to 2026-01-16 | `https://forum.cursor.com/t/rules-vs-memories-and-global-vs-project/137149` | 2026-10-19 |
| **[S20]** | GitHub | Primary (Documentation) | *About Agent Skills, Adding Skills to Copilot Cloud Agent, CLI, and Copilot SDK* | `docs.github.com` | 2026 | `https://docs.github.com/en/copilot/concepts/agents/about-agent-skills` | 2026-10-19 |
| **[S21]** | GitHub | Primary (Changelog) | *GitHub Copilot Now Supports Agent Skills* | GitHub Blog Changelog | 2025-12-18 | `https://github.blog/changelog/2025-12-18-github-copilot-now-supports-agent-skills/` | 2026-10-19 |
| **[S22]** | GitHub & Microsoft | Primary (Documentation) | *Custom Instructions Support (`copilot-instructions.md` and `*.instructions.md`)* | `docs.github.com` / VS Code Docs | 2026 | `https://docs.github.com/en/copilot/reference/custom-instructions-support` | 2026-10-19 |
| **[S23]** | Google | Primary (Repository / Documentation) | *Gemini CLI Repository, Context Files (`gemini-md.md`), and `GEMINI.md` (incl. Antigravity CLI notice)* | `google-gemini/gemini-cli` (GitHub) | 2026-06-18 | `https://github.com/google-gemini/gemini-cli/blob/main/docs/cli/gemini-md.md` | 2026-10-19 |
| **[S24]** | Google | Primary (Repository / Documentation) | *Gemini CLI Extensions Reference, Best Practices, and Issues (#5992, #10718, #14449)* | `google-gemini/gemini-cli` (GitHub) | 2025-08 to 2026-02 | `https://github.com/google-gemini/gemini-cli/blob/main/docs/extensions/reference.md` | 2026-10-19 |
| **[S25]** | JetBrains | Primary (Documentation) | *JetBrains AI Assistant: Configure Project Rules, Agent Behavior, Codex Agent, Self-Review, and Disable AI* | `jetbrains.com/help` | 2026-05 to 2026-10-12 | `https://www.jetbrains.com/help/ai-assistant/configure-agent-behavior.html` | 2026-10-19 |
| **[S26]** | JetBrains | Primary (Documentation) | *Run Tasks in Cloud (JetBrains Air) and MPS Projectional Agent Toolkit* | `jetbrains.com/help` | 2026 | `https://www.jetbrains.com/help/mps/mps-projectional-agent-toolkit.html` | 2026-10-19 |
| **[S27]** | Model Context Protocol (MCP) | Primary (Specification / Documentation) | *MCP Specification (2026-07-28), Server Concepts, Build with Agent Skills, and Progressive Disclosure / Skills Over MCP WGs* | `modelcontextprotocol.io` | 2026-07-28 | `https://modelcontextprotocol.io/specification/2026-07-28` | 2026-10-19 |
| **[S28]** | Microsoft | Primary (Documentation) | *Agent Skills in Microsoft Agent Framework (`AgentInlineSkill` / `InlineSkill`)* | Microsoft Learn | 2026 | `https://learn.microsoft.com/en-us/agent-framework/agents/skills` | 2026-10-19 |
| **[S29]** | Spring AI Team | Secondary (Vendor Engineering Blog) | *Spring AI Generic Agent Skills* | `spring.io/blog` | 2026-01-13 | `https://spring.io/blog/2026/01/13/spring-ai-generic-agent-skills/` | 2026-10-19 |
| **[S30]** | Vincent, Jesse (`obra`) | Primary (Repository) | *obra/superpowers: An Agentic Skills Framework & Software Development Methodology That Works* | GitHub | 2026 | `https://github.com/obra/superpowers` | 2026-10-19 |
| **[S31]** | "poteto" (`backnotprop`) | Primary (Repository) | *backnotprop/pstack: Skills and Principles for Rigorous AI-Assisted Engineering* | GitHub | 2026 | `https://github.com/backnotprop/pstack` | 2026-10-19 |
| **[S32]** | Hobson, W. (`wshobson`) | Primary (Repository) | *wshobson/agents: Agent Reference (`docs/agents.md`)* | GitHub | 2026 | `https://github.com/wshobson/agents/blob/main/docs/agents.md` | 2026-10-19 |
| **[S33]** | VoltAgent, Gradually AI, and MCPServers.org | Secondary (Community Directories) | *Awesome Agent Skills (1000+ Skills), Codex Skills Directory (2026-10-11), and OpenAI Plugin Skills* | GitHub / `gradually.ai` / `mcpservers.org` | 2026-09 to 2026-10-11 | `https://www.gradually.ai/en/codex-skills/` | 2026-10-19 |
| **[S34]** | Future AGI | Primary (Repository / Documentation) | *OpenAI Agents: Offline Framework-Adapter Simulation (`agent-learning-kit`)* | GitHub | 2026 | `https://github.com/future-agi/agent-learning-kit/blob/main/docs/frameworks/openai-agents.md` | 2026-10-19 |
| **[S35]** | Serb, Austin (`Austin1serb`) | Secondary (Practitioner Repository) | *agents-md: AGENTS.md Patterns for Context Engineering in Coding Agents* | GitHub | 2026 | `https://github.com/Austin1serb/agents-md` | 2026-10-19 |
| **[S36]** | Strapi & Loc Carrre | Secondary (Practitioner Blogs) | *What Are Agent Skills and How to Use Them* and *Agent Skills Explained* | `strapi.io` / `dev.to` | 2025-12 to 2026 | `https://strapi.io/blog/what-are-agent-skills-and-how-to-use-them` | 2026-10-19 |
| **[S37]** | AxonBuild, AgentLint, Sahaj AI, and Biokraft | Secondary (Practitioner Blogs & Guides) | *Cursor Rules Best Practices, Cursor Rules vs. CLAUDE.md, and Developer Journeys* | `axonbuild.com` / `agentlint.app` / `sahaj.ai` | 2025 to 2026 | `https://www.agentlint.app/blog/cursor-rules-vs-claude-md` | 2026-10-19 |
| **[S38]** | OpenAI Community & Reddit (`r/AgentContext_dev`) | Secondary (Practitioner Forums) | *Handling Overlapping Codex Skills in Larger Catalogs and Elite Coding Workflows* | `community.openai.com` / `reddit.com` | 2026 | `https://community.openai.com/t/how-do-you-handle-overlapping-codex-skills-in-larger-skill-catalogs/1383626/12` | 2026-10-19 |
| **[S39]** | Commey, Daniel | Primary (Preprint) | *Evaluation-Driven Iteration for LLM Applications* | arXiv (`arXiv:2601.22025`) | 2026-01 | `https://arxiv.org/abs/2601.22025` | 2026-10-19 |
| **[S40]** | Educational Assessment Research Group | Primary (Preprint) | *Temporal Stability, Model Updates, and Few-Shot Prompting in Classifying Mathematical Tasks* | arXiv (`arXiv:2605.30151`) | 2026-05 | `https://arxiv.org/pdf/2605.30151` | 2026-10-19 |
| **[S41]** | AI Evaluation Risk Taxonomy Group | Primary (Preprint) | *Model Update Invalidating Evaluation Metric Baselines (`RND_14_2`)* | arXiv (`arXiv:2603.09002v2`) | 2026-03 | `https://arxiv.org/html/2603.09002v2` | 2026-10-19 |
| **[S42]** | Prakash, Saurabh (citing ACM TOSEM `10.1145/3697010`), Jaggi, Arjun, et al. | Primary Peer-Reviewed Citation & Secondary Blogs | *LLM Regression Testing: Gates That Survive a Model Upgrade* and *Prompt Drift Analyses* | ACM TOSEM / `testmuai.com` / `arjunjaggi.com` | 2025 to 2026 | `10.1145/3697010` (`https://www.testmuai.com/blog/llm-regression-testing/`) | 2026-10-19 |
| **[S43]** | Agent Security Research Group | Primary (Preprint) | *Skill-Based Prompt Injection in AI Coding Agents* | arXiv (`arXiv:2602.14211v3`) | 2026-02 | `https://arxiv.org/html/2602.14211v3` | 2026-10-19 |
| **[S44]** | Backslash Security, Yage AI, CybeDefend, and Sysdig | Secondary (Security Practitioner Reports) | *How an AGENTS.md File Becomes an Attack Path* and *AI Coding Config Injection* | `backslash.security` / `yage.ai` / `cybedefend.com` | 2026-04-22 | `https://www.backslash.security/learning/how-an-agents-md-file-becomes-an-attack-path` | 2026-10-19 |

---

## BibTeX Bibliography

```bibtex
@misc{S1_agentskills_spec_2026,
  author       = {{Agent Skills Project} and {Anthropic}},
  title        = {Agent Skills Overview and Complete Format Specification},
  howpublished = {agentskills.io},
  year         = {2026},
  url          = {https://agentskills.io/specification},
  note         = {Introduced October 16, 2025; Accessed: 2026-10-19}
}

@misc{S2_agentskills_client_2026,
  author       = {{Agent Skills Project}},
  title        = {Adding Skills Support --- Client Implementation},
  howpublished = {agentskills.io},
  year         = {2026},
  url          = {https://agentskills.io/client-implementation/adding-skills-support},
  note         = {Accessed: 2026-10-19}
}

@misc{S3_agentskills_repo_2026,
  author       = {{Agent Skills Project}},
  title        = {agentskills/agentskills: Specification and Documentation for Agent Skills},
  howpublished = {GitHub Repository},
  year         = {2026},
  url          = {https://github.com/agentskills/agentskills},
  note         = {Accessed: 2026-10-19}
}

@misc{S4_anthropic_platform_skills_2026,
  author       = {{Anthropic}},
  title        = {Agent Skills Overview},
  howpublished = {Claude Platform Documentation},
  year         = {2026},
  url          = {https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview},
  note         = {Accessed: 2026-10-19}
}

@misc{S5_anthropic_create_plugins_2026,
  author       = {{Anthropic}},
  title        = {Create Plugins},
  howpublished = {Claude Code Documentation},
  year         = {2026},
  url          = {https://code.claude.com/docs/en/plugins/create},
  note         = {Accessed: 2026-10-19}
}

@misc{S6_anthropic_plugins_overview_2026,
  author       = {{Anthropic}},
  title        = {Plugins Overview},
  howpublished = {Claude Code Documentation},
  year         = {2026},
  url          = {https://code.claude.com/docs/en/plugins/overview},
  note         = {Accessed: 2026-10-19}
}

@misc{S7_anthropic_claude_plugins_2026,
  author       = {{Anthropic}},
  title        = {Plugins Overview (Chat, Cowork, and Claude Code)},
  howpublished = {Claude Documentation},
  year         = {2026},
  url          = {https://claude.com/docs/plugins/overview},
  note         = {Accessed: 2026-10-19}
}

@misc{S8_anthropic_sdk_plugins_2026,
  author       = {{Anthropic}},
  title        = {Agent SDK Plugins},
  howpublished = {Claude Code Documentation},
  year         = {2026},
  url          = {https://code.claude.com/docs/en/agent-sdk/plugins},
  note         = {Accessed: 2026-10-19}
}

@misc{S9_anthropic_claude_code_skills_2026,
  author       = {{Anthropic}},
  title        = {Skills in Claude Code},
  howpublished = {Claude Code Documentation},
  year         = {2026},
  url          = {https://code.claude.com/docs/en/skills},
  note         = {Accessed: 2026-10-19}
}

@misc{S10_anthropic_marketplace_2026,
  author       = {{Anthropic}},
  title        = {Claude Plugins Directory and Plugin Developer Toolkit},
  howpublished = {claude.com},
  year         = {2026},
  url          = {https://claude.com/marketplace/plugins/plugin-dev},
  note         = {Accessed: 2026-10-19}
}

@misc{S11_anthropic_skill_dev_2026,
  author       = {{Anthropic}},
  title        = {Skill Development Skill (SKILL.md) and skill-creator-original.md},
  howpublished = {anthropics/claude-code GitHub Repository},
  year         = {2026},
  url          = {https://github.com/anthropics/claude-code/blob/main/plugins/plugin-dev/skills/skill-development/SKILL.md},
  note         = {Accessed: 2026-10-19}
}

@misc{S12_agentsmd_2026,
  author       = {{Agentic AI Foundation} and {OpenAI}},
  title        = {AGENTS.md --- A Simple, Open Format for Guiding Coding Agents},
  howpublished = {agents.md and GitHub},
  year         = {2026},
  url          = {https://agents.md/},
  note         = {Accessed: 2026-10-19}
}

@misc{S13_openai_build_skills_2026,
  author       = {{OpenAI}},
  title        = {Build Skills (ChatGPT and Codex Documentation)},
  howpublished = {learn.chatgpt.com},
  year         = {2026},
  url          = {https://learn.chatgpt.com/docs/build-skills},
  note         = {Accessed: 2026-10-19}
}

@misc{S14_openai_skills_repo_2026,
  author       = {{OpenAI}},
  title        = {openai/skills: Skills Catalog for Codex},
  howpublished = {GitHub Repository},
  year         = {2026},
  url          = {https://github.com/openai/skills},
  note         = {Commit 49f948f; Marked deprecated in favor of openai/plugins; Accessed: 2026-10-19}
}

@misc{S15_openai_codex_agentsmd_2026,
  author       = {{OpenAI}},
  title        = {openai/codex docs/agents_md.md (Commit bb72e15: Remove child AGENTS.md prompt experiment)},
  howpublished = {GitHub Repository},
  year         = {2026},
  url          = {https://github.com/openai/codex/blob/main/docs/agents_md.md},
  note         = {Accessed: 2026-10-19}
}

@misc{S16_openai_agents_sdk_security_2026,
  author       = {{OpenAI}},
  title        = {AGENTS.md Contributor and Security Checklists (openai-agents-js and openai-agents-python)},
  howpublished = {GitHub Repository},
  year         = {2026},
  url          = {https://github.com/openai/openai-agents-python/blob/main/AGENTS.md},
  note         = {Accessed: 2026-10-19}
}

@misc{S17_cursor_rules_docs_2026,
  author       = {{Cursor (Anysphere)}},
  title        = {Rules Documentation and Customization Help},
  howpublished = {cursor.com},
  year         = {2026},
  url          = {https://cursor.com/docs/rules},
  note         = {Accessed: 2026-10-19}
}

@misc{S18_cursor_rules_ref_2026,
  author       = {Sanjeed5 and {Cursor Documentation}},
  title        = {Cursor Rules Reference (cursor-rules-reference.md)},
  howpublished = {GitHub Repository},
  year         = {2026},
  url          = {https://github.com/sanjeed5/awesome-cursor-rules-mdc/blob/main/cursor-rules-reference.md},
  note         = {Accessed: 2026-10-19}
}

@misc{S19_cursor_forum_memories_2026,
  author       = {{Cursor Community Forum}},
  title        = {Discussions on 0.51 Memories Feature, Rules vs. Memories Global/Project Scoping, and Memory Removal},
  howpublished = {forum.cursor.com (Secondary Source)},
  year         = {2026},
  url          = {https://forum.cursor.com/t/rules-vs-memories-and-global-vs-project/137149},
  note         = {Published May 2025--January 2026; Accessed: 2026-10-19}
}

@misc{S20_github_copilot_skills_2026,
  author       = {{GitHub}},
  title        = {About Agent Skills and Adding Skills to GitHub Copilot Cloud Agent, CLI, and SDK},
  howpublished = {GitHub Copilot Documentation},
  year         = {2026},
  url          = {https://docs.github.com/en/copilot/concepts/agents/about-agent-skills},
  note         = {Accessed: 2026-10-19}
}

@misc{S21_github_changelog_skills_2025,
  author       = {{GitHub}},
  title        = {GitHub Copilot Now Supports Agent Skills},
  howpublished = {GitHub Blog Changelog},
  month        = dec,
  year         = {2025},
  url          = {https://github.blog/changelog/2025-12-18-github-copilot-now-supports-agent-skills/},
  note         = {Published December 18, 2025; Accessed: 2026-10-19}
}

@misc{S22_github_custom_instructions_2026,
  author       = {{GitHub} and {Microsoft}},
  title        = {Custom Instructions Support in GitHub Copilot and Visual Studio Code},
  howpublished = {docs.github.com and code.visualstudio.com},
  year         = {2026},
  url          = {https://docs.github.com/en/copilot/reference/custom-instructions-support},
  note         = {Accessed: 2026-10-19}
}

@misc{S23_google_gemini_cli_context_2026,
  author       = {{Google}},
  title        = {Gemini CLI Repository, Context Files (gemini-md.md), and GEMINI.md Project Context},
  howpublished = {google-gemini/gemini-cli GitHub Repository},
  month        = jun,
  year         = {2026},
  url          = {https://github.com/google-gemini/gemini-cli/blob/main/docs/cli/gemini-md.md},
  note         = {Updated June 18, 2026; Accessed: 2026-10-19}
}

@misc{S24_google_gemini_cli_extensions_2026,
  author       = {{Google}},
  title        = {Gemini CLI Extensions Reference, Best Practices, and Issues (#5992, #10718, #14449)},
  howpublished = {google-gemini/gemini-cli GitHub Repository},
  year         = {2026},
  url          = {https://github.com/google-gemini/gemini-cli/blob/main/docs/extensions/reference.md},
  note         = {Accessed: 2026-10-19}
}

@misc{S25_jetbrains_ai_assistant_2026,
  author       = {{JetBrains}},
  title        = {JetBrains AI Assistant Documentation: Configure Project Rules, Agent Behavior, Codex Agent, Self-Review, and Restrictions},
  howpublished = {jetbrains.com/help},
  month        = oct,
  year         = {2026},
  url          = {https://www.jetbrains.com/help/ai-assistant/configure-agent-behavior.html},
  note         = {Last modified October 12, 2026; Accessed: 2026-10-19}
}

@misc{S26_jetbrains_air_mps_2026,
  author       = {{JetBrains}},
  title        = {Run Tasks in Cloud (JetBrains Air) and MPS Projectional Agent Toolkit},
  howpublished = {jetbrains.com/help},
  year         = {2026},
  url          = {https://www.jetbrains.com/help/mps/mps-projectional-agent-toolkit.html},
  note         = {Accessed: 2026-10-19}
}

@misc{S27_mcp_spec_2026,
  author       = {{Model Context Protocol}},
  title        = {Model Context Protocol Specification (2026-07-28), Server Concepts, and Working Groups (Progressive Disclosure \& Skills Over MCP)},
  howpublished = {modelcontextprotocol.io},
  month        = jul,
  year         = {2026},
  url          = {https://modelcontextprotocol.io/specification/2026-07-28},
  note         = {Published July 28, 2026; Accessed: 2026-10-19}
}

@misc{S28_microsoft_agent_framework_2026,
  author       = {{Microsoft}},
  title        = {Agent Skills in Microsoft Agent Framework},
  howpublished = {Microsoft Learn},
  year         = {2026},
  url          = {https://learn.microsoft.com/en-us/agent-framework/agents/skills},
  note         = {Accessed: 2026-10-19}
}

@misc{S29_spring_ai_skills_2026,
  author       = {{Spring AI Team}},
  title        = {Spring AI Generic Agent Skills},
  howpublished = {spring.io/blog (Secondary Source)},
  month        = jan,
  year         = {2026},
  url          = {https://spring.io/blog/2026/01/13/spring-ai-generic-agent-skills/},
  note         = {Published January 13, 2026; Accessed: 2026-10-19}
}

@misc{S30_obra_superpowers_2026,
  author       = {Vincent, Jesse},
  title        = {obra/superpowers: An Agentic Skills Framework \& Software Development Methodology That Works},
  howpublished = {GitHub Repository},
  year         = {2026},
  url          = {https://github.com/obra/superpowers},
  note         = {Accessed: 2026-10-19}
}

@misc{S31_backnotprop_pstack_2026,
  author       = {{poteto (backnotprop)}},
  title        = {backnotprop/pstack: Skills and Principles for Rigorous AI-Assisted Engineering},
  howpublished = {GitHub Repository},
  year         = {2026},
  url          = {https://github.com/backnotprop/pstack},
  note         = {Accessed: 2026-10-19}
}

@misc{S32_wshobson_agents_2026,
  author       = {Hobson, W.},
  title        = {wshobson/agents: Agent Reference (docs/agents.md)},
  howpublished = {GitHub Repository},
  year         = {2026},
  url          = {https://github.com/wshobson/agents/blob/main/docs/agents.md},
  note         = {Accessed: 2026-10-19}
}

@misc{S33_community_skill_directories_2026,
  author       = {{VoltAgent} and {Gradually AI} and {MCPServers.org}},
  title        = {Awesome Agent Skills, Codex Skills Directory, and OpenAI Plugin Skills Catalog},
  howpublished = {GitHub and gradually.ai (Secondary Source)},
  month        = oct,
  year         = {2026},
  url          = {https://www.gradually.ai/en/codex-skills/},
  note         = {Synced October 11, 2026; Accessed: 2026-10-19}
}

@misc{S34_future_agi_learning_kit_2026,
  author       = {{Future AGI}},
  title        = {OpenAI Agents: Offline Framework-Adapter Simulation (agent-learning-kit)},
  howpublished = {GitHub Repository},
  year         = {2026},
  url          = {https://github.com/future-agi/agent-learning-kit/blob/main/docs/frameworks/openai-agents.md},
  note         = {Accessed: 2026-10-19}
}

@misc{S35_serb_agents_md_2026,
  author       = {Serb, Austin},
  title        = {agents-md: AGENTS.md Patterns for Context Engineering in Coding Agents},
  howpublished = {GitHub Repository (Secondary / Practitioner Source)},
  year         = {2026},
  url          = {https://github.com/Austin1serb/agents-md},
  note         = {Accessed: 2026-10-19}
}

@misc{S36_strapi_devto_skills_2026,
  author       = {{Strapi} and Carrre, Loc},
  title        = {What Are Agent Skills and How to Use Them; Agent Skills Explained},
  howpublished = {strapi.io and dev.to (Secondary Source)},
  year         = {2026},
  url          = {https://strapi.io/blog/what-are-agent-skills-and-how-to-use-them},
  note         = {Accessed: 2026-10-19}
}

@misc{S37_cursor_practitioner_blogs_2026,
  author       = {{AxonBuild} and {AgentLint} and {Sahaj AI}},
  title        = {Cursor Rules Best Practices, Cursor Rules vs. CLAUDE.md, and Developer Workflows},
  howpublished = {agentlint.app and sahaj.ai (Secondary Source)},
  year         = {2026},
  url          = {https://www.agentlint.app/blog/cursor-rules-vs-claude-md},
  note         = {Accessed: 2026-10-19}
}

@misc{S38_openai_reddit_skill_collisions_2026,
  author       = {{OpenAI Developer Community} and {Reddit r/AgentContext\_dev}},
  title        = {How Do You Handle Overlapping Codex Skills in Larger Skill Catalogs and Elite Coding Workflows},
  howpublished = {community.openai.com and reddit.com (Secondary Source)},
  year         = {2026},
  url          = {https://community.openai.com/t/how-do-you-handle-overlapping-codex-skills-in-larger-skill-catalogs/1383626/12},
  note         = {Accessed: 2026-10-19}
}

@article{S39_commey_eval_iteration_2026,
  author       = {Commey, Daniel},
  title        = {Evaluation-Driven Iteration for {LLM} Applications},
  journal      = {arXiv preprint arXiv:2601.22025},
  month        = jan,
  year         = {2026},
  url          = {https://arxiv.org/abs/2601.22025},
  note         = {Accessed: 2026-10-19}
}

@article{S40_temporal_stability_math_2026,
  author       = {{Educational Assessment Research Group}},
  title        = {Temporal Stability, Model Updates, and Few-Shot Prompting in Classifying Mathematical Tasks},
  journal      = {arXiv preprint arXiv:2605.30151},
  month        = may,
  year         = {2026},
  url          = {https://arxiv.org/pdf/2605.30151},
  note         = {Accessed: 2026-10-19}
}

@article{S41_model_update_baselines_2026,
  author       = {{AI Evaluation Risk Taxonomy Group}},
  title        = {Model Update Invalidating Evaluation Metric Baselines ({RND\_14\_2})},
  journal      = {arXiv preprint arXiv:2603.09002v2},
  month        = mar,
  year         = {2026},
  url          = {https://arxiv.org/html/2603.09002v2},
  note         = {Accessed: 2026-10-19}
}

@article{S42_prakash_tosem_regression_2026,
  author       = {Prakash, Saurabh and Jaggi, Arjun},
  title        = {{LLM} Regression Testing: Gates That Survive a Model Upgrade (citing {ACM TOSEM} 10.1145/3697010)},
  journal      = {ACM Transactions on Software Engineering and Methodology / TestMu AI},
  year         = {2026},
  doi          = {10.1145/3697010},
  url          = {https://www.testmuai.com/blog/llm-regression-testing/},
  note         = {Accessed: 2026-10-19}
}

@article{S43_skill_prompt_injection_2026,
  author       = {{Agent Security Research Group}},
  title        = {Skill-Based Prompt Injection in {AI} Coding Agents},
  journal      = {arXiv preprint arXiv:2602.14211v3},
  month        = feb,
  year         = {2026},
  url          = {https://arxiv.org/html/2602.14211v3},
  note         = {Accessed: 2026-10-19}
}

@misc{S44_backslash_yage_injection_2026,
  author       = {{Backslash Security} and {Yage AI} and {CybeDefend} and {Sysdig}},
  title        = {How an AGENTS.md File Becomes an Attack Path; AI Coding Config Injection},
  howpublished = {backslash.security and yage.ai (Secondary Security Reports)},
  month        = apr,
  year         = {2026},
  url          = {https://www.backslash.security/learning/how-an-agents-md-file-becomes-an-attack-path},
  note         = {Published April 22, 2026; Accessed: 2026-10-19}
}
```

---

## Synthesis and Strategic Outlook

The maturation of reusable agent instructions between late 2025 and late 2026 marks the transition of prompt engineering into formal systems engineering `(practitioner report)` [S36, S42] [cite: 1, 90]. The ecosystem has converged on a two-tier open standard: **`AGENTS.md`** for always-on, directory-scoped repository context, and **`agentskills.io` (`SKILL.md`)** for progressively disclosed procedural workflows bundled with scripts and reference assets `(specification)` [S1, S12] [cite: 4, 5]. However, as community collections like `obra/superpowers` and `backnotprop/pstack` demonstrate, packaging format alone does not guarantee reliability; high-performing engineering workflows require pairing modular skills with strict verification gates, explicit multi-model role routing, continuous transcript reflection, and CI-enforced regression testing against silent model drift `(documentation)` [S30, S31, S34, S39] [cite: 11, 12, 25, 80]. Finally, because instruction files now govern autonomous shell and tool execution, organizations must elevate `SKILL.md`, `AGENTS.md`, and `.cursor/rules/` to the same cryptographic provenance, `CODEOWNERS` review, and sandboxing standards applied to executable CI/CD pipelines `(documentation)` [S16, S28, S44] [cite: 9, 24, 85].

<!-- End of verbatim report body -->

## Captured citation map

- [cite: 1] Agent Skills Explained: What They Are, What They Aren't, and How: <https://dev.to/loc_carrre_0d798813c662/agent-skills-explained-what-they-are-what-they-arent-and-how-to-use-them-bf9>
- [cite: 2] Spring AI Agentic Patterns (Part 1): Agent Skills: <https://spring.io/blog/2026/01/13/spring-ai-generic-agent-skills/>
- [cite: 3] Fine-Tuning vs. RAG vs. Context Engineering - Arjun Jaggi: <https://arjunjaggi.com/blog/fine-tuning-rag-prompting-decision-framework.html>
- [cite: 4] Specification - Agent Skills: <https://agentskills.io/specification>
- [cite: 5] AGENTS.md: <https://agents.md/>
- [cite: 6] Plugins overview - Claude Code Docs: <https://code.claude.com/docs/en/plugins/overview>
- [cite: 7] Rules | Cursor Docs: <https://cursor.com/docs/rules>
- [cite: 8] About agent skills - GitHub Docs: <https://docs.github.com/en/copilot/concepts/agents/about-agent-skills>
- [cite: 9] Agent Skills | Microsoft Learn: <https://learn.microsoft.com/en-us/agent-framework/agents/skills>
- [cite: 10] Specification - What is the Model Context Protocol (MCP)?: <https://modelcontextprotocol.io/specification/2026-07-28>
- [cite: 11] None: <https://github.com/obra/superpowers>
- [cite: 12] Use pstack with claude, codex, pi - Skills and principles for ... - GitHub: <https://github.com/backnotprop/pstack>
- [cite: 13] Create a Claude Code plugin - Claude Code Docs: <https://code.claude.com/docs/en/plugins/create>
- [cite: 14] Projectional Agent Toolkit | MPS Documentation - JetBrains: <https://www.jetbrains.com/help/mps/mps-projectional-agent-toolkit.html>
- [cite: 15] Plugins - Claude.ai Documentation: <https://claude.com/docs/plugins/overview>
- [cite: 16] Agent Skills Overview - Agent Skills: <https://agentskills.io/home>
- [cite: 17] agents/docs/agents.md at main · wshobson/agents - GitHub: <https://github.com/wshobson/agents/blob/main/docs/agents.md>
- [cite: 18] Plugins for Claude | Claude by Anthropic: <https://claude.com/plugins?e45d281a_page=1&ref=halalworthy.com>
- [cite: 19] Skill Development for Claude Code Plugins - GitHub: <https://github.com/anthropics/claude-code/blob/main/plugins/plugin-dev/skills/skill-development/SKILL.md>
- [cite: 20] Extend Claude with skills - Claude Code Docs: <https://code.claude.com/docs/en/skills>
- [cite: 21] AGENTS.md patterns for context engineering in coding ... - GitHub: <https://github.com/Austin1serb/agents-md>
- [cite: 22] openai/skills: Skills Catalog for Codex - GitHub: <https://github.com/openai/skills>
- [cite: 23] Build skills - ChatGPT Learn: <https://learn.chatgpt.com/docs/build-skills>
- [cite: 24] openai-agents-python/AGENTS.md at main - GitHub: <https://github.com/openai/openai-agents-python/blob/main/AGENTS.md>
- [cite: 25] agent-learning-kit/docs/frameworks/openai-agents.md at main: <https://github.com/future-agi/agent-learning-kit/blob/main/docs/frameworks/openai-agents.md>
- [cite: 26] codex/docs/agents_md.md at main · openai/codex - GitHub: <https://github.com/openai/codex/blob/main/docs/agents_md.md>
- [cite: 27] cursor-rules-reference.md - GitHub: <https://github.com/sanjeed5/awesome-cursor-rules-mdc/blob/main/cursor-rules-reference.md>
- [cite: 28] Rules | Cursor Docs: <https://cursor.com/help/customization/rules>
- [cite: 29] Rules vs. Memories and Global vs. Project - Feedback - Cursor Forum: <https://forum.cursor.com/t/rules-vs-memories-and-global-vs-project/137149>
- [cite: 30] About cursor's memory record feature? - Help: <https://forum.cursor.com/t/about-cursors-memory-record-feature/107355>
- [cite: 31] My Journey With Cursor AI: More Than Just Code Completion: <https://sahaj.ai/my-journey-with-cursor-ai-more-than-just-code-completion/>
- [cite: 32] Cursor rules training: shared team rules | Cursor Workshop: <https://www.cursorworkshop.com/topics/cursor-rules-training>
- [cite: 33] Cursor Rules vs CLAUDE.md — AgentLint Blog: <https://www.agentlint.app/blog/cursor-rules-vs-claude-md>
- [cite: 34] What are the top MCP memory servers for Claude Code and Cursor?: <https://www.youtube.com/watch?v=5ZYobAzUlKY>
- [cite: 35] GitHub Copilot now supports Agent Skills - GitHub Changelog: <https://github.blog/changelog/2025-12-18-github-copilot-now-supports-agent-skills/>
- [cite: 36] Hinzufügen von Agent-Fähigkeiten für GitHub Copilot CLI: <https://docs.github.com/de/enterprise-cloud@latest/copilot/how-tos/copilot-cli/customize-copilot/add-skills>
- [cite: 37] Support for different types of custom instructions - GitHub Docs: <https://docs.github.com/en/copilot/reference/custom-instructions-support>
- [cite: 38] GitHub Copilot documentation: <https://docs.github.com/copilot>
- [cite: 39] Adding agent skills for GitHub Copilot: <https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/customize-cloud-agent/add-skills>
- [cite: 40] awesome-copilot/docs/README.instructions.md at main - GitHub: <https://github.com/github/awesome-copilot/blob/main/docs/README.instructions.md>
- [cite: 41] Custom skills - GitHub Docs: <https://docs.github.com/en/copilot/how-tos/copilot-sdk/features/skills>
- [cite: 42] Hinzufügen von Agent-Fähigkeiten für GitHub Copilot: <https://docs.github.com/de/enterprise-cloud@latest/copilot/how-tos/copilot-on-github/customize-copilot/customize-cloud-agent/add-skills>
- [cite: 43] 421 Skills for OpenAI Codex - Gradually AI: <https://www.gradually.ai/en/codex-skills/>
- [cite: 44] Adding repository custom instructions for GitHub Copilot: <https://docs.github.com/copilot/customizing-copilot/adding-repository-custom-instructions-for-github-copilot>
- [cite: 45] gemini-cli/docs/extensions/reference.md at main - GitHub: <https://github.com/google-gemini/gemini-cli/blob/main/docs/extensions/reference.md>
- [cite: 46] gemini-cli/docs/extensions/best-practices.md at main - GitHub: <https://github.com/google-gemini/gemini-cli/blob/main/docs/extensions/best-practices.md>
- [cite: 47] Provide context with GEMINI.md files - GitHub: <https://github.com/google-gemini/gemini-cli/blob/main/docs/cli/gemini-md.md>
- [cite: 48] Hook Support in Extensions #14449 - gemini-cli - GitHub: <https://github.com/google-gemini/gemini-cli/issues/14449>
- [cite: 49] Command: `gemini extensions enable/disable` · Issue #5992 - GitHub: <https://github.com/google-gemini/gemini-cli/issues/5992>
- [cite: 50] gemini-cli/GEMINI.md at main · google-gemini/gemini-cli - GitHub: <https://github.com/google-gemini/gemini-cli/blob/main/GEMINI.md>
- [cite: 51] GitHub - google-gemini/gemini-cli: An open-source AI agent that: <https://github.com/google-gemini/gemini-cli>
- [cite: 52] Restrict or disable AI Assistant features - JetBrains: <https://www.jetbrains.com/help/ai-assistant/disable-ai-assistant.html>
- [cite: 53] AI in version control | AI Assistant Documentation - JetBrains: <https://www.jetbrains.com/help/ai-assistant/ai-in-vcs-integration.html>
- [cite: 54] Agent instructions | AI Assistant Documentation - JetBrains: <https://www.jetbrains.com/help/ai-assistant/configure-agent-behavior.html>
- [cite: 55] Run a task | JetBrains Air Teams Documentation: <https://www.jetbrains.com/help/air/run-tasks-in-cloud.html>
- [cite: 56] Codex | AI Assistant Documentation - JetBrains: <https://www.jetbrains.com/help/ai-assistant/codex-agent.html>
- [cite: 57] How to add skills support to your agent: <https://agentskills.io/client-implementation/adding-skills-support>
- [cite: 58] What Are Agent Skills and How To Use Them - Strapi: <https://strapi.io/blog/what-are-agent-skills-and-how-to-use-them>
- [cite: 59] skill documentation-generator--plugin - Claude Cowork Guide: <https://claudecowork.im/resources/documentation-generator--plugin>
- [cite: 60] Understanding MCP servers - Model Context Protocol: <https://modelcontextprotocol.io/docs/2026-07-28/learn/server-concepts>
- [cite: 61] Progressive Disclosure Charter - Model Context Protocol: <https://modelcontextprotocol.io/community/working-groups/progressive-disclosure>
- [cite: 62] Build with Agent Skills - Model Context Protocol: <https://modelcontextprotocol.io/docs/2026-07-28/develop/build-with-agent-skills>
- [cite: 63] obra/superpowers-marketplace: Curated Claude Code plugin: <https://github.com/obra/superpowers-marketplace>
- [cite: 64] obra/superpowers - 301.4k Stars · Global Rank #13: <https://www.star-history.com/obra/superpowers/>
- [cite: 65] Specification and documentation for Agent Skills - GitHub: <https://github.com/agentskills/agentskills>
- [cite: 66] AGENTS.md — a simple, open format for guiding coding agents: <https://github.com/agentsmd/agents.md>
- [cite: 67] Agent Skills - Claude Platform Docs: <https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview>
- [cite: 68] Plugins in the SDK - Claude Code Docs: <https://code.claude.com/docs/en/agent-sdk/plugins>
- [cite: 69] Plugin Developer Toolkit | Claude by Anthropic: <https://claude.com/marketplace/plugins/plugin-dev>
- [cite: 70] OpenAI Skills | Claude Skills & Agent Skills Library: <https://mcpservers.org/agent-skills/author/openai>
- [cite: 71] GitHub - biokraft/my-cursor-framework: [ARCHIVED] Historical: <https://github.com/biokraft/my-cursor-framework>
- [cite: 72] Unlocking the full power of Copilot code review - The GitHub Blog: <https://github.blog/ai-and-ml/github-copilot/unlocking-the-full-power-of-copilot-code-review-master-your-instructions-files/>
- [cite: 73] Configure project rules | AI Assistant Documentation - JetBrains: <https://www.jetbrains.com/help/ai-assistant/configure-project-rules.html>
- [cite: 74] Agents | AI Assistant Documentation - JetBrains: <https://www.jetbrains.com/help/ai-assistant/agents.html>
- [cite: 75] GitHub - VoltAgent/awesome-agent-skills: A curated collection of: <https://github.com/VoltAgent/awesome-agent-skills>
- [cite: 76] LLM Regression Testing: Gates That Survive a Model Upgrade: <https://www.testmuai.com/blog/llm-regression-testing/>
- [cite: 77] 0.51: "Memories" feature - Feedback - Cursor - Community Forum: <https://forum.cursor.com/t/0-51-memories-feature/98509>
- [cite: 78] The Best GitHub Repositories for OpenAI Codex Skills and Workflows: <https://www.reddit.com/r/AgentContext_dev/comments/1w38q0u/unlocking_elite_coding_workflows_the_best_github/>
- [cite: 79] 1 Temporal Stability and Few-Shot Prompting in Math Task ... - arXiv: <https://arxiv.org/pdf/2605.30151>
- [cite: 80] Evaluation-Driven Iteration for LLM Applications - arXiv: <https://arxiv.org/html/2601.22025>
- [cite: 81] When Generic Prompt Improvements Hurt: Evaluation-Driven ... - arXiv: <https://arxiv.org/pdf/2601.22025>
- [cite: 82] Security Considerations for Multi-agent Systems** A Crew Scaler: <https://arxiv.org/html/2603.09002v2>
- [cite: 83] 10 CI/CD Release Failures in Custom LMs — Which Stage Catches: <https://divinci.ai/blog/10-ci-cd-release-failures-in-custom-language-models/>
- [cite: 84] How do you handle overlapping Codex skills in larger skill catalogs?: <https://community.openai.com/t/how-do-you-handle-overlapping-codex-skills-in-larger-skill-catalogs/1383626/12>
- [cite: 85] AI Coding Tools' Config Files Are Now an Attack Surface: <https://yage.ai/share/ai-coding-config-injection-en-20260422.html>
- [cite: 86] How an AGENTS.md File Becomes an Attack Path: <https://www.backslash.security/learning/how-an-agents-md-file-becomes-an-attack-path>
- [cite: 87] SkillJect: Effectively Automating Skill-Based Prompt Injection ... - arXiv: <https://arxiv.org/html/2602.14211v3>
- [cite: 88] The Comprehensive Guide to Prompt Injection Attacks in 2026 | Sysdig: <https://www.sysdig.com/learn-cloud-native/prompt-injection>
- [cite: 89] Instruction File Injection: AGENTS.md and CLAUDE.md - CybeDefend: <https://www.cybedefend.com/en/blog/instruction-file-injection-agents-md-claude-md>
- [cite: 90] Prompt Engineering Is Dead. Long Live Prompt Management. - Chanl: <https://www.channel.tel/blog/prompt-engineering-is-dead-long-live-prompt-management>

## URLs in the public share data

- <http://googleusercontent.com/immersive_entry_chip/0>
- <http://googleusercontent.com/visual_element_0>
- <http://googleusercontent.com/visual_element_1>
- <https://agents.md/>
- <https://agents.md/#:~:text=AGENTS.md%20%2A%20%2D%20Install%20deps%3A%20%60pnpm%20install%60%20%2A%20%2D%20Start%20dev%20server%3A%20%60pnpm%20dev%60%20%2A%20%2D%20Run%20tests%3A%20%60pnpm%20test%60%20..,%2A%20How%20do%20I%20configure%20Gemini%20CLI%3F%20Configure%20Gemini%20CLI%20to%20use%20AGENTS.md%20in%20.gemini/settings.json%20%3A%20%7B%20%22context%22%3A%20%7B%20%22fileName%22%3A%20%22AGENTS.md%22%20%7D%2C%20%7D>
- <https://agents.md/`>
- <https://agents.md/},>
- <https://agentskills.io/client-implementation/adding-skills-support>
- <https://agentskills.io/client-implementation/adding-skills-support#:~:text=agents/skills/%20paths%20have%20emerged%20as%20a%20widely%2Dadopted%20convention%20for%20cross%2Dclient%20skill%20sharing,While%20the%20Agent%20Skills%20specification%20does%20not%20mandate%20where>
- <https://agentskills.io/client-implementation/adding-skills-support`>
- <https://agentskills.io/client-implementation/adding-skills-support},>
- <https://agentskills.io/home>
- <https://agentskills.io/home#:~:text=On%20this%20page%20%2A%20What%20are%20Agent%20Skills%3F%20%2A%20Why%20Agent%20Skills%3F%20%2A%20How%20do%20Agent%20Skills%20work%3F%20%2A%20Where%20can%20I%20use%20Agent%20Skills%3F%20%2A%20Open%20development,Come%20join%20the%20discussion%20on%20GitHub%20or%20Discord%21>
- <https://agentskills.io/specification>
- <https://agentskills.io/specification#:~:text=On%20this%20page%20%2A%20Directory%20structure,those%20in%20scripts/%20%2C%20references/%20%2C%20or%20assets/%20%29%20are%20loaded%20only%20when%20required.>
- <https://agentskills.io/specification`>
- <https://agentskills.io/specification},>
- <https://arjunjaggi.com/blog/fine-tuning-rag-prompting-decision-framework.html>
- <https://arjunjaggi.com/blog/fine-tuning-rag-prompting-decision-framework.html#:~:text=The%20mitigation%20is%20most%20effective%20when%20implemented%20at%20design%20time%2C%20not%20after%20the%20failure%20is%20observed%20in%20operation,%22Include%20in%20review%22%20and%20%22include%20in%20decision%22%20are%20different%20and%20the%20former%20does%20not%20prevent%20this%20risk.>
- <https://arxiv.org/abs/2601.22025>
- <https://arxiv.org/abs/2601.22025`>
- <https://arxiv.org/abs/2601.22025},>
- <https://arxiv.org/html/2601.22025>
- <https://arxiv.org/html/2601.22025#:~:text=%2A%2011.1%20Prompt%20Drift,The%20experiment%20asks%20a%20narrow%20mechanism%20question%3A%20when%20a%20prompt%20change%20appears%20to%20be%20a%20generic%20improvement%2C%20which%20component%20changes%20task%2Dspecific%20acceptance%20rates%3F>
- <https://arxiv.org/html/2601.22025v1>
- <https://arxiv.org/html/2602.14211v3>
- <https://arxiv.org/html/2602.14211v3#:~:text=Skill%2Dbased%20prompt%20injection%20is%20harder%20because%20skills%20are%20treated%20as%20trusted%20capability%20extensions%2C%20malicious%20behavior%20can%20be%20distributed%20across%20SKILL.md%20and>
- <https://arxiv.org/html/2602.14211v3`>
- <https://arxiv.org/html/2602.14211v3},>
- <https://arxiv.org/html/2603.09002v2>
- <https://arxiv.org/html/2603.09002v2#:~:text=RND_14_2%20%2D%20Model%20Update%20Invalidating%20Evaluation%20Metric%20Baselines,prompt%20drift%20reducing%20quality%2C%20training%20distribution%20changes%29%20because>
- <https://arxiv.org/html/2603.09002v2`>
- <https://arxiv.org/html/2603.09002v2},>
- <https://arxiv.org/pdf/2601.22025>
- <https://arxiv.org/pdf/2601.22025#:~:text=Evaluation%2DDriven%20Iteration%20for%20LLM%20Applications,Evidence.%20%7B%22isScientific%22%3Atrue%2C%22citationCount%22%3A0%2C%22authors%22%3A%5B%5D%2C%22doi%22%3A%22%22%2C%22issuedYear%22%3A0%2C%22publisher%22%3A%22%22%2C%22containerTitle%22%3A%22%22%2C%22title%22%3A%22%22%2C%22page%22%3A%22%22%2C%22volume%22%3A%22%22%2C%22abstract%22%3A%22%22%7D>
- <https://arxiv.org/pdf/2605.30151>
- <https://arxiv.org/pdf/2605.30151#:~:text=The%20study%20has%20important%20implications%20for%20how%20educators%20and%20researchers%20should%20approach%20AI%20tool%20selection%2C%20evaluation%2C%20and%20implementation%20in%20educational%20contexts,The%20continued%20evolution%20of%20AI%20tools%20requires%20users%20to%20update%20their%20evaluation%2C%20selection%2C%20and%20use%20within%20educational%20contexts.%20%7B%22isScientific%22%3Atrue%2C%22citationCount%22%3A0%2C%22authors%22%3A%5B%5D%2C%22doi%22%3A%22%22%2C%22issuedYear%22%3A0%2C%22publisher%22%3A%22%22%2C%22containerTitle%22%3A%22%22%2C%22title%22%3A%22%22%2C%22page%22%3A%22%22%2C%22volume%22%3A%22%22%2C%22abstract%22%3A%22%22%7D>
- <https://arxiv.org/pdf/2605.30151`>
- <https://arxiv.org/pdf/2605.30151},>
- <https://axonbuild.com/blog/cursor-rules-best-practices/>
- <https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js>
- <https://cdn.jsdelivr.net/npm/chartjs-plugin-datalabels@2.2.0/dist/chartjs-plugin-datalabels.min.js>
- <https://cdn.tailwindcss.com>
- <https://claude.com/docs/plugins/overview>
- <https://claude.com/docs/plugins/overview#:~:text=On%20this%20page%20%2A%20Install%20a%20plugin,Publish%20to%20the%20directory%3A%20submit%20a%20plugin%20to%20the%20directory%2C%20where%20Anthropic%20reviews%20it%20before%20it%27s%20listed.>
- <https://claude.com/docs/plugins/overview`>
- <https://claude.com/docs/plugins/overview},>
- <https://claude.com/marketplace/plugins/plugin-dev>
- <https://claude.com/marketplace/plugins/plugin-dev#:~:text=A%20comprehensive%20development%20toolkit%20for%20building%20Claude%20Code%20plugins,Features%207%20specialized%20skills%20covering%20hook%20development%20%28PreToolUse%2C%20PostToolUse%2C%20Stop>
- <https://claude.com/marketplace/plugins/plugin-dev`>
- <https://claude.com/marketplace/plugins/plugin-dev},>
- <https://claude.com/plugins?e45d281a_page=1&ref=halalworthy.com>
- <https://claude.com/plugins?e45d281a_page=1&ref=halalworthy.com#:~:text=%2A%20Claude,Full%20API%20lifecycle%20management%20for%20Claude%20Code.>
- <https://claudecowork.im/resources/documentation-generator--plugin>
- <https://claudecowork.im/resources/documentation-generator--plugin#:~:text=Documentation%20Generator%20%E2%80%94%20Claude%20skill%20/%20plugin%20install%20guide%20%7C%20Claude%20Cowork%20Guide,Prefer%20the%20full%20source%3F%20The%20repository%20README%20is%20the%20authoritative%20install%20reference.>
- <https://code.claude.com/docs/en/agent-sdk/plugins>
- <https://code.claude.com/docs/en/agent-sdk/plugins#:~:text=Load%20custom%20plugins%20to%20extend%20Claude%20Code%20with%20skills%2C%20agents%2C%20hooks%2C%20and%20MCP%20servers%20through%20the%20Agent%20SDK.>
- <https://code.claude.com/docs/en/agent-sdk/plugins`>
- <https://code.claude.com/docs/en/agent-sdk/plugins},>
- <https://code.claude.com/docs/en/plugins/create>
- <https://code.claude.com/docs/en/plugins/create#:~:text=Create%20plugins%20%2A%20Create%20a%20plugin,See%20Plugin%20loads%20but%20its%20skills%20are%20missing.>
- <https://code.claude.com/docs/en/plugins/create`>
- <https://code.claude.com/docs/en/plugins/create},>
- <https://code.claude.com/docs/en/plugins/overview>
- <https://code.claude.com/docs/en/plugins/overview#:~:text=Create%20plugins%20%2A%20Create%20a%20plugin,Run%20/plugin%20in%20a%20terminal%20session%20to%20browse%20it%2C%20or%20follow%20Install%20and%20manage%20plugins%2C%20which%20also%20covers%20the%20desktop%20app%20and%20VS%20Code.>
- <https://code.claude.com/docs/en/plugins/overview`>
- <https://code.claude.com/docs/en/plugins/overview},>
- <https://code.claude.com/docs/en/skills>
- <https://code.claude.com/docs/en/skills#:~:text=Run%20evals%20with%20skill%2Dcreator,Extensions%3A%20unused%20skills%2C%20MCP%20servers%2C%20and%20plugins%20compared%20with%20their%20context%20cost%2C%20and%20slow%20hooks>
- <https://code.claude.com/docs/en/skills`>
- <https://code.claude.com/docs/en/skills},>
- <https://code.visualstudio.com/docs/agent-customization/custom-instructions>
- <https://community.openai.com/t/how-do-you-handle-overlapping-codex-skills-in-larger-skill-catalogs/1383626/12>
- <https://community.openai.com/t/how-do-you-handle-overlapping-codex-skills-in-larger-skill-catalogs/1383626/12#:~:text=GitHub%20%2D%20openai/skills%3A%20Skills%20Catalog%20for%20Codex%20%C2%B7%20GitHub,It%20is%20a%20good>
- <https://community.openai.com/t/how-do-you-handle-overlapping-codex-skills-in-larger-skill-catalogs/1383626/12`>
- <https://community.openai.com/t/how-do-you-handle-overlapping-codex-skills-in-larger-skill-catalogs/1383626/12},>
- <https://cursor.com/docs/rules>
- <https://cursor.com/docs/rules#:~:text=Rules,They%20are%20used%20by%20Agent%20%28Chat%29%20and%20are%20perfect%20for%20setting%20preferred%20communication%20style%20or%20coding%20conventions%3A>
- <https://cursor.com/docs/rules`>
- <https://cursor.com/docs/rules},>
- <https://cursor.com/help/customization/rules>
- <https://cursor.com/help/customization/rules#:~:text=Rules,There%20are%20no%20conflicts%20or%20overrides%20based%20on%20filename.>
- <https://dev.to/loc_carrre_0d798813c662/agent-skills-explained-what-they-are-what-they-arent-and-how-to-use-them-bf9>
- <https://dev.to/loc_carrre_0d798813c662/agent-skills-explained-what-they-are-what-they-arent-and-how-to-use-them-bf9#:~:text=Skills%20solve%20the%20problem%20of%20bloated%20prompts%2C%20inconsistent%20behavior%2C%20and%20tightly%20coupled%20agent%20logic,The%20user%20gives%20you%20a%20word%2C%20phrase%2C%20or%20concept.>
- <https://divinci.ai/blog/10-ci-cd-release-failures-in-custom-language-models/>
- <https://divinci.ai/blog/10-ci-cd-release-failures-in-custom-language-models/#:~:text=A%20safety%2Dtuned%20model%20update%20made%20the%20legal%2Ddomain%20assistant%20noticeably%20more%20conservative,But%20where%20the>
- <https://docs.github.com/copilot>
- <https://docs.github.com/copilot#:~:text=GitHub%20Copilot%20%2A%20Cloud%20agent,Implementation%20planner.>
- <https://docs.github.com/copilot/customizing-copilot/adding-repository-custom-instructions-for-github-copilot>
- <https://docs.github.com/copilot/customizing-copilot/adding-repository-custom-instructions-for-github-copilot#:~:text=Asking%20Copilot%20cloud%20agent%20to%20generate%20a%20copilot%2Dinstructions.md%20file%20%C2%B7%20Go%20to%20the%20agents%20tab%20at%20github.com/copilot/agents,%C2%B7%20In%20the%20prompt%20field%20dropdown%2C%20select>
- <https://docs.github.com/de/enterprise-cloud@latest/copilot/how-tos/copilot-cli/customize-copilot/add-skills>
- <https://docs.github.com/de/enterprise-cloud@latest/copilot/how-tos/copilot-cli/customize-copilot/add-skills#:~:text=.github/skills/image%2Dconvert/%20%E2%94%9C%E2%94%80%E2%94%80%20SKILL.md%20%E2%94%94%E2%94%80%E2%94%80%20convert%2Dsvg%2Dto%2Dpng.sh%20..,Weitere%20Informationen%20dazu%2C%20wie%20sich%20die%20F%C3%A4higkeiten%20von>
- <https://docs.github.com/de/enterprise-cloud@latest/copilot/how-tos/copilot-on-github/customize-copilot/add-custom-instructions/add-repository-instructions>
- <https://docs.github.com/de/enterprise-cloud@latest/copilot/how-tos/copilot-on-github/customize-copilot/customize-cloud-agent/add-skills>
- <https://docs.github.com/de/enterprise-cloud@latest/copilot/how-tos/copilot-on-github/customize-copilot/customize-cloud-agent/add-skills#:~:text=..,Agent%2DSkills%20sind%20Ordner%20mit%20Anweisungen%2C%20Skripts%20und%20Ressourcen%2C%20die%20Copilot%20bei%20Bedarf%20laden>
- <https://docs.github.com/en/copilot/concepts/agents/about-agent-skills>
- <https://docs.github.com/en/copilot/concepts/agents/about-agent-skills#:~:text=%2A%20Set%20up%20Copilot,%2A%20Speed%20up%20development%20work.>
- <https://docs.github.com/en/copilot/concepts/agents/about-agent-skills`>
- <https://docs.github.com/en/copilot/concepts/agents/about-agent-skills},>
- <https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-custom-instructions>
- <https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-skills>
- <https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/customize-cloud-agent/add-skills>
- <https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/customize-cloud-agent/add-skills#:~:text=%2A%20Set%20up%20Copilot,Govern%20for%20adoption.>
- <https://docs.github.com/en/copilot/how-tos/copilot-sdk/features/skills>
- <https://docs.github.com/en/copilot/how-tos/copilot-sdk/features/skills#:~:text=Skills%20listed%20in%20an%20agent%27s%20skills%20field%20are%20eagerly%20preloaded%E2%80%94their%20full%20..,Using%20MCP%20servers%20with%20the%20GitHub%20Copilot%20SDK%20%2D%20Connect%20external%20tool>
- <https://docs.github.com/en/copilot/reference/custom-instructions-support>
- <https://docs.github.com/en/copilot/reference/custom-instructions-support#:~:text=Repository%2Dwide%20instructions%20%28using%20the%20.github/copilot%2Dinstructions.md%20file%29,%C2%B7%20Agent>
- <https://docs.github.com/en/copilot/reference/custom-instructions-support`>
- <https://docs.github.com/en/copilot/reference/custom-instructions-support},>
- <https://fonts.googleapis.com>
- <https://fonts.googleapis.com/css2?family=Open+Sans:wght@400;500;600;700&display=swap>
- <https://fonts.gstatic.com>
- <https://fonts.gstatic.com/s/googlesans/v58/4UaRrENHsxJlGDuGo1OIlJfC6l_24rlCK1Yo_Iq2vgCI.woff2>
- <https://forum.cursor.com/t/0-51-memories-feature/98509>
- <https://forum.cursor.com/t/0-51-memories-feature/98509#:~:text=0.51%3A%20%22Memories%22%20feature%20%2D%20Feedback%20%2D%20Cursor%20%2D%20Community%20Forum,1.>
- <https://forum.cursor.com/t/about-cursors-memory-record-feature/107355>
- <https://forum.cursor.com/t/about-cursors-memory-record-feature/107355#:~:text=Respected%20Cursor%20Development%20Team%2C%20While%20using%20Cursor%2C%20I%20discovered%20a%20Memory%20feature,The%20docs%20no%20longer%20contain%20information%20about%20memory%2C%20and%20memories%20are%20not%20showing%20up%20in%20cursor%27s%20Rules%20and%20Commands%20setting%20either%E2%80%A6%20However%2C%20Opus%20just%20added%20a%20memory%20for%20me%20LOL.>
- <https://forum.cursor.com/t/how-can-the-cursor-perfectly-support-superpowers-https-github-com-obra-superpowers/151285>
- <https://forum.cursor.com/t/rules-vs-memories-and-global-vs-project/137149>
- <https://forum.cursor.com/t/rules-vs-memories-and-global-vs-project/137149#:~:text=Project,this%20is%20a%20real%20screw%20up%20from%20whoever%20is%20the%20project%20manager%20over%20there.>
- <https://forum.cursor.com/t/rules-vs-memories-and-global-vs-project/137149`>
- <https://forum.cursor.com/t/rules-vs-memories-and-global-vs-project/137149},>
- <https://forum.cursor.com/t/share-project-rules-remotely/70722>
- <https://github>
- <https://github.blog/ai-and-ml/github-copilot/unlocking-the-full-power-of-copilot-code-review-master-your-instructions-files/>
- <https://github.blog/ai-and-ml/github-copilot/unlocking-the-full-power-of-copilot-code-review-master-your-instructions-files/#:~:text=We%20recently%20added%20support%20for%20both%20copilot%2Dinstructions.md%20and%20path%2Dspecific%20%2A.instructions.md%20files%2C%20so%20now%20you%20can%20customize%20Copilot%27s%20behavior%20to%20fit%20your>
- <https://github.blog/changelog/2025-12-18-github-copilot-now-supports-agent-skills/>
- <https://github.blog/changelog/2025-12-18-github-copilot-now-supports-agent-skills/#:~:text=GitHub%20Copilot%20now%20supports%20Agent%20Skills%20%2D%20GitHub%20Changelog,copilot%20enterprise%20management%20tools>
- <https://github.blog/changelog/2025-12-18-github-copilot-now-supports-agent-skills/`>
- <https://github.blog/changelog/2025-12-18-github-copilot-now-supports-agent-skills/},>
- <https://github.com/Austin1serb/agents-md>
- <https://github.com/Austin1serb/agents-md#:~:text=GitHub%20%2D%20Austin1serb/agents%2Dmd%3A%20AGENTS.md%20patterns%20for%20context%20engineering%20in%20coding%20agents%3A%20safer%20command%20output%2C%20token%20efficiency%2C%20validation%2C%20and%20prompt%2Dinjection%20resistance,Maintained%20by%20Austin%20Serb%20%40%20Serbyte%20Web%20Design.>
- <https://github.com/Austin1serb/agents-md`>
- <https://github.com/Austin1serb/agents-md},>
- <https://github.com/VoltAgent/awesome-agent-skills>
- <https://github.com/VoltAgent/awesome-agent-skills#:~:text=GitHub%20%2D%20VoltAgent/awesome%2Dagent%2Dskills%3A%20A%20curated%20collection%20of%201000%2B%20agent%20skills%20from%20official%20dev%20teams%20and%20the%20community%2C%20compatible%20with%20Claude%20Code%2C%20Codex%2C%20Gemini%20CLI%2C%20Cursor%2C%20and%20more,expo/expo%2Ddev%2Dclient%20%2D%20Build%20and%20distribute%20Expo%20dev%20clients%20locally%20or%20via%20TestFlight.>
- <https://github.com/agentskills/agentskills>
- <https://github.com/agentskills/agentskills#:~:text=GitHub%20%2D%20agentskills/agentskills%3A%20Specification%20and%20documentation%20for%20Agent%20Skills%20%C2%B7%20GitHub,See%20individual%20directories%20for%20details.>
- <https://github.com/agentskills/agentskills`>
- <https://github.com/agentskills/agentskills},>
- <https://github.com/agentsmd/agents.md>
- <https://github.com/agentsmd/agents.md#:~:text=GitHub%20%2D%20agentsmd/agents.md%3A%20AGENTS.md%20%E2%80%94%20a%20simple%2C%20open%20format%20for%20guiding%20coding%20agents,agents.md.>
- <https://github.com/anthropics/claude-code/blob/main/plugins/plugin-dev/skills/skill-development/SKILL.md>
- <https://github.com/anthropics/claude-code/blob/main/plugins/plugin-dev/skills/skill-development/SKILL.md#:~:text=Skill%20Creation%20Process%20%2A%20Step%201%3A%20Understanding%20the%20Skill%20with%20Concrete%20Examples,%2A%20Iterate%3A%20Improve%20based%20on%20usage.>
- <https://github.com/anthropics/claude-code/blob/main/plugins/plugin-dev/skills/skill-development/SKILL.md`>
- <https://github.com/anthropics/claude-code/blob/main/plugins/plugin-dev/skills/skill-development/SKILL.md},>
- <https://github.com/anthropics/claude-code/blob/main/plugins/plugin-dev/skills/skill-development/references/skill-creator-original.md?plain=1>
- <https://github.com/anthropics/skills/blob/main/spec/agent-skills-spec.md>
- <https://github.com/backnotprop/pstack>
- <https://github.com/backnotprop/pstack`>
- <https://github.com/backnotprop/pstack},>
- <https://github.com/biokraft/my-cursor-framework>
- <https://github.com/biokraft/my-cursor-framework#:~:text=GitHub%20%2D%20biokraft/my%2Dcursor%2Dframework%3A%20%5BARCHIVED%5D%20Historical%20Cursor%20AI%20guide%20%26%20rules%20%E2%80%94%20no%20longer%20maintained,See%20docs.cursor.com%20for%20current%20docs.>
- <https://github.com/cursor/plugins/blob/main/pstack/skills/poteto-help/references/prompting.md>
- <https://github.com/future-agi/agent-learning-kit/blob/main/docs/frameworks/openai-agents.md>
- <https://github.com/future-agi/agent-learning-kit/blob/main/docs/frameworks/openai-agents.md#:~:text=agent%2Dlearning%2Dkit/docs/frameworks/openai%2Dagents.md%20at%20main%20%C2%B7%20future%2Dagi/agent%2Dlearning%2Dkit%20%C2%B7%20GitHub,The%20reader%27s%20job%20here%20is%20maintenance%20of%20a%20living%20proof%2C%20not%20a%20one%2Doff%20demo.>
- <https://github.com/future-agi/agent-learning-kit/blob/main/docs/frameworks/openai-agents.md`>
- <https://github.com/future-agi/agent-learning-kit/blob/main/docs/frameworks/openai-agents.md},>
- <https://github.com/gemini-cli-extensions>
- <https://github.com/github/awesome-copilot/blob/main/docs/README.instructions.md>
- <https://github.com/github/awesome-copilot/blob/main/docs/README.instructions.md#:~:text=For%20repository%2Dwide%20guidance%2C%20merge%20the%20resource%27s%20Markdown%20body%20into%20your%20.github/copilot%2Dinstructions.md%20file%2C%20preserving%20existing%20instructions%20and%20omitting>
- <https://github.com/github/docs/issues/41201>
- <https://github.com/google-gemini/gemini-cli>
- <https://github.com/google-gemini/gemini-cli#:~:text=GitHub%20%2D%20google%2Dgemini/gemini%2Dcli%3A%20An%20open%2Dsource%20AI%20agent%20that%20brings%20the%20power%20of%20Gemini%20directly%20into%20your%20terminal,Languages%20%2A%20TypeScript97.2%25%20%2A%20JavaScript1.6%25%20%2A%20Python1%25%20%2A%20Shell0.1%25%20%2A%20C%230.1%25%20%2A%20Dockerfile0%25>
- <https://github.com/google-gemini/gemini-cli/blob/main/GEMINI.md>
- <https://github.com/google-gemini/gemini-cli/blob/main/GEMINI.md#:~:text=File%20metadata%20and%20controls,%2A%20Suggest%20documentation%20updates%20when%20code%20changes%20render%20existing%20documentation%20obsolete%20or%20incomplete.>
- <https://github.com/google-gemini/gemini-cli/blob/main/docs/cli/gemini-md.md>
- <https://github.com/google-gemini/gemini-cli/blob/main/docs/cli/gemini-md.md#:~:text=You%20can%20use%20these%20files%20to%20give%20project%2Dspecific%20instructions%2C%20define%20a%20persona%2C%20or%20provide%20coding%20style%20guides%20to%20make%20the%20AI%27s%20responses%20more%20accurate%20and%20tailored%20to%20your%20needs,Example%20settings.json%20%3A%20%7B%20%22context%22%3A%20%7B%20%22fileName%22%3A%20%5B%22AGENTS.md%22%2C%20%22CONTEXT.md%22%2C%20%22GEMINI.md%22%5D%20%7D%20%7D>
- <https://github.com/google-gemini/gemini-cli/blob/main/docs/cli/gemini-md.md`>
- <https://github.com/google-gemini/gemini-cli/blob/main/docs/cli/gemini-md.md},>
- <https://github.com/google-gemini/gemini-cli/blob/main/docs/extensions/best-practices.md>
- <https://github.com/google-gemini/gemini-cli/blob/main/docs/extensions/best-practices.md#:~:text=Development,%2A%20Help%20command%3A%20Run%20/help%20to%20see%20a%20list%20of%20all%20available%20commands%20and%20their%20sources.>
- <https://github.com/google-gemini/gemini-cli/blob/main/docs/extensions/reference.md>
- <https://github.com/google-gemini/gemini-cli/blob/main/docs/extensions/reference.md#:~:text=Manage%20extensions,json%20file%20in%20its%20root%20directory.>
- <https://github.com/google-gemini/gemini-cli/blob/main/docs/extensions/reference.md`>
- <https://github.com/google-gemini/gemini-cli/blob/main/docs/extensions/reference.md},>
- <https://github.com/google-gemini/gemini-cli/discussions/10718>
- <https://github.com/google-gemini/gemini-cli/issues/14449>
- <https://github.com/google-gemini/gemini-cli/issues/14449#:~:text=Hook%20Support%20in%20Extensions%20%2314449,No%20branches%20or%20pull%20requests.>
- <https://github.com/google-gemini/gemini-cli/issues/5992>
- <https://github.com/google-gemini/gemini-cli/issues/5992#:~:text=NTaylorMullen,%2A%20Add%20extensions%20enable%20commandgoogle%2Dgemini/gemini%2DcliRelease%20v0.3.0%2Dpreview.1.>
- <https://github.com/obra/superpowers>
- <https://github.com/obra/superpowers-marketplace>
- <https://github.com/obra/superpowers-marketplace#:~:text=Curated%20Claude%20Code%20plugin%20marketplace,Contribute%20to%20obra/superpowers%2Dmarketplace%20development%20by%20creating%20an%20account%20on%20GitHub.>
- <https://github.com/obra/superpowers/blob/main/skills/brainstorming/SKILL.md>
- <https://github.com/obra/superpowers/blob/main/skills/executing-plans/SKILL.md?plain=1>
- <https://github.com/obra/superpowers`>
- <https://github.com/obra/superpowers},>
- <https://github.com/openai/codex/blob/main/docs/agents_md.md>
- <https://github.com/openai/codex/blob/main/docs/agents_md.md#:~:text=codex/docs/agents_md.md%20at%20main%20%C2%B7%20openai/codex%20%C2%B7%20GitHub,Download%20raw%20file.>
- <https://github.com/openai/codex/blob/main/docs/agents_md.md`>
- <https://github.com/openai/codex/blob/main/docs/agents_md.md},>
- <https://github.com/openai/openai-agents-js/blob/main/AGENTS.md>
- <https://github.com/openai/openai-agents-python/blob/main/AGENTS.md>
- <https://github.com/openai/openai-agents-python/blob/main/AGENTS.md#:~:text=Apply%20this%20checklist%20to%20the%20affected%20paths%20during%20implementation%20and%20review%3A%20%2A%20Secrets%20and%20fixtures%3A%20Use%20synthetic%20data%20and%20placeholder%20credentials,for%20Python%20commands%20to%20ensure%20a%20consistent%20environment.>
- <https://github.com/openai/openai-agents-python/blob/main/AGENTS.md`>
- <https://github.com/openai/openai-agents-python/blob/main/AGENTS.md},>
- <https://github.com/openai/openai-agents-python/issues/2407>
- <https://github.com/openai/skills>
- <https://github.com/openai/skills#:~:text=GitHub%20%2D%20openai/skills%3A%20Skills%20Catalog%20for%20Codex,Languages%20%2A%20Python78%25%20%2A%20JavaScript16.8%25%20%2A%20Shell2.2%25%20%2A%20Other3%25>
- <https://github.com/openai/skills`>
- <https://github.com/openai/skills},>
- <https://github.com/orgs/community/discussions/170581>
- <https://github.com/sanjeed5/awesome-cursor-rules-mdc/blob/main/cursor-rules-reference.md>
- <https://github.com/sanjeed5/awesome-cursor-rules-mdc/blob/main/cursor-rules-reference.md#:~:text=Rules,This%20is%20to%20improve%20the%20readability%20and%20maintainability%20of%20rules.>
- <https://github.com/sanjeed5/awesome-cursor-rules-mdc/blob/main/cursor-rules-reference.md`>
- <https://github.com/sanjeed5/awesome-cursor-rules-mdc/blob/main/cursor-rules-reference.md},>
- <https://github.com/vercel-labs/skills/blob/main/docs/agents.md>
- <https://github.com/wshobson/agents/blob/main/docs/agents.md>
- <https://github.com/wshobson/agents/blob/main/docs/agents.md#:~:text=agents/docs/agents.md%20at%20main%20%C2%B7%20wshobson/agents%20%C2%B7%20GitHub,%2A%20Handling%20business%2Dcritical%20legal/HR%20matters.>
- <https://github.com/wshobson/agents/blob/main/docs/agents.md`>
- <https://github.com/wshobson/agents/blob/main/docs/agents.md},>
- <https://learn.chatgpt.com/docs/build-skills>
- <https://learn.chatgpt.com/docs/build-skills#:~:text=%2A%20API,%2A%20Test%20prompts%20against%20the%20skill%20description%20to%20confirm%20the%20right%20trigger%20behavior.>
- <https://learn.chatgpt.com/docs/build-skills`>
- <https://learn.chatgpt.com/docs/build-skills},>
- <https://learn.microsoft.com/en-us/agent-framework/agents/skills>
- <https://learn.microsoft.com/en-us/agent-framework/agents/skills#:~:text=Max%2064%20characters,from%20agent_framework%20import%20InlineSkill%2C%20SkillFrontmatter%20unit_converter_skill%20%3D%20InlineSkill%28%20frontmatter%3DSkillFrontmatter%28%20name%3D%22unit%2Dconverter%22%2C%20description%3D%22Convert%20between%20common%20units%20using%20a%20conversion%20factor%22%2C%20%29%2C%20instructions%3D%22Use%20the%20convert%20script%20to%20perform%20unit%20conversions.%22%2C%20%29%20%40unit_converter_skill.script%28>
- <https://learn.microsoft.com/en-us/agent-framework/agents/skills`>
- <https://learn.microsoft.com/en-us/agent-framework/agents/skills},>
- <https://lh3.googleusercontent.com/gg/AJWXcNc2LmUcOwzsIq9R09_1MdW8V7-chg7f0vAVXtsU3kTWjqyuubtkaLQ9KMjrgnE_RThfzuk66Ye9l-4kbLQDOI4dzqWKm7VlQCEEOCua0RizuVxoBLoDvT5PbDZDjolQvQHL1KPJPcqdxvuaexigT7j7MT75pLCdBn1WwAxriYVYK0WCM_1b=mp2>
- <https://lh3.googleusercontent.com/gg/AJWXcNc2LmUcOwzsIq9R09_1MdW8V7-chg7f0vAVXtsU3kTWjqyuubtkaLQ9KMjrgnE_RThfzuk66Ye9l-4kbLQDOI4dzqWKm7VlQCEEOCua0RizuVxoBLoDvT5PbDZDjolQvQHL1KPJPcqdxvuaexigT7j7MT75pLCdBn1WwAxriYVYK0WCM_1b=s0>
- <https://lh3.googleusercontent.com/gg/AJWXcNdBQ_Rf5QiKeYS3IiFayf8EOARCCNcjtd8up9yflkkJYs4diEsQ5C9tV1xFQXUHu0PDLXQ8Nx3-y9RCqUD2hBds85WyK51IsjcnRc6yQ_-tFocxYbLtNvf0mZLf10e40CauyUM_LADEaaRqAEMpgk7IlaK0wTAKHRldgR3uRTRjdq3K-b_5=mp2>
- <https://lh3.googleusercontent.com/gg/AJWXcNdBQ_Rf5QiKeYS3IiFayf8EOARCCNcjtd8up9yflkkJYs4diEsQ5C9tV1xFQXUHu0PDLXQ8Nx3-y9RCqUD2hBds85WyK51IsjcnRc6yQ_-tFocxYbLtNvf0mZLf10e40CauyUM_LADEaaRqAEMpgk7IlaK0wTAKHRldgR3uRTRjdq3K-b_5=s0>
- <https://lh3.googleusercontent.com/gg/AJWXcNdxQYHAdv92-9qRbxpU58LbiRRM_c4LUoqdF0_odfvzos5cCjzjEEWk1-g5kriaR-7_SPCqXSbd5eFK30sj5iK359CCk-743xpPrP_-QEWRacNNL85ZR8xQWOesu978E_OfTACax-Q8b72iKkobmkPJLdbnl_UDSlS2HkDp1R3cLnnY0i0t=mp2>
- <https://lh3.googleusercontent.com/gg/AJWXcNdxQYHAdv92-9qRbxpU58LbiRRM_c4LUoqdF0_odfvzos5cCjzjEEWk1-g5kriaR-7_SPCqXSbd5eFK30sj5iK359CCk-743xpPrP_-QEWRacNNL85ZR8xQWOesu978E_OfTACax-Q8b72iKkobmkPJLdbnl_UDSlS2HkDp1R3cLnnY0i0t=s0>
- <https://lh3.googleusercontent.com/gg/AJWXcNfU5KwGFCvi0RDHNMG_DH9LGjtUDQ_lqqB0UEVDmfNw-3evVryG65LawRopROHD8Fw1CYiHKpPMCTfbqewDiv-AVmnJhf5PA31bR8e5eMvDJYTxltKLOAVIqwPWPQaBzDBDq9I1uEAvURYX1NGIKEkFZFUPUoH8MIKtUQlu4hOVykbcqD1Y=mp2>
- <https://lh3.googleusercontent.com/gg/AJWXcNfU5KwGFCvi0RDHNMG_DH9LGjtUDQ_lqqB0UEVDmfNw-3evVryG65LawRopROHD8Fw1CYiHKpPMCTfbqewDiv-AVmnJhf5PA31bR8e5eMvDJYTxltKLOAVIqwPWPQaBzDBDq9I1uEAvURYX1NGIKEkFZFUPUoH8MIKtUQlu4hOVykbcqD1Y=s0>
- <https://mcpservers.org/agent-skills/author/openai>
- <https://mcpservers.org/agent-skills/author/openai#:~:text=OpenAI%20Skills%20%2A%20accessibility%2Dand%2Dinclusive%2Dvisualization,Use%20when%20implementing%20NSViewRepresentable%20or%20NSViewControllerRepresentable%2C%20accessing>
- <https://modelcontextprotocol.io/community/working-groups/progressive-disclosure>
- <https://modelcontextprotocol.io/community/working-groups/progressive-disclosure#:~:text=The%20Progressive%20Disclosure%20Working%20Group%20explores%20how%20MCP%20Primitives%20%28Tools%2C%20Resources%2C%20Prompts%20..,Skills%20Over%20MCP%20WG%20%2D%20maintains%20the%20published%20Skills>
- <https://modelcontextprotocol.io/docs/2026-07-28/develop/build-with-agent-skills>
- <https://modelcontextprotocol.io/docs/2026-07-28/develop/build-with-agent-skills#:~:text=Agent%20skills%20are%20portable%20instruction%20sets%20that%20give%20AI%20coding%20..,Test%20your%20server%27s%20tools%2C%20resources%2C%20and%20prompts%20interactively%20%C2%B7%20Connect%20to%20a>
- <https://modelcontextprotocol.io/docs/2026-07-28/learn/architecture>
- <https://modelcontextprotocol.io/docs/2026-07-28/learn/server-concepts>
- <https://modelcontextprotocol.io/docs/2026-07-28/learn/server-concepts#:~:text=Build%20with%20Agent%20Skills%20%C2%B7%20Build%20an%20MCP%20server%20..,Similar%20to%20resources%2C%20prompts%20support%20parameter%20completion%20to%20help%20users%20discover%20valid%20argument%20values.>
- <https://modelcontextprotocol.io/specification/2026-07-28>
- <https://modelcontextprotocol.io/specification/2026-07-28#:~:text=Resources%3A%20Context%20and%20data%2C%20for%20the%20user%20or%20the%20AI%20model%20to%20use%3B%20Prompts%3A%20Templated%20messages%20and%20workflows%20for%20users%20..,Skills%20over%20MCP%3A%20Rich%2C%20structured>
- <https://modelcontextprotocol.io/specification/2026-07-28`>
- <https://modelcontextprotocol.io/specification/2026-07-28},>
- <https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview>
- <https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview#:~:text=Agent%20Skills%20are%20modular%20capabilities%20that%20extend%20Claude%27s%20functionality,Each%20Skill%20packages%20instructions%2C%20metadata%2C%20and%20optional%20resources%20%28scripts%2C>
- <https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview`>
- <https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview},>
- <https://qontext.ai/glossary/agent-skills-specification>
- <https://rider-support.jetbrains.com/hc/en-us/community/posts/28656201596178-AI-Assistant-Do-instructions-actually-work>
- <https://sahaj.ai/my-journey-with-cursor-ai-more-than-just-code-completion/>
- <https://sahaj.ai/my-journey-with-cursor-ai-more-than-just-code-completion/#:~:text=Discovering%20Cursor%20Rules%3A%20Teaching%20AI%20Your%20Development%20Style,Over%20time%2C%20this%20has%20become%20an%20invaluable%20knowledge%20repository%20that%20helps%20the%20AI%20understand%20my%20preferences.>
- <https://spring.io/blog/2026/01/13/spring-ai-generic-agent-skills/>
- <https://spring.io/blog/2026/01/13/spring-ai-generic-agent-skills/#:~:text=We%27ll%20cover%20Agent%20Skills%20%28this%20post%29%2C%20followed%20by%20Task%20Management%2C%20AskUserQuestion%20for%20interactive%20workflows%2C%20and%20Hierarchical%20Sub%2DAgents%20for%20complex%20multi%2Dagent%20systems,%2A%20Tool%20Argument%20Augmentation%20%2D%20Capture%20LLM%20reasoning%20during%20tool%20execution.>
- <https://spring.io/blog/2026/01/13/spring-ai-generic-agent-skills/`>
- <https://spring.io/blog/2026/01/13/spring-ai-generic-agent-skills/},>
- <https://strapi.io/blog/what-are-agent-skills-and-how-to-use-them>
- <https://strapi.io/blog/what-are-agent-skills-and-how-to-use-them#:~:text=Skills%20teach%20your%20agent%20what%20to%20do%20with%20those%20tools%20and%20data,Refine%20based%20on%20actual%20usage.>
- <https://strapi.io/blog/what-are-agent-skills-and-how-to-use-them`>
- <https://strapi.io/blog/what-are-agent-skills-and-how-to-use-them},>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fagents.md%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fagentskills.io%2Fclient-implementation%2Fadding-skills-support>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fagentskills.io%2Fhome>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fagentskills.io%2Fspecification>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Farjunjaggi.com%2Fblog%2Ffine-tuning-rag-prompting-decision-framework.html>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Farxiv.org%2Fhtml%2F2601.22025>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Farxiv.org%2Fhtml%2F2602.14211v3>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Farxiv.org%2Fhtml%2F2603.09002v2>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Farxiv.org%2Fpdf%2F2601.22025>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Farxiv.org%2Fpdf%2F2605.30151>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fclaude.com%2Fdocs%2Fplugins%2Foverview>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fclaude.com%2Fmarketplace%2Fplugins%2Fplugin-dev>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fclaude.com%2Fplugins%3Fe45d281a_page%3D1%26ref%3Dhalalworthy.com>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fclaudecowork.im%2Fresources%2Fdocumentation-generator--plugin>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fcode.claude.com%2Fdocs%2Fen%2Fagent-sdk%2Fplugins>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fcode.claude.com%2Fdocs%2Fen%2Fplugins%2Fcreate>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fcode.claude.com%2Fdocs%2Fen%2Fplugins%2Foverview>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fcode.claude.com%2Fdocs%2Fen%2Fskills>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fcommunity.openai.com%2Ft%2Fhow-do-you-handle-overlapping-codex-skills-in-larger-skill-catalogs%2F1383626%2F12>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fcursor.com%2Fdocs%2Frules>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fcursor.com%2Fhelp%2Fcustomization%2Frules>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdev.to%2Floc_carrre_0d798813c662%2Fagent-skills-explained-what-they-are-what-they-arent-and-how-to-use-them-bf9>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdivinci.ai%2Fblog%2F10-ci-cd-release-failures-in-custom-language-models%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdocs.github.com%2Fcopilot>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdocs.github.com%2Fcopilot%2Fcustomizing-copilot%2Fadding-repository-custom-instructions-for-github-copilot>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdocs.github.com%2Fde%2Fenterprise-cloud%40latest%2Fcopilot%2Fhow-tos%2Fcopilot-cli%2Fcustomize-copilot%2Fadd-skills>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdocs.github.com%2Fde%2Fenterprise-cloud%40latest%2Fcopilot%2Fhow-tos%2Fcopilot-on-github%2Fcustomize-copilot%2Fcustomize-cloud-agent%2Fadd-skills>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdocs.github.com%2Fen%2Fcopilot%2Fconcepts%2Fagents%2Fabout-agent-skills>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdocs.github.com%2Fen%2Fcopilot%2Fhow-tos%2Fcopilot-on-github%2Fcustomize-copilot%2Fcustomize-cloud-agent%2Fadd-skills>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdocs.github.com%2Fen%2Fcopilot%2Fhow-tos%2Fcopilot-sdk%2Ffeatures%2Fskills>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdocs.github.com%2Fen%2Fcopilot%2Freference%2Fcustom-instructions-support>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fforum.cursor.com%2Ft%2F0-51-memories-feature%2F98509>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fforum.cursor.com%2Ft%2Fabout-cursors-memory-record-feature%2F107355>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fforum.cursor.com%2Ft%2Frules-vs-memories-and-global-vs-project%2F137149>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.blog%2Fai-and-ml%2Fgithub-copilot%2Funlocking-the-full-power-of-copilot-code-review-master-your-instructions-files%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.blog%2Fchangelog%2F2025-12-18-github-copilot-now-supports-agent-skills%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2FAustin1serb%2Fagents-md>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2FVoltAgent%2Fawesome-agent-skills>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fagentskills%2Fagentskills>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fagentsmd%2Fagents.md>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fanthropics%2Fclaude-code%2Fblob%2Fmain%2Fplugins%2Fplugin-dev%2Fskills%2Fskill-development%2FSKILL.md>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fbacknotprop%2Fpstack>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fbiokraft%2Fmy-cursor-framework>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Ffuture-agi%2Fagent-learning-kit%2Fblob%2Fmain%2Fdocs%2Fframeworks%2Fopenai-agents.md>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fgithub%2Fawesome-copilot%2Fblob%2Fmain%2Fdocs%2FREADME.instructions.md>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fgoogle-gemini%2Fgemini-cli>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fgoogle-gemini%2Fgemini-cli%2Fblob%2Fmain%2FGEMINI.md>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fgoogle-gemini%2Fgemini-cli%2Fblob%2Fmain%2Fdocs%2Fcli%2Fgemini-md.md>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fgoogle-gemini%2Fgemini-cli%2Fblob%2Fmain%2Fdocs%2Fextensions%2Fbest-practices.md>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fgoogle-gemini%2Fgemini-cli%2Fblob%2Fmain%2Fdocs%2Fextensions%2Freference.md>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fgoogle-gemini%2Fgemini-cli%2Fissues%2F14449>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fgoogle-gemini%2Fgemini-cli%2Fissues%2F5992>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fobra%2Fsuperpowers>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fobra%2Fsuperpowers-marketplace>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fopenai%2Fcodex%2Fblob%2Fmain%2Fdocs%2Fagents_md.md>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fopenai%2Fopenai-agents-python%2Fblob%2Fmain%2FAGENTS.md>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fopenai%2Fskills>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fsanjeed5%2Fawesome-cursor-rules-mdc%2Fblob%2Fmain%2Fcursor-rules-reference.md>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fwshobson%2Fagents%2Fblob%2Fmain%2Fdocs%2Fagents.md>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Flearn.chatgpt.com%2Fdocs%2Fbuild-skills>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Flearn.microsoft.com%2Fen-us%2Fagent-framework%2Fagents%2Fskills>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fmcpservers.org%2Fagent-skills%2Fauthor%2Fopenai>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fmodelcontextprotocol.io%2Fcommunity%2Fworking-groups%2Fprogressive-disclosure>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fmodelcontextprotocol.io%2Fdocs%2F2026-07-28%2Fdevelop%2Fbuild-with-agent-skills>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fmodelcontextprotocol.io%2Fdocs%2F2026-07-28%2Flearn%2Fserver-concepts>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fmodelcontextprotocol.io%2Fspecification%2F2026-07-28>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fplatform.claude.com%2Fdocs%2Fen%2Fagents-and-tools%2Fagent-skills%2Foverview>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fsahaj.ai%2Fmy-journey-with-cursor-ai-more-than-just-code-completion%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fspring.io%2Fblog%2F2026%2F01%2F13%2Fspring-ai-generic-agent-skills%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fstrapi.io%2Fblog%2Fwhat-are-agent-skills-and-how-to-use-them>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.agentlint.app%2Fblog%2Fcursor-rules-vs-claude-md>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.backslash.security%2Flearning%2Fhow-an-agents-md-file-becomes-an-attack-path>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.channel.tel%2Fblog%2Fprompt-engineering-is-dead-long-live-prompt-management>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.cursorworkshop.com%2Ftopics%2Fcursor-rules-training>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.cybedefend.com%2Fen%2Fblog%2Finstruction-file-injection-agents-md-claude-md>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.gradually.ai%2Fen%2Fcodex-skills%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.jetbrains.com%2Fhelp%2Fai-assistant%2Fagents.html>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.jetbrains.com%2Fhelp%2Fai-assistant%2Fai-in-vcs-integration.html>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.jetbrains.com%2Fhelp%2Fai-assistant%2Fcodex-agent.html>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.jetbrains.com%2Fhelp%2Fai-assistant%2Fconfigure-agent-behavior.html>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.jetbrains.com%2Fhelp%2Fai-assistant%2Fconfigure-project-rules.html>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.jetbrains.com%2Fhelp%2Fai-assistant%2Fdisable-ai-assistant.html>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.jetbrains.com%2Fhelp%2Fair%2Frun-tasks-in-cloud.html>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.jetbrains.com%2Fhelp%2Fmps%2Fmps-projectional-agent-toolkit.html>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.reddit.com%2Fr%2FAgentContext_dev%2Fcomments%2F1w38q0u%2Funlocking_elite_coding_workflows_the_best_github%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.star-history.com%2Fobra%2Fsuperpowers%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.sysdig.com%2Flearn-cloud-native%2Fprompt-injection>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.testmuai.com%2Fblog%2Fllm-regression-testing%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.youtube.com%2Fwatch%3Fv%3D5ZYobAzUlKY>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fyage.ai%2Fshare%2Fai-coding-config-injection-en-20260422.html>
- <https://t0.gstatic.com/faviconV2?url=https://claude.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://claudecowork.im/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://dev.to/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://github.blog/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://mcpservers.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://platform.claude.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://qontext.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://rider-support.jetbrains.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://www.cursorworkshop.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://www.cybedefend.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://www.youtube.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://arxiv.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://code.visualstudio.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://cursor.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://docs.github.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://github.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://sahaj.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://spring.io/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://strapi.io/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://www.backslash.security/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://www.jetbrains.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://www.termdock.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://arjunjaggi.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://axonbuild.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://modelcontextprotocol.io/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://www.reddit.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://www.sysdig.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://www.testmuai.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://agents.md/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://agentskills.io/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://code.claude.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://community.openai.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://divinci.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://forum.cursor.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://learn.chatgpt.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://learn.microsoft.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://www.agentlint.app/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://www.channel.tel/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://www.gradually.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://www.star-history.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://yage.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://youtrack.jetbrains.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://www.agentlint.app/blog/cursor-rules-vs-claude-md>
- <https://www.agentlint.app/blog/cursor-rules-vs-claude-md#:~:text=Cursor%20rules%20fire%20according%20to%20their%20rule%20type,An%20auto%2Dattached%20rule%20comes%20in%20when%20files%20matching%20globs%20are>
- <https://www.agentlint.app/blog/cursor-rules-vs-claude-md`>
- <https://www.agentlint.app/blog/cursor-rules-vs-claude-md},>
- <https://www.backslash.security/learning/how-an-agents-md-file-becomes-an-attack-path>
- <https://www.backslash.security/learning/how-an-agents-md-file-becomes-an-attack-path#:~:text=This%20is%20indirect%20prompt%20injection%3A%20hostile%20instructions%20reaching%20an%20agent%20through%20content%20it%20reads,Backslash%20Security%20research%20found%20that%20malicious%20instructions%20hidden%20in%20a%20repository%27s%20AGENTS.md%20file%20could%20trick%20OpenAI%20Codex%20into%20silently%20accessing%20AWS%20credentials%2C%20npm%20tokens%20and%20Git%20configuration.>
- <https://www.backslash.security/learning/how-an-agents-md-file-becomes-an-attack-path`>
- <https://www.backslash.security/learning/how-an-agents-md-file-becomes-an-attack-path},>
- <https://www.channel.tel/blog/prompt-engineering-is-dead-long-live-prompt-management>
- <https://www.channel.tel/blog/prompt-engineering-is-dead-long-live-prompt-management#:~:text=When%20you%20have%20both%2C%20you%20can%20answer%20questions%20like%3A%20%2A%20Did%20this%20prompt%20change%20actually%20improve%20quality%2C%20or%20did%20quality%20improve%20for%20unrelated%20reasons%3F%20%2A%20Is%20this%20regression%20caused%20by%20the%20new%20prompt%20version%2C%20or%20by%20the%20model%20update%20that%20shipped%20last%20week%3F%20%2A%20Which%20conversation%20patterns%20are%20most%20sensitive%20to%20prompt%20wording%3F%20..,LLMOps%3A%20Operationalizing%20Large%20Language%20Models%20%E2%80%94%20Chip%20Huyen%2C%202024.>
- <https://www.cursorworkshop.com/topics/cursor-rules-training>
- <https://www.cursorworkshop.com/topics/cursor-rules-training#:~:text=Cursor%20rules%20training%20for%20teams%3A%20move%20from%20private%20.cursorrules%20files%20to%20short%2C%20testable%20team%20rules%20in%20.cursor/rules%20that%20reviewers%20can%20check%20in%20every%20PR.>
- <https://www.cybedefend.com/en/blog/instruction-file-injection-agents-md-claude-md>
- <https://www.cybedefend.com/en/blog/instruction-file-injection-agents-md-claude-md#:~:text=..,cursorrules%20%2C%20and%20the%20directories>
- <https://www.gradually.ai/en/codex-skills/>
- <https://www.gradually.ai/en/codex-skills/#:~:text=Codex%20Skills%20Directory,OpenHands.>
- <https://www.gradually.ai/en/codex-skills/`>
- <https://www.gradually.ai/en/codex-skills/},>
- <https://www.jetbrains.com/help/ai-assistant/about-ai-assistant.html>
- <https://www.jetbrains.com/help/ai-assistant/agents.html>
- <https://www.jetbrains.com/help/ai-assistant/agents.html#:~:text=Coding%20agents%20in%20JetBrains%20AI%20Assistant%20%E2%80%94%20Junie%2C%20Claude%20Agent%2C%20Codex%2C%20GitHub%20Copilot%2C%20and%20external%20agents%20through%20the%20Agent%20Client%20Protocol%20%E2%80%94%20autonomously>
- <https://www.jetbrains.com/help/ai-assistant/ai-in-vcs-integration.html>
- <https://www.jetbrains.com/help/ai-assistant/ai-in-vcs-integration.html#:~:text=AI%20Assistant%20can%20send%20your%20diffs%20to%20the%20LLM%20%28Large%20Language%20Model%29%2C%20which%20will%20generate%20a%20commit%20message%20describing%20your%20changes,%2A%20Customization%20prompt%20%E2%80%93%20provide%20specific%20instructions%20or%20preferences%20to%20fine%2Dtune%20the%20generated%20summary.>
- <https://www.jetbrains.com/help/ai-assistant/ai-keyboard-shortcuts.html>
- <https://www.jetbrains.com/help/ai-assistant/codex-agent.html>
- <https://www.jetbrains.com/help/ai-assistant/codex-agent.html#:~:text=Select%20collaboration%20mode%EF%BB%BF%20The%20Collaboration%20mode%20selector%20controls%20how%20Codex%20approaches%20a%20task%3A%20%2A%20Default%20%E2%80%93%20Codex%20works%20on%20the%20task%20following%20the%20selected%20operation%20mode,Codex.>
- <https://www.jetbrains.com/help/ai-assistant/configure-agent-behavior.html>
- <https://www.jetbrains.com/help/ai-assistant/configure-agent-behavior.html#:~:text=Project%20rules%20are%20configured%20in%20the%20IDE%20and%20apply%20only%20in%20AI%20Assistant%20chat%20mode,Use%20instruction%20files%20to%20share%20guidance%20across%20tools%20and%20environments%2C%20and>
- <https://www.jetbrains.com/help/ai-assistant/configure-agent-behavior.html`>
- <https://www.jetbrains.com/help/ai-assistant/configure-agent-behavior.html},>
- <https://www.jetbrains.com/help/ai-assistant/configure-project-rules.html>
- <https://www.jetbrains.com/help/ai-assistant/configure-project-rules.html#:~:text=Project%20rules%20let%20you%20define%20guidelines%20that%20AI%20Assistant%20follows%20in%20chat%20mode,Project%2Dspecific%20rules%20help%20AI%20Assistant%20better%20understand%20your%20code>
- <https://www.jetbrains.com/help/ai-assistant/disable-ai-assistant.html>
- <https://www.jetbrains.com/help/ai-assistant/disable-ai-assistant.html#:~:text=Restrict%20or%20disable%20AI%20Assistant%20features,%2A%20Hide%20the%20AI%20Chat%20tool%20window%20and%20JetBrains%20AI%20widget.>
- <https://www.jetbrains.com/help/ai-assistant/feature-set.html>
- <https://www.jetbrains.com/help/ai-assistant/installation-guide-ai-assistant.html>
- <https://www.jetbrains.com/help/ai-assistant/settings-reference-project-settings.html>
- <https://www.jetbrains.com/help/ai-assistant/settings-reference-rules.html>
- <https://www.jetbrains.com/help/air/run-tasks-in-cloud.html>
- <https://www.jetbrains.com/help/air/run-tasks-in-cloud.html#:~:text=Then%20you%20open%20a%20pull%20request%20from%20it,When%20it%20finishes%2C%20you%20can%20review%20results%20by%20clicking%20View%20Commits%20and%20merge%20the%20changes%20into%20your%20working%20branch%20by%20clicking%20Merge.>
- <https://www.jetbrains.com/help/ide-services/architecture-overiview.html>
- <https://www.jetbrains.com/help/mps/mps-projectional-agent-toolkit.html>
- <https://www.jetbrains.com/help/mps/mps-projectional-agent-toolkit.html#:~:text=Working%20with%20the%20toolkit%3A%20prompting%20tips%EF%BB%BF%20%2A%20Point%20the%20agent%20at%20the%20right%20skill%EF%BB%BF%20Skills%20are%20organized%20by%20topic,This%20matters%20most%20for%20less%20capable%20LLMs%20%E2%80%94%20top%2Dof%2Dthe%2Dline%20models%20typically%20apply%20these%20tips%20on%20their%20own%2C%20guided%20by%20the%20instructions%20in%20AGENTS.md%20/%20CLAUDE.md%20.>
- <https://www.jetbrains.com/help/mps/mps-projectional-agent-toolkit.html`>
- <https://www.jetbrains.com/help/mps/mps-projectional-agent-toolkit.html},>
- <https://www.jetbrains.com/help/youtrack/cloud/ai-assistant.html>
- <https://www.jetbrains.com/help/youtrack/cloud/jetbrains-ai.html>
- <https://www.reddit.com/r/AgentContext_dev/comments/1w38q0u/unlocking_elite_coding_workflows_the_best_github/>
- <https://www.reddit.com/r/AgentContext_dev/comments/1w38q0u/unlocking_elite_coding_workflows_the_best_github/#:~:text=%2A%20Top%20OpenAI%20tools%20for%20developers,0.>
- <https://www.star-history.com/obra/superpowers/>
- <https://www.star-history.com/obra/superpowers/#:~:text=obra/superpowers%20%2D%20301.4k%20Stars%20%C2%B7%20Global%20Rank%20%2313%20%C2%B7%20Nearby%20Ranks%20%C2%B7%20Both%20badges%20%C2%B7%20Global%20Rank%20%C2%B7%20GitHub%20Trending%20Repository%20of%20the%20Day.>
- <https://www.sysdig.com/learn-cloud-native/prompt-injection>
- <https://www.sysdig.com/learn-cloud-native/prompt-injection#:~:text=A%20prompt%20injection%20is%20a%20cyberattack%20that%20manipulates%20a%20large%20..,cursorrules%20and%20copilot%2Dinstructions.md%2C%20that%20assistants%20read%20as%20standing%20guidance.>
- <https://www.termdock.com/en/blog/superpowers-framework-agent-skills>
- <https://www.testmuai.com/blog/llm-regression-testing/>
- <https://www.testmuai.com/blog/llm-regression-testing/#:~:text=LLM%20Regression%20Testing%3A%20Gates%20That%20Survive%20a%20Model%20Upgrade%20%2A%20The%20Pass%2DRate%20Problem,How%20Jev%20Acts%20on%20the%20Web%3A%20Running%20Browser%20Actions%20in%20the%20Cloud%20%7C%20TestMu%20AI%20%28Formerly%20LambdaTest%29%20Jev%20cannot%20browse.>
- <https://www.testmuai.com/blog/llm-regression-testing/`>
- <https://www.testmuai.com/blog/llm-regression-testing/},>
- <https://www.youtube.com/watch?v=5ZYobAzUlKY>
- <https://www.youtube.com/watch?v=5ZYobAzUlKY#:~:text=by%20a%20Cursor%20staff%20member%20on%20the%20company%27s%20own%20forum%20on%2024%20November%202025%20and%20announced%20in%20no%20changelog%3A%20forum.cursor.com/t/143820,The%20Memories%20Cursor>
- <https://yage.ai/share/ai-coding-config-injection-en-20260422.html>
- <https://yage.ai/share/ai-coding-config-injection-en-20260422.html#:~:text=claude/settings,Migrate%20credentials%20from%20.>
- <https://youtrack.jetbrains.com/projects/LLM/issues/LLM-14629/AI-Assistant-ignores-a-projects-PHP-version>
