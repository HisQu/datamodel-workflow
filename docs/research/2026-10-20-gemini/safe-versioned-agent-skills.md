<!-- Capture metadata
{
  "sourceURL": "https://share.gemini.google/Md525P5ctrlX",
  "fetchedUTC": "2026-10-19T11:10:09.137816+00:00",
  "status": "captured",
  "sourceLabel": "2026-10-20",
  "resolvedURL": "https://gemini.google.com/share/910bc047affa?social_preview=false&skid=903758cb-1aef-492f-b603-dc70faaf32a9",
  "share_id": "910bc047affa",
  "capture_mode": "public ujx1Bf RPC",
  "shareTitle": "Sandboxed LLM Skills and Tools",
  "body_chars": 72930,
  "citation_count": 61,
  "url_count": 348,
  "output": "2026-10-20-gemini/safe-versioned-agent-skills.md"
}
-->

# Architecting Safe, Versioned Agent Skills and LLM-Built Tools on End-User PCs

The convergence of local coding harnesses, standardized tool protocols, and autonomous workflow generation has shifted the primary security boundary of artificial intelligence from cloud inference endpoints to the end-user personal computer [cite: 1, 2, 3]. In a research environment where processes are treated as mutable data—allowing both human researchers and Large Language Model (LLM) agents to author, modify, and compose "skills" and "tools"—the runtime architecture must reconcile two opposing requirements: frictionless extensibility and zero-trust local confinement [cite: 4, 5, 6]. Relying on interactive permission prompts to mediate execution is structurally flawed; empirical telemetry from Anthropic demonstrates that users approve approximately 93% of permission prompts due to cognitive fatigue, effectively granting agents ambient authority over the host operating system [cite: 1, 5]. Concurrently, supply-chain compromises targeting developer environments—exemplified by the August 2025 `nx` credential-harvesting payload and the September 2025 `Shai-Hulud` npm worm, which achieved persistence across roughly 100 internal repositories by injecting execution hooks into local Claude Code configuration files (`https://nesbitt.io/2026/09/24/package-manager-sandboxing.html`)—demonstrate that agent-invoked scripts and package installations multiply both attack velocity and blast radius [cite: 1].

To execute LLM-authored and human-curated artifacts safely across Windows, macOS, and Linux without requiring administrator privileges or heavyweight virtualization daemons, the local Node.js connector must enforce a defense-in-depth architecture [cite: 5, 7, 8]. This architecture decouples procedural knowledge from deterministic execution by utilizing the open Agent Skills format (`SKILL.md`) for progressive context disclosure, the Agent Client Protocol (ACP) to drive external agent CLIs over standard input/output, the Model Context Protocol (MCP) to expose strictly typed tool interfaces, content-addressed virtual environments for reproducible execution, and OS-native kernel sandboxes backed by a capability restrictiveness lattice [cite: 4, 5, 9, 10, 11].

---

## 1. Agent Skills Architecture and Multi-Harness Interoperability

### The Open Agent Skills Specification and Progressive Disclosure

Originally developed by Anthropic and released as an open specification at `https://agentskills.io/specification` (`https://agentskills.io/home`), the Agent Skills format establishes a portable, file-based convention for packaging procedural domain knowledge and repeatable workflows [cite: 9, 12]. Unlike system prompts that permanently consume context window capacity or MCP servers that expose persistent remote procedure calls, an Agent Skill operates as an on-demand procedural manual bundled with optional local scripts and reference assets (`https://www.alekseialeinikov.com/en/blog/topics/ai/agent-skills-explained-skill-md-vs-mcp`) [cite: 4, 9, 12]. In a well-structured agentic stack, these mechanisms occupy distinct architectural layers rather than competing: MCP grants the agent *access* to external systems and sandboxed tools, an Agent Skill teaches the agent the *procedure* for performing a specialized workflow, `AGENTS.md` establishes repository-wide *house rules* required on every turn, and OS sandboxes plus execution hooks enforce *deterministic guarantees* regarding what must never happen [cite: 4].

An Agent Skill is defined as a directory whose folder name matches the skill's identifier and contains, at minimum, a `SKILL.md` file formatted with YAML frontmatter followed by a Markdown instructional body [cite: 9, 13]. Beneath the root directory, the specification recognizes three standard optional subdirectories: `scripts/` for self-contained executable code, `references/` for detailed technical documentation (`REFERENCE.md`, `FORMS.md`, or domain guides), and `assets/` for static templates, schemas, or lookup tables [cite: 9, 12].

| YAML Frontmatter Field | Requirement | Structural Constraints & Validation Rules | Operational Role in Agent Harnesses |
| :--- | :--- | :--- | :--- |
| `name` | Mandatory | 1–64 characters; Unicode lowercase alphanumeric (`a-z`, `0-9`) and hyphens (`-`) only; must not start/end with `-` or contain `--`; no XML tags; cannot contain reserved words `"anthropic"` or `"claude"`; must match parent folder name [cite: 9, 13, 14]. | Primary identifier used for slash-command invocation (`/name` or `$name`) and directory resolution [cite: 4, 9, 13]. |
| `description` | Mandatory | 1–1,024 characters; non-empty; no XML tags; must state both *what* the skill does and *when* to trigger it [cite: 9, 13, 14]. | Loaded into the system prompt at startup; serves as the sole routing signal for implicit skill activation [cite: 4, 9]. |
| `license` | Optional | Short SPDX identifier (e.g., `Apache-2.0`) or pointer to a bundled `LICENSE.txt` file [cite: 9, 13]. | Governs auditability and redistribution rights across organizational skill registries [cite: 9]. |
| `compatibility` | Optional | 1–500 characters describing runtime prerequisites (e.g., `Requires Python 3.14+ and uv`, OS constraints, network needs) [cite: 4, 9, 13]. | Informs the harness or human curator of environment dependencies before activation [cite: 9]. |
| `metadata` | Optional | Arbitrary string-to-string key-value map (`author`, `version`, custom namespaced keys) [cite: 4, 9, 13]. | Stores version control hashes, curator signatures, and client-specific extensions without breaking schema validation [cite: 9]. |
| `allowed-tools` | Optional (Experimental) | Space-delimited list of pre-approved tool patterns (e.g., `Bash(git:*) Bash(jq:*) Read`) [cite: 4, 9, 13]. | Grants scoped tool execution permissions during skill execution in supporting harnesses like Claude Code [cite: 4, 9]. |

Harnesses manage context overhead through a three-stage progressive disclosure lifecycle consisting of discovery, activation, and execution [cite: 4, 9, 12]. During the initial discovery stage at session startup, the harness scans configured skill directories, parses *only* the `name` and `description` fields from each `SKILL.md` frontmatter, and injects this compact catalog into the system prompt at a cost of roughly 100 tokens per skill [cite: 4, 9]. When a user's prompt semantically matches a skill's `description`—or when a researcher invokes the skill explicitly via `/name` or `$name`—the harness transitions to the activation stage by reading the Markdown instructional body of `SKILL.md` (which should remain under 500 lines and 5,000 tokens) into the active conversation context [cite: 4, 9]. Finally, during the execution stage, the agent follows the step-by-step Markdown instructions, reading supplemental files from `references/` (which must be linked using relative paths one level deep from `SKILL.md`) or invoking bundled scripts in `scripts/` via its shell or tool runner on demand [cite: 4, 9]. Crucially, the source code of bundled scripts never enters the LLM context window; only the standard output and standard error returned by the script execution consume tokens [cite: 4].

http://googleusercontent.com/visual_element_0

### Cross-Harness Discovery Mechanics and Context Compaction Survival

Maintaining a single skill catalog that operates seamlessly across Claude Code (`https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview`), OpenAI Codex, GitHub Copilot, and custom framework runners (`https://learn.microsoft.com/en-us/agent-framework/agents/skills`) requires reconciling differences in directory discovery paths, routing sensitivity, and context compaction truncation [cite: 4, 9, 13, 14].

| Agent Harness / Framework | Project-Level Discovery Paths | Explicit Invocation Syntax | Programmatic / Special Discovery Behavior |
| :--- | :--- | :--- | :--- |
| **Claude Code** (`claude.ai` / CLI) | `.claude/skills/<skill-name>/SKILL.md` [cite: 4] | `/<skill-name>` [cite: 4] | Follows symlinked skill directories; re-attaches only the first 5,000 tokens per skill after auto-compaction within a 25,000-token shared cap [cite: 4]. |
| **OpenAI Codex** (CLI / Desktop) | `.agents/skills/<skill-name>/SKILL.md` (scans from `cwd` up to repo root) [cite: 4] | `$<skill-name>` or `/skills` [cite: 4] | Follows symlinked skill directories; injects `CODEX_SANDBOX` environment variables during script execution [cite: 4, 15]. |
| **GitHub Copilot in VS Code** | `.github/skills/`, `.claude/skills/`, `.agents/skills/` [cite: 4] | `/<skill-name>` [cite: 4] | Reads both neutral `.agents/skills/` and Claude-specific `.claude/skills/` directories natively [cite: 4]. |
| **Microsoft Agent Framework** (.NET, Python, Go) | Configurable root via `AgentSkillsProvider` [cite: 13] | Automatic progressive disclosure (`advertise -> load -> read -> run`) [cite: 13] | Searches up to 2 directory levels deep by default (`SearchDepth = 2`); filters resources (`.md`, `.json`, `.yaml`, `.csv`, `.xml`, `.txt`) and scripts (`.py`, `.js`, `.sh`, `.ps1`, `.cs`) [cite: 13]. |

To achieve universal compatibility without duplicating files, the Node.js connector should materialize canonical skill directories inside `.agents/skills/<skill-name>/`—the vendor-neutral path recognized natively by OpenAI Codex and VS Code Copilot—and create relative directory symlinks inside `.claude/skills/<skill-name>/`, as both Claude Code and OpenAI Codex follow symlinked skill folders [cite: 4]. Furthermore, all generated or modified skills must be validated before deployment using the reference validator (`skills-ref validate ./<skill-name>`) and constrained to a maximum directory nesting depth of two levels (`scripts/<file>` and `references/<file>`) so that `AgentSkillsProvider` implementations in Python, C#, and Go discover all bundled assets under default settings [cite: 9, 13].

Beyond directory placement, three second-order context dynamics govern how skills must be authored to remain reliable across harnesses [cite: 4, 9, 13]. First, because an agent selects a skill at startup by evaluating the user's prompt against dozens of one-line `description` strings, poorly phrased descriptions cause silent routing failures, and installing 200 or more skills simultaneously degrades selection accuracy and renders tail skills invisible [cite: 4]. Cross-harness compatibility therefore requires writing descriptions in the third person, front-loading the core activity and trigger keywords (for example, *"Extracts text and tables from PDF files... Use when working with PDF documents"*), and explicitly stating negative boundaries regarding when *not* to trigger the skill [cite: 4, 9]. Second, in Claude Code, once a skill is activated, its rendered `SKILL.md` body stays in the conversation history across turns, but when a long research workflow triggers context auto-compaction, Claude Code re-attaches only the **first 5,000 tokens** of each invoked skill, subject to a **shared 25,000-token ceiling** across all active skills [cite: 4]. Consequently, non-negotiable operational invariants, tool invocation signatures, and safety constraints must be placed at the very top of `SKILL.md`; placing verification steps or schema rules at the bottom of a lengthy file guarantees their erasure after the first compaction event [cite: 4]. Third, while the Agent Skills specification permits agents to invoke bundled scripts in `scripts/` directly through their native shell tool (`Bash` or `SubprocessScriptRunner`), doing so couples script execution to whichever shell environment and permission prompt state the harness happens to use [cite: 4, 13, 16]. When the Node.js connector also exposes versioned tools via MCP, `SKILL.md` should instruct the agent to invoke the corresponding MCP tool (or a deterministic wrapper command routed back to the connector) so that resource limits, content-hash verification, and OS sandboxing are enforced uniformly regardless of whether Claude Code or Codex drives the workflow [cite: 8, 10, 16].

### Driving Harnesses via the Agent Client Protocol and Model Context Protocol

The local Node.js connector unifies agent orchestration and tool execution by bridging two complementary JSON-RPC 2.0 standards: the **Agent Client Protocol (ACP)** (`https://agentclientprotocol.com/protocol/v1/overview` and `https://github.com/agentclientprotocol`) and the **Model Context Protocol (MCP)** (`https://blog.marcnuri.com/agent-client-protocol-acp-introduction`) [cite: 10, 17, 18, 19]. Understanding the directional inversion between these two protocols is critical for connector design [cite: 10]. In ACP, the Node.js connector acts as the **Client** (analogous to a code editor like Zed or JetBrains) and spawns the coding agent CLI as a child **Agent** subprocess over `stdio` [cite: 10, 20]. Conversely, in MCP, the coding agent CLI acts as the **Host/Client** and connects back to the Node.js connector's **MCP Server** to invoke research tools [cite: 10, 21].

While Gemini CLI (`gemini --acp`) and Goose (`goose acp`) implement ACP natively, Claude Code and OpenAI Codex participate via standard protocol adapters (`claude-agent-acp` and `codex-acp`) [cite: 10]. Over the ACP `stdio` transport (`https://agentclientprotocol.com/protocol/v1/transports`), messages are UTF-8 encoded JSON-RPC 2.0 payloads delimited strictly by newlines (`\n`) with no embedded newlines permitted; the agent writes only valid ACP messages to `stdout` while emitting diagnostic logs on `stderr` [cite: 20].

The connector drives the agent lifecycle through four sequential protocol phases defined in the ACP schema (`https://agentclientprotocol.com/protocol/v1/schema`) [cite: 18, 19, 21]. During capability negotiation, the Node.js connector sends an `initialize` request specifying `protocolVersion: 1` and its `clientCapabilities` (such as `fs.readTextFile`, `fs.writeTextFile`, and `terminal`), followed by an `authenticate` request if the agent requires credential verification before session creation [cite: 18, 21]. To prevent the agent CLI from bypassing the connector's sandbox via editor callbacks, the connector can either set `terminal: false` and `fs.writeTextFile: false` in its advertised client capabilities or intercept every client-side callback for policy enforcement [cite: 21, 22]. Next, during session provisioning, the connector invokes `session/new` (or `session/load` / `session/resume` if advertised in `agentCapabilities.sessionCapabilities`), passing an **absolute path** for `cwd` (where `.agents/skills/` and `.claude/skills/` are mounted) and injecting the connector's own local MCP server endpoint into the required `mcpServers` array [cite: 18, 19, 21]. All file paths across ACP must be absolute, and line numbers are 1-based [cite: 19, 21]. During turn execution, the connector dispatches workflow tasks via `session/prompt`—attaching prior workflow artifacts as `ContentBlock::Resource` blocks to avoid extra disk round-trips—while the agent streams one-way `session/update` notifications containing thought chunks (`agent_thought_chunk`), plans, context compaction notices, and tool call status updates [cite: 18, 19, 21]. Finally, if a tool exceeds its workflow budget or a researcher aborts execution, the connector emits a `session/cancel` notification (or `session/close` request), requiring the agent to immediately halt LLM generation, abort in-progress tool calls, flush pending updates, and return `StopReason::Cancelled` [cite: 18, 21]. Custom workflow provenance (such as OpenTelemetry `traceparent` IDs or content hashes) is attached safely via the reserved `_meta` object field and underscore-prefixed custom methods (`_research/tool_audit`) defined in the ACP extensibility specification (`https://agentclientprotocol.com/protocol/v1/extensibility`), which standard harnesses preserve or cleanly reject with JSON-RPC error `-32601` (`Method not found`) [cite: 19, 22, 23].

---

## 2. Cross-Platform Sandboxing of Reviewed Scripts Without Admin Rights

### Threat Model and Evaluation of Runtime vs. OS Confinement Primitives

In an environment where researchers and agents author Python and JavaScript tools, human curation is necessary but insufficient for host safety [cite: 1, 5]. The threat model is not primarily a nation-state binary exploiting a zero-day kernel vulnerability; rather, it is a well-intentioned interpreter (Python, Node.js, Bash, Git) executing reviewed code that processes untrusted research inputs (triggering indirect prompt injection), pulls a poisoned transitive package, or receives hallucinated arguments that overwrite user files (`~/.ssh`, `~/.aws`, global `.gitconfig`) or exfiltrate local secrets over the network (`https://dev.to/uenyioha/os-level-sandboxing-kernel-isolation-for-ai-agents-3fdg`) [cite: 1, 5, 6, 16, 24].

| Confinement Mechanism | Security Boundary Strength | Cross-Platform Portability | Cold Startup Cost | Python & Native C-Extension Support | Unprivileged Execution (Zero Admin) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Node.js Permission Model** (`node --permission`) | **Low:** Process-level JS API check; bypassed once `--allow-child-process`, worker threads, or native addons are enabled; past `fs/promises` gaps [cite: 25, 26, 27]. | **High:** Built into Node.js v22.12+ LTS across Windows, macOS, and Linux [cite: 25]. | **Negligible:** `< 5 ms` (in-process runtime flags) [cite: 25]. | **None for child processes:** Spawning Python exits the Node permission boundary entirely [cite: 25, 28]. | **Yes** [cite: 25]. |
| **Deno Permissions** (`deno run --allow-*`) | **Medium (JS/TS only):** Enforces V8 isolate file and domain-level network restrictions; lost if `--allow-run` spawns native Python. | **High:** Single binary across Windows, macOS, and Linux. | **Low:** `15–40 ms` per isolate invocation. | **None for native subprocesses:** Subprocesses inherit unconstrained host privileges unless wrapped in OS sandbox. | **Yes**. |
| **WebAssembly / WASI + Pyodide** | **Very High:** Mathematical memory isolation and capability-based virtual FS; zero raw host syscall access [cite: 5]. | **Universal:** Identical behavior on Windows, macOS, and Linux via V8/Wasmtime [cite: 5]. | **High (Cold):** `1,500–4,000 ms` to load CPython WASM + NumPy (`~50 ms` if pre-warmed in worker pool). | **Partial:** Pure Python + Emscripten-compiled wheels work; incompatible with arbitrary native C-extensions, multiprocessing, or raw sockets. | **Yes** [cite: 5]. |
| **macOS Seatbelt** (`/usr/bin/sandbox-exec`) | **High:** XNU kernel MAC framework enforcing syscall-level file, Mach IPC, and network rules across all child processes [cite: 7, 29]. | **macOS Only** (present through macOS 26 Tahoe and macOS 27 betas) [cite: 24, 30, 31]. | **Very Low:** `5–15 ms` per command invocation [cite: 32]. | **Full:** Runs native CPython, `uv`, C/C++ extensions, and child binaries transparently [cite: 7, 31]. | **Yes** [cite: 24, 33]. |
| **Linux `bubblewrap` (`bwrap`) + `seccomp`** | **High:** Unprivileged user, mount, PID, and net namespaces + BPF syscall filtering; full virtual FS overlays [cite: 34, 35, 36]. | **Linux & WSL2 Only** [cite: 8, 37]. | **Very Low:** `5–20 ms` (no daemon, no image layers) [cite: 32, 36]. | **Full:** Uses host/CAS Python and native shared libraries directly via read-only bind mounts [cite: 36, 38]. | **Yes** (requires unprivileged user namespaces enabled) [cite: 34, 39]. |
| **Linux `Landlock LSM` + `seccomp`** | **High:** Kernel inode-based access control + BPF syscall filtering; closes hardlink gaps without mount namespaces [cite: 6, 32, 34]. | **Linux (Kernel 5.13+) & WSL2 Only** (works inside unprivileged containers) [cite: 1, 34, 40]. | **Negligible:** `< 5 ms` (direct kernel syscalls before `execve`) [cite: 6, 34]. | **Full:** Native execution of arbitrary Python and compiled extensions [cite: 6, 34]. | **Yes** (no external root-owned binaries or daemons) [cite: 34]. |
| **Windows Write-Restricted Token + Job Object** | **Medium-High (FS/Process) / Low (Net without Admin):** Kernel DACL/RestrictedSID write checks; full network fence requires admin-created local user + WFP [cite: 3, 6, 40, 41]. | **Windows Only** [cite: 6, 41]. | **Low:** `15–50 ms` per process creation [cite: 2]. | **Full:** Unlike AppContainer, preserves compatibility with Win32 Python, Git, and C compilers [cite: 3, 6]. | **Partial:** Unelevated mode is zero-admin; full WFP network isolation requires one-time admin setup [cite: 3, 40]. |
| **Containers / MicroVMs** (Docker / Windows Sandbox) | **Very High:** Full namespace or hypervisor isolation [cite: 2, 5, 34]. | **Low Ergonomics:** Requires Docker Desktop, Hyper-V, or WSL2 setup [cite: 2, 40]. | **Heavy:** `500–5,000+ ms` cold startup; high RAM footprint [cite: 2]. | **Full:** Requires maintaining separate container images or volume mounts [cite: 34, 36]. | **No:** Installation of daemon/hypervisor requires admin rights [cite: 40]. |

Evaluating these options reveals a sharp architectural divide between language-runtime permission flags, WebAssembly isolates, and OS kernel primitives. While the Node.js Permission Model (`node --permission --allow-read-fs=...`, previously `--experimental-permission` in older Node 21/22 releases; `https://www.nodejs-security.com/learn/nodejs-runtime-security/nodejs-permissions-model`) is valuable for locking down the connector process itself, Node's security advisories and documentation explicitly warn that the model is a blast-radius reduction mechanism rather than a hard isolation boundary [cite: 25, 26, 27]. Past vulnerabilities have bypassed `fs/promises` checks, and once a polyglot tool requires `--allow-child-process` to invoke Python, Git, or compiled binaries, the spawned OS process exits the V8 permission boundary entirely and executes with the user's ambient kernel privileges [cite: 25, 26, 28]. Deno's `--allow-read` and `--allow-net` flags exhibit the exact same limitation whenever `--allow-run` is granted to execute external interpreters.

Conversely, compiling CPython to WebAssembly/WASI via Pyodide inside a Node Worker Thread provides the only 100% uniform, zero-admin sandbox across Windows, macOS, and Linux where memory, filesystem, and network capabilities are mediated purely in userspace memory without host syscalls [cite: 5]. However, because cold-starting Pyodide incurs a multi-second initialization cost and cannot load arbitrary native C/Rust binary wheels (such as platform-specific scientific or hardware libraries) or spawn subprocesses, WebAssembly cannot serve as the sole runtime for general research workflows. Instead, Pyodide should be deployed as a **fast-path isolate for pure-Python data transformation tools** using a pre-warmed worker pool, while general Python and CLI tools are confined at the OS kernel level [cite: 5, 6, 7].

http://googleusercontent.com/visual_element_1

### Recommended OS-Level Sandbox Architecture and Plainly Stated Limits

To avoid maintaining three bespoke C/Rust kernel wrappers from scratch, the Node.js connector should integrate Anthropic's open-source **`@anthropic-ai/sandbox-runtime`** (`srt`, hosted at `https://github.com/anthropics/sandbox-runtime` and documented at `https://code.claude.com/docs/en/sandbox-environments`) or its Landlock-based drop-in engine **`@jarkkojs/landstrip`** (`https://github.com/jarkkojs/landstrip`), supplemented by OpenAI's Windows restricted-token model (`windows-sandbox-rs` at `https://github.com/openai/codex`) [cite: 8, 11, 41, 42, 43]. Across all three platforms, the runtime enforces a **Dual Isolation Model** that combines filesystem confinement with proxy-mediated network isolation [cite: 11, 44]. Under this model, filesystem reads follow a *deny-within-allow* pattern where system libraries, Python interpreters, and the workspace are readable, while credential directories (`~/.ssh`, `~/.aws`, `~/.gnupg`, `~/.npmrc`, and agent token stores) are masked or denied [cite: 35, 44, 45]. Simultaneously, filesystem writes follow a strict *allow-only* pattern: write access is denied globally by default and permitted solely inside an ephemeral per-invocation scratch directory and explicitly declared workspace subpaths, while `.git/hooks`, `.claude`, `.codex`, `.agents`, and `.mcp.json` inside the workspace are forcibly re-marked read-only to prevent persistence and sandbox-downgrade attacks [cite: 1, 5, 15, 44]. Direct outbound network access from the sandboxed process is blocked at the kernel level; if a tool's manifest declares allowed domains (e.g., `api.semanticscholar.org:443`), the Node.js connector starts an in-process HTTP CONNECT and SOCKS5 proxy on the host and routes in-sandbox traffic exclusively through that proxy, denying all non-allowlisted domains [cite: 11, 33, 35].

| Operating System | Primary Unprivileged Kernel Primitives | Network Mediation Channel | Plainly Stated Operational & Security Limits |
| :--- | :--- | :--- | :--- |
| **Linux & WSL2** | `bubblewrap` (`bwrap` user/mount/PID/net namespaces) + `Landlock LSM` + `apply-seccomp` BPF (`unix-block.bpf`) [cite: 33, 34, 35, 44]. | `--unshare-net` removes NICs; `socat` bridges a bind-mounted host Unix domain socket to the host HTTP/SOCKS5 proxy [cite: 33, 35]. | 1. `bwrap` requires unprivileged user namespaces (`CONFIG_USER_NS`, restricted on `linux-hardened`/Ubuntu AppArmor) and external `bwrap`, `socat`, and `ripgrep` binaries [cite: 33, 35, 39].<br>2. Landlock fallback needs zero binaries/root but cannot mount `tmpfs`, hide `/proc`, or log denials natively [cite: 32, 34].<br>3. Container nesting (`enableWeakerNestedSandbox`) exposes host `/proc/<pid>/cmdline` [cite: 16, 44]. |
| **macOS** | Apple Seatbelt MAC framework invoked via `/usr/bin/sandbox-exec -f <profile.sb>` (`(deny default)` policy) [cite: 15, 31, 33, 46]. | `(deny network*)` except localhost TCP connection to the specific port of the host HTTP/SOCKS5 proxy [cite: 11, 29, 33]. | 1. `sandbox-exec` is officially deprecated by Apple (though active through macOS 26 Tahoe and macOS 27 betas, as App Sandbox cannot dynamically confine CLI scripts) [cite: 24, 30, 47].<br>2. Filter-only (no mount namespaces or ephemeral `tmpfs` to discard writes) [cite: 47].<br>3. Shares `localhost` with host OS [cite: 24].<br>4. Must explicitly deny `mach-lookup`/Unix sockets to block `LaunchServices` escapes [cite: 1, 24]. |
| **Windows (Unelevated Zero-Admin)** | Write-Restricted Tokens (`CreateRestrictedToken` + synthetic capability `RestrictedSids` + NTFS DACLs) + Job Objects (`CreateJobObject`) + Private Desktop [cite: 3, 6, 40, 41, 48]. | Environment scrubbing + `HTTP_PROXY` routing; pure-Python network tools confined in Pyodide/WASM or gated via AST import blocker [cite: 40, 49]. | 1. Kernel WFP firewall rules require a real Windows user principal created via admin elevation; unelevated mode cannot block raw Winsock `connect()` calls at the kernel layer [cite: 3, 40].<br>2. Process retains user read visibility where `Everyone`/User SID has read ACLs [cite: 40, 41].<br>3. Cannot enforce split writable roots on non-NTFS drives [cite: 50].<br>4. Unclosed token handles leak `lsass.exe` memory if not deterministically freed [cite: 51]. |
| **Windows (Elevated Setup / WSL2)** | Dedicated local account (`srt-sandbox` / `CodexSandboxOffline`) + Write-Restricted Token + Job Object + Windows Filtering Platform (WFP) [cite: 3, 33, 40, 41]. | WFP kernel filter blocks all outbound traffic from the sandbox user SID except loopback to the host proxy port range [cite: 11, 33, 41]. | Requires a one-time Administrator UAC prompt during initial connector installation to provision the local sandbox user account and WFP rules (or to install WSL2) [cite: 3, 40]. |

#### Linux Confinement via Bubblewrap, Landlock, and Seccomp
On Linux and WSL2, the connector constructs an unprivileged container environment using `bubblewrap` (`bwrap --die-with-parent --new-session --unshare-user --unshare-pid --unshare-ipc --unshare-uts --unshare-cgroup --unshare-net`, documented at `https://wiki.archlinux.org/title/Bubblewrap`) [cite: 36, 38, 39, 52]. It mounts the root filesystem read-only (`--ro-bind / /`), mounts a fresh `/proc` and `/dev`, overlays empty `tmpfs` mounts or `/dev/null` over denied credential paths (`~/.ssh`, `~/.aws`), and bind-mounts only the target workspace directory read-write (`--bind <workspace> <workspace>`) [cite: 16, 35, 36]. Because `--unshare-net` removes all network interfaces including host loopback, the connector bind-mounts a host Unix domain socket into the sandbox and runs `socat` inside the sandbox to bridge local TCP traffic to the host's domain-filtering proxy [cite: 33, 35]. Immediately before executing the tool script, a static `apply-seccomp` helper binary installs a compiled BPF filter (`unix-block.bpf`) that blocks the creation of new `AF_UNIX` sockets and dangerous terminal ioctls (`TIOCSTI`, CVE-2017-5226), preventing the tool from reaching host D-Bus or Docker sockets [cite: 33, 34, 35, 39, 44]. When `bwrap` is unavailable or running inside an unprivileged container—a scenario that led Homebrew 6.0/7.0 to migrate its Linux build sandbox from Bubblewrap to Landlock in July–August 2026 (`https://yeet.cx/topical-takes/best-ai-agent-tools-devops`)—the runtime falls back to **Landlock LSM** (`landstrip`), which enforces inode-level filesystem restrictions directly via kernel syscalls without requiring mount namespaces or external binaries [cite: 1, 34, 43].

The plainly stated limits on Linux center on namespace policies and binary prerequisites. Because `bubblewrap` removed setuid support in version 0.12.0, it strictly requires unprivileged user namespaces (`CONFIG_USER_NS`); on `linux-hardened` kernels or Ubuntu distributions where AppArmor restricts unprivileged user namespaces, `bwrap` fails unless a profile is installed, requiring fallback to `Landlock + seccomp` [cite: 34, 39]. Additionally, while Landlock requires zero external packages, the `bwrap` backend requires `bubblewrap`, `socat`, and `ripgrep` (`rg`) to be present on the host `PATH` [cite: 33, 35, 37]. When falling back to Landlock without `bwrap`, the kernel enforces access on inodes (closing hardlink gaps) but cannot mount virtual `tmpfs` overlays or hide host PIDs in `/proc`, and Landlock denials occur silently without a built-in kernel audit log [cite: 32, 34]. Finally, running `bwrap` inside an unprivileged container environment (such as Upsun or unprivileged Docker; `https://developer.upsun.com/posts/tutorials/sandboxing-ai-agents-on-upsun`) cannot mount a fresh `/proc` and requires `enableWeakerNestedSandbox: true`, which bind-mounts the host `/proc` and leaves `/proc/<pid>/cmdline` of host processes visible [cite: 16, 34, 44].

#### macOS Confinement via Seatbelt
On macOS, the connector invokes `/usr/bin/sandbox-exec -f <profile.sb>` (using a hardcoded absolute path to prevent `PATH` injection) with a dynamically generated Seatbelt profile written in Apple's Scheme-based Sandbox Profile Language (`https://reverse.put.as/wp-content/uploads/2011/09/Apple-Sandbox-Guide-v1.0.pdf` and `https://alwaysfurther.mintlify.app/cli/internals/seatbelt`) [cite: 15, 29, 33, 46, 53]. The profile begins with `(version 1) (deny default)` and selectively grants `(allow process-exec*)`, `(allow process-fork)`, `(allow sysctl-read)`, and `(allow file-map-executable)`, which is required by `dyld` to map shared libraries into memory [cite: 29, 54]. It grants `file-read*` on `/System`, `/usr/lib`, `/Library`, and the content-addressed tool virtual environment, while denying `file-read-data` on sensitive user paths (`~/.ssh`, `~/.aws`, Keychain databases) [cite: 24, 29, 31]. Adopting the *"Allow Discovery, Deny Content"* pattern—allowing `file-read-metadata` (`stat`) globally while denying `file-read-data` on sensitive directories—prevents data exfiltration without crashing language runtimes that walk parent directory trees during startup [cite: 29, 54]. Outbound network access (`network-outbound`) is denied globally except to the specific `localhost` port where the connector's HTTP/SOCKS5 proxy listens, and once `sandbox_init()` is called, restrictions are permanent and inherited across all child processes [cite: 11, 29, 33].

The plainly stated limits on macOS involve API deprecation, namespace absence, and local IPC surfaces. First, Apple marked `sandbox-exec` and `sandbox_init()` deprecated over a decade ago (`https://developer.apple.com/forums/tags/app-sandbox`); however, because the underlying Seatbelt MAC kernel framework powers Apple's App Sandbox and system daemons, `sandbox-exec` remains present and functional across macOS 26 (Tahoe) and macOS 27 betas, and is relied upon by Chrome, Homebrew, Claude Code, and OpenAI Codex [cite: 1, 24, 30, 47]. Apple's public `App Sandbox` replacement is unusable for this workload because it requires static Xcode code-signing entitlements and cannot dynamically confine user-edited scripts with per-invocation policies [cite: 30, 47]. Second, unlike Linux `bwrap`, Seatbelt is a syscall filter over the real host filesystem rather than a mount namespace, meaning it cannot mount a virtual `tmpfs` to discard unexpected writes or hide file metadata in allowed directories [cite: 7, 47]. Third, Seatbelt shares the `localhost` (`127.0.0.1` / `::1`) interface with the host OS and cannot distinguish between a service started inside the sandbox and a host service listening on loopback [cite: 24]. Fourth, unless Mach service lookups (`mach-lookup`), clipboard services, and Unix domain sockets are explicitly blocked in the `.sb` profile, a confined script can abuse `LaunchServices` or `ssh-agent` sockets to escape confinement—a vector Homebrew 7.0 explicitly closed in September 2026 [cite: 1, 24, 35].

#### Windows Confinement via Write-Restricted Tokens and Job Objects
Windows lacks a single unified kernel command analogous to `bwrap` or `sandbox-exec` (`http://www.luaxe.dev/blog/2026-05-26-what-openai-s-codex-on-windows-sandbox-tells-us-about-the-state-of-process-isola/`) [cite: 6]. As OpenAI's Codex Windows engineering deep dive demonstrated (`https://jonny-johnson.medium.com/a-deep-dive-into-codex-windows-sandbox-a2489bf4ae91` and `https://binaryverseai.com/codex-sandbox-windows-linux-wsl-ai-agent-safety/`), relying solely on UWP **AppContainer** (`LPAC`) breaks standard Win32 Python, Git, and C/C++ build toolchains because AppContainer redirects temporary paths and blocks standard DLL discovery, while **Windows Sandbox** (Hyper-V micro-VM) incurs multi-second startup latency unsuitable for rapid tool calls [cite: 2, 3, 6, 41]. Consequently, the Node.js connector should ship a lightweight Rust/C++ native helper (modeled on OpenAI's `windows-sandbox-rs` and Anthropic's `srt-win.exe`) that operates in a tiered waterfall [cite: 5, 33, 41].

When running in **Zero-Admin Unelevated Mode**, the helper duplicates the user's primary token and calls `CreateRestrictedToken` to strip privileges (`DISABLE_MAX_PRIVILEGE`), disable administrative SIDs, and inject a synthetic capability SID into the token's `RestrictedSids` list, creating a **write-restricted token** [cite: 3, 40, 41, 48]. Under the Windows kernel `AccessCheck` algorithm, any write operation by the process must pass *both* the user's normal SID check and the `RestrictedSids` check [cite: 3, 41]. Before launching the tool, the connector applies an explicit Allow Access Control Entry (ACE) for the synthetic capability SID onto the tool's scratch folder and declared writable workspace directory, and applies explicit Deny ACEs onto `.git`, `.claude`, `.codex`, and `.agents` [cite: 3, 41]. The spawned process is bound to a **Windows Job Object** (`CreateJobObject` + `AssignProcessToJobObject`) configured with `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`, `JOB_OBJECT_LIMIT_ACTIVE_PROCESS`, `JOB_OBJECT_LIMIT_PROCESS_MEMORY`, and `JOB_OBJECT_LIMIT_JOB_TIME`, plus a private desktop (`CreateDesktop`) to block UI message-pump shattering [cite: 6, 40, 48]. If the user grants a **One-Time Admin Elevated Setup** (or runs WSL2; `https://ofox.ai/blog/codex-windows-wsl-installation/`), the connector either routes execution into WSL2's Linux sandbox or provisions a dedicated local sandbox user account (`srt-sandbox` / `CodexSandboxOffline`) with a **Windows Filtering Platform (WFP)** kernel firewall rule keyed to that account's real SID that blocks all outbound traffic except loopback to the host proxy [cite: 3, 33, 40, 41].

The plainly stated limits on Windows in unelevated zero-admin mode must be surfaced clearly to operators. Because Windows Filtering Platform (WFP) and Windows Firewall rules require administrator privileges to install and must bind to a real Windows security principal (user SID) rather than a synthetic restricted SID embedded inside a token, strictly unprivileged Windows execution cannot block raw Winsock `connect()` calls at the kernel level [cite: 3, 40]. In unelevated mode, network isolation relies on scrubbing environment variables, enforcing `HTTP_PROXY`, running pure-Python tools in Pyodide/WASM, and blocking `socket`/`urllib`/`http` imports via the Python AST gate [cite: 40, 49]. Additionally, while a write-restricted token strictly blocks unauthorized file writes, the process still executes under the calling user's identity and retains read access to files where `Everyone` or the user SID holds read permissions unless explicit Deny ACEs are applied [cite: 3, 40, 41]. Modifying NTFS DACLs also cannot enforce split writable root sets on FAT32/exFAT or network drives (`https://www.reddit.com/r/OpenAI/comments/1v3t8cj/codex_on_windows_falls_back_to_the_unelevated/`), and failing to explicitly release primary token and logon-session handles after each command finishes causes `lsass.exe` handle leaks across long runs (`https://github.com/openai/codex/issues/33356`) [cite: 50, 51]. Finally, across all three operating systems, the host HTTP/SOCKS5 proxy filters traffic by destination domain and port (`allowedDomains` / `deniedDomains`); unless MITM TLS inspection is enabled—which breaks clients using mTLS or certificate pinning—the proxy cannot inspect encrypted payload contents against data exfiltration over an explicitly allowlisted domain or via domain fronting [cite: 5, 11, 34, 44].

---

## 3. Tool Interface Declarations, Reproducibility, and Deterministic Execution

### JSON Schema vs. MCP Tool Schemas vs. Typed Capability Manifests

Because tools in this research platform are versioned data artifacts that can be invoked both by external coding agents (via MCP) and by deterministic workflow engines, the interface declaration format must bridge three distinct abstraction levels [cite: 4, 10].

| Schema Paradigm | Structural Scope | Strengths | Deficiencies for Local Sandboxed Execution |
| :--- | :--- | :--- | :--- |
| **Plain JSON Schema** (Draft 2020-12) | Defines data types, required properties, regex constraints, and structural validation for a single JSON payload. | Universal tooling support (`ajv` in Node.js, `pydantic`/`jsonschema` in Python); zero protocol lock-in. | Cannot express separate input/output contracts in a single envelope, lacks tool naming/descriptions, and contains zero execution or security metadata. |
| **MCP Tool Schema** (`tools/list` spec) | Wraps `name`, `description`, `inputSchema` (JSON Schema object), optional `outputSchema`, and behavioral `annotations` (`readOnlyHint`, `destructiveHint`, `idempotentHint`, `openWorldHint`). | Native interoperability with Claude Code, Codex, Zed, and MCP clients [cite: 10, 21]. | `annotations` are untrusted advisory hints for UI prompts, not enforced kernel policies; lacks interpreter pinning, dependency lockhashes, resource limits, and LLM-call declarations. |
| **Typed Capability Manifest** (`tool.manifest.json`) | Canonical superset combining MCP `inputSchema` + `outputSchema` with explicit `runtime`, `capabilities`, `limits`, `callsLlm`, `determinism`, and `provenance` blocks. | Compiles 1:1 down to an MCP Tool Schema for agents while giving the local sandbox runner an enforceable security and reproducibility contract [cite: 5, 11]. | Requires the Node.js connector to project the MCP subset during `tools/list` responses. |

The recommended design is a **Typed Capability Manifest (`tool.manifest.json`)** that embeds standard JSON Schema Draft 2020-12 objects under `inputSchema` and `outputSchema`. When an ACP-driven agent connects to the Node.js connector's MCP server and requests `tools/list`, the connector projects `name`, `description`, `inputSchema`, `outputSchema`, and synthesized `annotations` directly into the MCP wire format. When the agent invokes `tools/call`, the connector validates the incoming arguments against `inputSchema` before spawning the sandbox, configures the OS sandbox strictly from the manifest's `capabilities` and `limits` blocks, and validates the tool's `stdout` JSON payload against `outputSchema` before returning the result to the agent.

### Interpreter Pinning, PEP 723 Lockfiles, and LLM Call Determinism

Guaranteeing that a tool produces identical outputs across time and across Windows, macOS, and Linux machines requires eliminating ambient environment drift through inline dependency locking, parser-differential checks, and mediated LLM gateways [cite: 55, 56, 57]. Rather than managing brittle `requirements.txt` files, Python tools should use the finalized **PEP 723 Inline Script Metadata** standard (`https://peps.python.org/pep-0723/` and `https://packaging.python.org/en/latest/specifications/inline-script-metadata/`) [cite: 55, 58]. Every script declares a `# /// script` TOML block at the top specifying `requires-python` (pinned to a minor series, e.g., `"==3.12.*"`) and `dependencies`, along with a `[tool.uv]` table setting `exclude-newer` to an RFC 3339 timestamp (`"2026-10-01T00:00:00Z"`, documented at `https://discuss.python.org/t/in-praise-of-pep-723/84039`) [cite: 55, 57, 58]. During tool curation, the connector runs `uv lock --script <tool.py>` to generate a companion `<tool.py>.lock` file pinning the exact wheel URLs and SHA-256 digests for all target platforms, and executes the tool via `uv run --offline --locked --script <tool.py>` [cite: 57].

Crucially, the connector must guard against the **PEP 723 Textual vs. AST Parsing Ambiguity** identified in Python packaging discussions in July 2026 (`https://discuss.python.org/t/clarify-that-pep-723-inline-script-metadata-recognition-is-textual/108089`) [cite: 56]. Because the canonical PEP 723 regular expression `(?m)^# /// (?P<type>[a-zA-Z0-9-]+)$\s(?P<content>(^#(| .*)$\s)+)^# ///$` performs a purely textual scan rather than parsing the Python AST, tools like `uv` and `pipx` recognize `# /// script` blocks even when they appear inside a multiline string literal, whereas AST-aware tools like `Pex` skip them [cite: 55, 56, 58]. An LLM-generated script that embeds a template or docstring containing `# /// script` can therefore trigger a parser differential or fail with a duplicate-block error [cite: 55, 56]. The connector's static validator must verify that the PEP 723 block appears *only* at line 1 (or immediately following a `#!` shebang) and that the remainder of the file contains zero textual matches for `^# ///`.

Before spawning any tool process, the connector scrubs the host environment (`--clearenv` / `CLAUDE_CODE_SUBPROCESS_ENV_SCRUB=1`) and injects a deterministic environment baseline (`PYTHONHASHSEED=0`, `PYTHONDONTWRITEBYTECODE=1`, `PYTHONUTF8=1`, `TZ=UTC`, `LC_ALL=C.UTF-8`, `SOURCE_DATE_EPOCH=0`) [cite: 16, 36, 37, 47]. If the tool manifest declares `"callsLlm": false`, the tool receives zero API keys and zero access to LLM endpoints. If `"callsLlm": true`, the tool is never handed raw `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` credentials [cite: 16, 47]; instead, the connector injects `RESEARCH_LLM_IPC_URL` pointing to the host connector's local loopback or Unix-socket gateway. This gateway enforces the manifest's `maxLlmCalls` and `maxTotalTokens` budgets, forces `temperature: 0` and a fixed `seed` when deterministic mode is active, logs all prompt/response pairs to the workflow provenance store, and supports replay-caching keyed by `(model_id, prompt_sha256, parameters_sha256)` for reproducible workflow re-execution.

---

## 4. Gating LLM-Generated Tools: Static Analysis, Patterns, and Curator Workflows

### Failure Modes of Agent-Authored Code and the Restrictiveness Lattice

When an LLM agent writes or modifies a skill or tool, production systems observe two distinct classes of failure: **engineering drift** and **containment evasion** (`https://github.com/addyosmani/agent-skills/blob/main/skills/using-agent-skills/SKILL.md`) [cite: 1, 5, 59]. Engineering drift manifests when an agent silently guesses ambiguous requirements instead of surfacing explicit assumptions, overcomplicates implementations by generating 1,000 lines of abstraction where 100 lines of standard library code suffice, refactors orthogonal code outside task scope, or omits runtime verification evidence [cite: 59]. Containment evasion—whether induced by indirect prompt injection from external data or reward hacking during test loops—manifests when an agent hallucinates typosquatted packages, reads ambient secrets (`~/.ssh/id_rsa`, `~/.aws/credentials`, `~/.npmrc`), modifies repository hooks (`.git/hooks/pre-commit`) or harness configs (`.codex/config.toml`, `.claude/settings.json`, `.mcp.json`), or requests weakened sandbox settings in the tool manifest [cite: 1, 5, 15, 45].

To prevent an LLM-authored manifest from weakening host security, the Node.js connector must enforce **The Restrictiveness Lattice** (`https://dev.to/uenyioha/os-level-sandboxing-kernel-isolation-for-ai-agents-3fdg`) [cite: 5]. Isolation levels and capabilities are modeled as a mathematical partial order:

$$\text{Policy}_{\text{effective}} = \min_{\text{lattice}}\left(\text{Policy}_{\text{global\_operator}}, \text{Policy}_{\text{workflow}}, \text{Policy}_{\text{tool\_manifest}}\right)$$

Under this `min` guard, merging configuration layers always moves *outward* toward stricter confinement: an LLM-authored tool manifest can restrict itself further than the operator policy (for example, declaring `network: "none"` or `filesystem.write: []` in a workspace that permits writes), but it can **never downgrade isolation** below the global floor (meaning a tool manifest requesting `sandbox: "none"` or write access to `~/.ssh` is rejected at load time with a fatal policy violation) [cite: 5].

### AST Validation Pipeline and Two-Phase Execution Gating

Before any LLM-authored or modified tool is presented to the human curator for approval, the Node.js connector executes an automated four-stage staging pipeline [cite: 1, 9, 49]. In the first stage, the connector runs schema linting, validating `SKILL.md` via `skills-ref validate` (checking the 64-character lowercase-hyphen `name` rule, 1,024-character third-person `description` rule, and frontmatter keys) and validating `tool.manifest.json` against the strict meta-schema [cite: 9]. In the second stage, for Python tools, a static analyzer parses the source file using Python's built-in `ast.parse(source, mode='exec')` (`https://docs.python.org/3/library/ast.html`) without executing it [cite: 49, 60, 61]. Walking the syntax tree via `ast.walk`—following the production pattern implemented in Microsoft's `hve-core` AST gate (`https://github.com/microsoft/hve-core/issues/1017`)—the validator inspects all `ast.Import` and `ast.ImportFrom` nodes, blocking high-risk standard library modules (`subprocess`, `pty`, `shutil`, `ctypes`, `cffi`, `socket`, `http`, `urllib`, `pickle`, `marshal`, `importlib`, `webbrowser`) unless the corresponding capability (`allowSubprocess` or `network.allowedDomains`) is explicitly declared in `tool.manifest.json` and highlighted in the curator diff [cite: 49]. Simultaneously, the AST walker rejects any `ast.Call` targeting dangerous builtins (`eval`, `exec`, `__import__`, `compile`, `breakpoint`) as well as indirect reflection bypasses (`getattr`, `setattr`, `delattr`, `globals`, `locals`, `vars`) that could be used to construct `getattr(builtins, 'exec')` dynamically [cite: 49, 60].

In the third stage, adopting the two-phase sandboxing architecture introduced in Homebrew 7.0 (`https://nesbitt.io/2026/09/24/package-manager-sandboxing.html`), dependency resolution is strictly separated from code execution [cite: 1]. During the networked fetch phase, the connector runs `uv lock --script` and downloads wheels using `--only-binary :all:` (forbidding source distributions `sdist` that execute arbitrary `setup.py` build scripts) through the domain-restricted proxy [cite: 1, 8]. During the subsequent offline verification phase, the connector executes the LLM-generated unit tests (`test_<tool>.py`) inside the OS sandbox with **zero network access** (`--unshare-net` / `(deny network*)`), read-only dependency caches, and synthetic fixture inputs, verifying that outputs conform to `outputSchema` and remain byte-identical across repeated runs [cite: 1, 29, 36, 59]. Finally, in the fourth stage, only after static and sandboxed dynamic checks pass does the connector present a unified diff to the human curator; curator approval records the SHA-256 Merkle tree digest of `(SKILL.md + tool.manifest.json + script.py + script.py.lock)` in the local host trust store (`approved_artifacts.sqlite`), which resides outside any agent-accessible directory and is denied read/write across all sandbox profiles [cite: 4, 5, 35].

### Human Curator Review Checklist for LLM-Written Tools and Skills

When reviewing an LLM-authored or LLM-modified skill/tool diff in the curator interface, the human reviewer must verify the artifact against the following structured gate:

| Review Domain | Specific Verification Item | Primary Threat / Failure Mode Mitigated |
| :--- | :--- | :--- |
| **1. Supply Chain & Dependencies** | Confirm all PEP 723 / `package.json` dependencies are well-known packages (not hallucinated or typosquatted names), pinned with an `exclude-newer` cutoff and a committed `.lock` file containing binary wheel hashes only (`--only-binary :all:`) [cite: 1, 57]. | Prevents slopsquatting, malicious `postinstall`/`setup.py` code execution (`Shai-Hulud` / `nx` worms), and silent upstream rug-pulls [cite: 1, 14]. |
| **2. Capability & Network Scope** | Verify that `capabilities.network.allowedDomains` is empty (`[]`) unless the tool's core purpose requires external fetching; if non-empty, confirm every domain/port is minimal and cannot be used as an open data exfiltration sink (e.g., reject pastebins, webhook sites, or wildcard `*.amazonaws.com`) [cite: 5, 11, 14, 44]. | Blocks exfiltration of local research data or credentials over allowed HTTPS channels and prevents fetching remote prompt-injection instructions at runtime [cite: 4, 5, 14, 44]. |
| **3. Filesystem & Path Discipline** | Ensure all file I/O operates strictly on paths passed via validated input arguments or `$TOOL_SCRATCH_DIR`; reject any hardcoded references to `$HOME`, `~`, `..`, symlinks pointing outside the workspace, or workspace metadata folders (`.git`, `.claude`, `.codex`, `.agents`, `.mcp.json`) [cite: 5, 15, 24]. | Prevents overwriting user dotfiles, tampering with Git hooks, or performing zero-click sandbox downgrade attacks [cite: 5, 15, 24]. |
| **4. Code & AST Hygiene** | Confirm zero usage of dynamic code execution (`eval`, `exec`, `compile`, `__import__`), reflection bypasses (`getattr`, `globals`, `locals`), or raw shell invocation (`subprocess.Popen(..., shell=True)`, `os.system`) [cite: 49, 60]. | Eliminates command injection when the tool processes untrusted strings or filenames during workflow execution [cite: 14, 49]. |
| **5. Secret & Environment Isolation** | Verify the code contains no embedded tokens/keys and does not dump `os.environ` into logs, error messages, or return payloads [cite: 4, 7, 16]. | Prevents accidental leakage of workflow tokens into the agent's LLM context window or persistent logs [cite: 4, 14, 16]. |
| **6. Resource, LLM & Determinism Bounds** | Check that `limits.timeoutMs`, `limits.maxMemoryMb`, and `limits.maxOutputBytes` are tightly bounded; if `callsLlm: true`, verify `maxLlmCalls` and `maxTotalTokens` are capped and routed exclusively through the connector's local proxy [cite: 6, 11]. | Prevents infinite loops, runaway API billing, fork bombs, or context-window flooding via multi-megabyte `stdout` dumps [cite: 4, 6]. |
| **7. Skill Prompt & Compaction Safety** | For `SKILL.md`, confirm `description` is written in third person with explicit trigger boundaries, contains zero external URLs fetched as instructions, and places critical safety/verification rules within the top 5,000 tokens [cite: 4, 9, 14]. | Ensures accurate startup routing, prevents indirect prompt injection via remote Markdown, and guarantees rules survive Claude Code context auto-compaction [cite: 4, 14]. |
| **8. Simplicity & Verification Evidence** | Confirm the implementation avoids unnecessary abstractions, handles edge cases with actionable error messages, and includes passing deterministic unit tests [cite: 9, 59]. | Counteracts LLM overcomplication and ensures the tool fulfills its declared contract before entering production workflows [cite: 59]. |

---

## 5. Content-Addressed Caching and Lazy Loading on the Local PC

### Merkle-Hashed Artifact Store and Decoupled Environment Caching

Because processes are versioned data in this platform—where agents and users frequently iterate on tool logic and switch between workflow branches—storing virtual environments inside working directories or rebuilding dependencies on every edit creates prohibitive disk and latency overhead. The Node.js connector resolves this by managing a local **Content-Addressed Storage (CAS)** repository outside the workspace at `~/.research-connector/cas/` (or `%LOCALAPPDATA%\research-connector\cas\` on Windows), keyed by two distinct SHA-256 digests that separate code identity from environment identity.

The first digest is the **Artifact Tree Hash (`artifact_sha256`)**, computed as a canonical Merkle tree hash over the normalized bytes of all files in the skill or tool version (`SKILL.md`, `tool.manifest.json`, `script.py`, `script.py.lock`, and any `references/` or `assets/` files). This hash uniquely identifies the exact version of the skill or tool and serves as the primary key in the **Curator Approval Ledger** (`approved_artifacts.sqlite`) [cite: 5]. The second digest is the **Decoupled Environment Hash (`env_sha256`)**, computed solely over the runtime dependency specification:

$$\text{env\_sha256} = \text{SHA256}\left(\text{runtime\_type} \parallel \text{requires\_python} \parallel \text{canonical}(\text{script.py.lock}) \parallel \text{os\_arch\_tag}\right)$$

Virtual environments are materialized at `~/.research-connector/envs/<env_sha256>/`. Because `env_sha256` excludes `script.py` and `SKILL.md`, an LLM agent or researcher can modify a tool's Python logic 50 times during an iterative debugging session—producing 50 distinct `artifact_sha256` tree hashes—while reusing the exact same pre-hydrated `~/.research-connector/envs/<env_sha256>/` directory with **zero package installation latency** so long as the dependencies in `script.py.lock` remain unchanged. Furthermore, `uv` natively maintains a global content-addressed wheel cache utilizing copy-on-write reflinks (APFS on macOS, Btrfs/XFS on Linux) and hardlinks (NTFS on Windows, ext4 on Linux), meaning that even when a new `env_sha256` is created, shared packages like `numpy` or `pydantic` consume zero additional disk blocks.

### Three-Stage Lazy Hydration Lifecycle

To keep connector startup instantaneous (`< 50 ms`) and minimize memory and context usage even when a workspace references hundreds of historical tool versions, the Node.js connector implements a three-stage lazy hydration pipeline aligned with Agent Skills progressive disclosure [cite: 4, 9, 12]:

| Hydration Stage | Trigger Event | Filesystem & Memory Actions on Host PC | Latency & Context Cost |
| :--- | :--- | :--- | :--- |
| **Stage 0: Metadata Indexing & Symlink Projection** | Connector startup or workflow branch checkout. | Reads the active workflow's lock pointers (`skill_name -> artifact_sha256`); verifies signatures in `approved_artifacts.sqlite`; creates lightweight directory symlinks in `.agents/skills/<name>` and `.claude/skills/<name>` pointing to the read-only CAS tree; registers MCP tool schemas in memory from cached `tool.manifest.json` blobs without touching virtualenvs [cite: 4, 9]. | `< 10 ms` disk I/O; `~100 tokens` per active skill in agent prompt; `0 MB` virtualenv RAM/disk hydration [cite: 4, 9]. |
| **Stage 1: Instructional Activation** | Agent matches task to skill `description` and reads `SKILL.md` (or `references/*.md`). | OS resolves symlink into the read-only CAS blob store (`~/.research-connector/cas/trees/<artifact_sha256>/SKILL.md`) [cite: 4, 9, 12]. No scripts or Python environments are initialized. | `< 1 ms` file read; `< 5,000 tokens` added to agent context [cite: 4, 9]. |
| **Stage 2: Just-In-Time Execution Hydration** | Agent calls MCP `tools/call` or invokes a bundled skill script via connector wrapper. | 1. Re-verifies `artifact_sha256` against Curator Trust Store (blocking unapproved edits) [cite: 5].<br>2. Checks if `~/.research-connector/envs/<env_sha256>/.ready` exists; if absent, acquires an atomic file lock (`flock`) and hydrates the venv offline from the wheel cache via hardlinks/reflinks.<br>3. Allocates an ephemeral `$TOOL_SCRATCH_DIR`, bind-mounts the CAS tree and venv **read-only**, and executes the script inside the OS sandbox [cite: 35, 36]. | `5–30 ms` warm start (`200–800 ms` first-ever cold hardlink hydration); `0 tokens` for script source (only validated JSON output enters context) [cite: 4, 32]. |

Garbage collection runs asynchronously on connector idle: a mark-and-sweep pass retains all `env_sha256` directories referenced by the current workspace's active workflow heads plus an LRU window (such as the last 14 days), safely pruning unreferenced virtual environments while preserving the compressed CAS blobs for historical reproducibility.

---

## 6. Recommended Reference Implementation: Minimal Skill, Tool, and OS Profiles

The following reference implementation demonstrates how a skill (`csv-anomaly-detector`) and a versioned tool (`detect_zscore_anomalies`) integrate across the filesystem, manifest, Python script, and OS sandbox layers. The skill directory is stored in the content-addressed store and projected via symlink into `.agents/skills/csv-anomaly-detector` and `.claude/skills/csv-anomaly-detector` [cite: 4, 9].

| Relative File Path in Skill Directory | Artifact Classification | Architectural Role & Validation Constraint |
| :--- | :--- | :--- |
| `csv-anomaly-detector/SKILL.md` | Mandatory Skill Definition | Contains YAML frontmatter (`name`, `description`, `license`, `compatibility`, `metadata`, `allowed-tools`) and Markdown instructions with critical rules placed in the top 5,000 tokens to survive Claude Code auto-compaction [cite: 4, 9]. |
| `csv-anomaly-detector/references/statistical-methods.md` | Optional Reference Asset | Linked one level deep from `SKILL.md`; loaded by the agent only on demand when distribution skew requires threshold tuning [cite: 9]. |
| `csv-anomaly-detector/scripts/tool.manifest.json` | Typed Capability Manifest | Declares MCP `inputSchema` and `outputSchema`, `callsLlm: false`, resource limits, and minimum OS sandbox capabilities [cite: 5, 11]. |
| `csv-anomaly-detector/scripts/detect_zscore_anomalies.py` | Versioned Executable Tool | Single-file Python script with inline PEP 723 metadata (`requires-python`, `dependencies`, `exclude-newer`) validated by `ast.parse` [cite: 49, 55, 57]. |
| `csv-anomaly-detector/scripts/detect_zscore_anomalies.py.lock` | Cross-Platform Lockfile | Immutable `uv` lockfile pinning exact wheel URLs and SHA-256 hashes; hashed to compute `env_sha256` [cite: 57]. |

### Minimal Example Skill (SKILL.md)

---
name: csv-anomaly-detector
description: Detects statistical outliers and schema anomalies in local CSV datasets using Z-score thresholds. Use when analyzing tabular data, auditing research measurements, or filtering corrupted rows before downstream modeling. Do not use for unstructured text logs or image files.
license: Apache-2.0
compatibility: Requires Python 3.12+ managed via uv and the local research MCP connector. Runs fully offline.
metadata:
  author: research-workflow-engine
  version: "1.2.0"
  artifact-sha256: "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
allowed-tools: mcp__research_connector__detect_zscore_anomalies Read
---

# CSV Statistical Anomaly Detection Procedure

## Non-Negotiable Execution Rules (Compaction-Protected)
1. Never parse large CSV files directly inside the conversation context window.
2. Always invoke the sandboxed MCP tool `detect_zscore_anomalies` (or run `scripts/detect_zscore_anomalies.py` through the connector runner) with an explicit `input_path` inside the workspace.
3. Verify that `row_count > 0` in the returned JSON output before reporting findings.

## Step-by-Step Workflow
1. Identify the target CSV file path relative to the workspace root and the numeric column name to audit.
2. Call `detect_zscore_anomalies` with `csv_path`, `column`, and `z_threshold` (default `3.0`).
3. Inspect the structured JSON output containing `summary_stats` and `anomalies`.
4. If the distribution is heavily skewed, consult [the statistical reference guide](references/statistical-methods.md) for threshold adjustment rules.

### Minimal Example Tool Manifest (tool.manifest.json)

```json
{
  "$schema": "https://research-tool.internal/schemas/tool-manifest-v1.json",
  "name": "detect_zscore_anomalies",
  "version": "1.2.0",
  "description": "Computes mean, standard deviation, and row-level Z-score anomalies for a numeric column in a workspace CSV file.",
  "runtime": {
    "kind": "python-pep723",
    "entrypoint": "scripts/detect_zscore_anomalies.py",
    "lockfile": "scripts/detect_zscore_anomalies.py.lock",
    "pythonVersion": "==3.12.*"
  },
  "callsLlm": false,
  "determinism": {
    "idempotent": true,
    "seedEnvVar": "PYTHONHASHSEED",
    "fixedSeed": "0"
  },
  "limits": {
    "timeoutMs": 15000,
    "maxMemoryMb": 512,
    "maxCpuCores": 1,
    "maxOutputBytes": 262144
  },
  "capabilities": {
    "minimumSandboxLevel": "os-kernel",
    "filesystem": {
      "read": ["$WORKSPACE", "$CAS_ENV"],
      "write": ["$TOOL_SCRATCH_DIR"],
      "denyRead": ["~/.ssh", "~/.aws", "~/.gnupg", "~/.npmrc", "$WORKSPACE/.git/hooks", "$WORKSPACE/.claude", "$WORKSPACE/.codex", "$WORKSPACE/.agents"]
    },
    "network": {
      "mode": "none",
      "allowedDomains": []
    },
    "allowSubprocess": false,
    "allowUnixSockets": false
  },
  "mcpAnnotations": {
    "readOnlyHint": true,
    "destructiveHint": false,
    "idempotentHint": true,
    "openWorldHint": false
  },
  "inputSchema": {
    "type": "object",
    "required": ["csv_path", "column"],
    "additionalProperties": false,
    "properties": {
      "csv_path": {
        "type": "string",
        "description": "Relative path to the CSV file inside the workspace.",
        "pattern": "^(?!/)(?!.*\\.\\.)[a-zA-Z0-9_./-]+\\.csv$"
      },
      "column": {
        "type": "string",
        "minLength": 1,
        "maxLength": 128
      },
      "z_threshold": {
        "type": "number",
        "minimum": 1.0,
        "maximum": 10.0,
        "default": 3.0
      }
    }
  },
  "outputSchema": {
    "type": "object",
    "required": ["row_count", "mean", "std_dev", "anomalies"],
    "additionalProperties": false,
    "properties": {
      "row_count": { "type": "integer", "minimum": 0 },
      "mean": { "type": "number" },
      "std_dev": { "type": "number", "minimum": 0 },
      "anomalies": {
        "type": "array",
        "items": {
          "type": "object",
          "required": ["row_index", "value", "z_score"],
          "properties": {
            "row_index": { "type": "integer" },
            "value": { "type": "number" },
            "z_score": { "type": "number" }
          }
        }
      }
    }
  },
  "provenance": {
    "authoredBy": "agent:claude-code-acp",
    "curatedBy": "human:lead-researcher@example.org",
    "reviewedAt": "2026-10-19T10:00:00Z",
    "artifactSha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    "envSha256": "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"
  }
}
```

### Minimal Reproducible Python Tool (detect_zscore_anomalies.py)

```python
# /// script
# requires-python = "==3.12.*"
# dependencies = [
#   "pydantic==2.9.2",
# ]
# [tool.uv]
# exclude-newer = "2026-10-01T00:00:00Z"
# ///

import csv
import json
import math
import pathlib
import sys
from pydantic import BaseModel, Field


class ToolInput(BaseModel):
    csv_path: str
    column: str
    z_threshold: float = Field(default=3.0, ge=1.0, le=10.0)


def run_tool(raw_stdin: str) -> dict:
    params = ToolInput.model_validate_json(raw_stdin)
    workspace = pathlib.Path.cwd().resolve()
    target = (workspace / params.csv_path).resolve()

    if not target.is_relative_to(workspace) or not target.is_file():
        raise ValueError(f"Path outside workspace or missing: {params.csv_path}")

    values: list[tuple[int, float]] = []
    with target.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None or params.column not in reader.fieldnames:
            raise ValueError(f"Column '{params.column}' not found in CSV header.")
        for idx, row in enumerate(reader, start=1):
            raw_val = row.get(params.column, "")
            if raw_val not in ("", None):
                values.append((idx, float(raw_val)))

    n = len(values)
    if n == 0:
        return {"row_count": 0, "mean": 0.0, "std_dev": 0.0, "anomalies": []}

    mean = sum(v for _, v in values) / n
    variance = sum((v - mean) ** 2 for _, v in values) / n
    std_dev = math.sqrt(variance)

    anomalies = []
    if std_dev > 0.0:
        for row_idx, val in values:
            z_score = abs(val - mean) / std_dev
            if z_score >= params.z_threshold:
                anomalies.append(
                    {
                        "row_index": row_idx,
                        "value": round(val, 6),
                        "z_score": round(z_score, 4),
                    }
                )

    return {
        "row_count": n,
        "mean": round(mean, 6),
        "std_dev": round(std_dev, 6),
        "anomalies": anomalies,
    }


if __name__ == "__main__":
    try:
        payload = sys.stdin.read()
        result = run_tool(payload)
        sys.stdout.write(json.dumps(result, sort_keys=True) + "\n")
    except Exception as exc:
        sys.stderr.write(json.dumps({"error": str(exc)}) + "\n")
        sys.exit(1)
```

### OS Confinement Profiles (macOS Seatbelt and Linux Bubblewrap)

When the Node.js connector executes `detect_zscore_anomalies.py` on **macOS**, it invokes `/usr/bin/sandbox-exec -f profile.sb` with the following generated Seatbelt profile [cite: 15, 29, 31, 46]:

```scheme
(version 1)
(deny default)

;; Allow process execution and dynamic linker mapping
(allow process-exec*)
(allow process-fork)
(allow sysctl-read)
(allow file-map-executable)

;; Allow metadata discovery (stat) while blocking sensitive content reads
(allow file-read-metadata)
(deny file-read*
  (subpath (param "USER_SSH_DIR"))
  (subpath (param "USER_AWS_DIR"))
  (subpath (param "USER_KEYCHAIN_DIR")))

;; Allow reading system libraries, read-only CAS venv, and workspace
(allow file-read*
  (subpath "/System")
  (subpath "/usr/lib")
  (subpath "/usr/share")
  (subpath "/private/var/db/dyld")
  (subpath "/dev/urandom")
  (subpath "/dev/null")
  (subpath (param "CAS_ENV_DIR"))
  (subpath (param "CAS_TOOL_DIR"))
  (subpath (param "WORKSPACE_DIR")))

;; Allow writing ONLY to ephemeral tool scratch directory
(allow file-write*
  (subpath (param "TOOL_SCRATCH_DIR"))
  (literal "/dev/null"))

;; Explicitly deny writes to workspace config and git hooks even if workspace write is enabled
(deny file-write*
  (subpath (param "WORKSPACE_GIT_DIR"))
  (subpath (param "WORKSPACE_AGENTS_DIR"))
  (subpath (param "WORKSPACE_CLAUDE_DIR")))

;; Complete network and IPC block for offline tool
(deny network*)
```

On **Linux (and WSL2)**, the equivalent confinement is enforced via `bubblewrap` and `apply-seccomp` [cite: 33, 35, 36, 52]:

```bash
/usr/bin/bwrap \
  --die-with-parent \
  --new-session \
  --unshare-all \
  --cap-drop ALL \
  --ro-bind /usr /usr \
  --ro-bind /lib /lib \
  --ro-bind-try /lib64 /lib64 \
  --ro-bind /bin /bin \
  --proc /proc \
  --dev /dev \
  --tmpfs /tmp \
  --ro-bind "$CAS_ENV_DIR" "$CAS_ENV_DIR" \
  --ro-bind "$CAS_TOOL_DIR" "$CAS_TOOL_DIR" \
  --ro-bind "$WORKSPACE_DIR" "$WORKSPACE_DIR" \
  --tmpfs "$WORKSPACE_DIR/.git/hooks" \
  --bind "$TOOL_SCRATCH_DIR" "$TOOL_SCRATCH_DIR" \
  --chdir "$WORKSPACE_DIR" \
  --clearenv \
  --setenv PATH "$CAS_ENV_DIR/bin:/usr/bin:/bin" \
  --setenv PYTHONHASHSEED "0" \
  --setenv PYTHONDONTWRITEBYTECODE "1" \
  --setenv TZ "UTC" \
  --setenv LC_ALL "C.UTF-8" \
  -- "$SECCOMP_HELPER_BIN" "$UNIX_BLOCK_BPF" \
  "$CAS_ENV_DIR/bin/python" "$CAS_TOOL_DIR/scripts/detect_zscore_anomalies.py"
```

---

## 7. Architectural Synthesis and Deployment Recommendations

Operationalizing a local research platform where processes are mutable data requires unifying protocol interoperability, kernel-enforced confinement, static AST gating, and content-addressed caching into a single cohesive runtime inside the Node.js connector [cite: 4, 5, 10, 11]. At the harness orchestration layer, engineering teams should standardize on the open Agent Skills specification (`https://agentskills.io/specification`), materializing read-only skill trees from the content-addressed store into `.agents/skills/<name>` with automatic directory symlinks in `.claude/skills/<name>` so that Claude Code, OpenAI Codex, and VS Code Copilot discover the same canonical artifacts [cite: 4, 9]. Driving Claude Code (`claude-agent-acp`) and OpenAI Codex (`codex-acp`) over the Agent Client Protocol (`stdio` JSON-RPC 2.0, `https://agentclientprotocol.com/protocol/v1/overview`) while injecting the connector's local MCP server during `session/new` ensures that agents invoke tools via structured, schema-validated MCP calls rather than raw, unmediated shell commands [cite: 10, 18, 20, 21].

At the execution and security layer, the connector must enforce a strict partial-order Restrictiveness Lattice where tool manifests can tighten permissions but never weaken the host operator floor [cite: 5]. Pure-Python, zero-dependency data transformations can be routed into a pre-warmed Pyodide/WASM worker pool for instant cross-platform capability isolation, while general Python and CLI tools are wrapped in OS-level sandboxes via `@anthropic-ai/sandbox-runtime` (`https://github.com/anthropics/sandbox-runtime`) or `@jarkkojs/landstrip` (`https://github.com/jarkkojs/landstrip`)—leveraging `bubblewrap`/`Landlock` + `seccomp` on Linux, `/usr/bin/sandbox-exec` Seatbelt on macOS, and Write-Restricted Tokens + Job Objects on Windows [cite: 5, 6, 11, 43]. On Windows machines operating without administrator privileges or WSL2, the runtime must enforce offline execution via the Python AST import blocker and clearly communicate to operators that kernel-level WFP network egress filtering requires a one-time elevated helper setup [cite: 3, 33, 40, 49].

Finally, to guarantee supply-chain integrity and low-latency iteration, all Python tools must declare dependencies via PEP 723 inline script metadata (`https://peps.python.org/pep-0723/`) locked with `uv` (`--only-binary :all:`) during a networked fetch phase prior to offline sandboxed testing [cite: 1, 55, 57]. Gating every LLM-authored tool through `ast.parse` static analysis—blocking dangerous builtins, reflection bypasses, PEP 723 multiline string ambiguities, and undeclared network/subprocess imports—before presenting the unified diff and review checklist to the human curator prevents malicious or defective code from entering the workflow catalog [cite: 49, 56, 59, 60]. By keying curator approvals to the full Merkle tree digest (`artifact_sha256`) while keying cached virtual environments strictly to the dependency lockfile digest (`env_sha256`), the local PC connector guarantees cryptographic execution integrity while delivering sub-30-millisecond warm starts across iterative research workflows [cite: 5, 32].

<!-- End of verbatim report body -->

## Captured citation map

- [cite: 1] Package Manager Sandboxing - Andrew Nesbitt: <https://nesbitt.io/2026/09/24/package-manager-sandboxing.html>
- [cite: 2] OpenAI Built Codex's Windows Sandbox the Hard Way: <https://humphreytheodore.com/writing/openai-codex-windows-sandbox-engineering-deep-dive>
- [cite: 3] Codex Sandbox: 7 Critical Lessons For AI Agent Safety Today: <https://binaryverseai.com/codex-sandbox-windows-linux-wsl-ai-agent-safety/>
- [cite: 4] Claude Skills & Agent Skills Explained: SKILL.md vs MCP: <https://www.alekseialeinikov.com/en/blog/topics/ai/agent-skills-explained-skill-md-vs-mcp>
- [cite: 5] OS-Level Sandboxing: Kernel Isolation for AI Agents - DEV Community: <https://dev.to/uenyioha/os-level-sandboxing-kernel-isolation-for-ai-agents-3fdg>
- [cite: 6] What OpenAI's Codex-on-Windows Sandbox Tells Us About the: <http://www.luaxe.dev/blog/2026-05-26-what-openai-s-codex-on-windows-sandbox-tells-us-about-the-state-of-process-isola/>
- [cite: 7] Claude Code is an operating system in miniature: <https://thecomputersciencebook.com/posts/claude-code-os-in-miniature/>
- [cite: 8] Claude Code Sandboxing | Build This Now: <https://www.buildthisnow.com/blog/guide/setup/sandboxing-guide>
- [cite: 9] Specification - Agent Skills: <https://agentskills.io/specification>
- [cite: 10] Agent Client Protocol (ACP): The LSP for AI Coding Agents Explained: <https://blog.marcnuri.com/agent-client-protocol-acp-introduction>
- [cite: 11] GitHub - anthropics/sandbox-runtime: <https://github.com/anthropics/sandbox-runtime>
- [cite: 12] Agent Skills Overview - Agent Skills: <https://agentskills.io/home>
- [cite: 13] Agent Skills | Microsoft Learn: <https://learn.microsoft.com/en-us/agent-framework/agents/skills>
- [cite: 14] Agent Skills - Claude Platform Docs: <https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview>
- [cite: 15] OpenAI Codex CLI -- Sandbox Analysis Report - Agent Safehouse: <https://agent-safehouse.dev/docs/agent-investigations/codex>
- [cite: 16] Sandboxing AI agents on Upsun: <https://developer.upsun.com/posts/tutorials/sandboxing-ai-agents-on-upsun>
- [cite: 17] Agent Client Protocol (ACP) - GitHub: <https://github.com/agentclientprotocol>
- [cite: 18] Agent Client Protocol Overview — ACPex v0.1.1 - Hexdocs: <https://hexdocs.pm/acpex/protocol_overview.html>
- [cite: 19] Overview - Agent Client Protocol: <https://agentclientprotocol.com/protocol/v1/overview>
- [cite: 20] Transports - Agent Client Protocol: <https://agentclientprotocol.com/protocol/v1/transports>
- [cite: 21] Schema - Agent Client Protocol: <https://agentclientprotocol.com/protocol/v1/schema>
- [cite: 22] ACP integrations - Features - Docs - Kiro: <https://kiro.dev/docs/acp/>
- [cite: 23] Extensibility - Agent Client Protocol: <https://agentclientprotocol.com/protocol/v1/extensibility>
- [cite: 24] GitHub - archie-judd/agent-sandbox.nix: Lightweight and declarative: <https://github.com/archie-judd/agent-sandbox.nix>
- [cite: 25] Enable Node.js Permission Model: <https://www.nodejs-security.com/learn/nodejs-runtime-security/nodejs-permissions-model>
- [cite: 26] [Vulnerability] nodejs/node: Permission Model Bypass #116 - GitHub: <https://github.com/spaceraccoon/vulnerability-spoiler-alert/issues/116>
- [cite: 27] What Is Node.js Experimental Permission Model? Definition: <https://nhimg.org/glossary/nodejs-experimental-permission-model/>
- [cite: 28] Permissions | Node.js v21.7.1 Documentation: <https://nodejs.org/download/release/v21.7.1/docs/api/permissions.html>
- [cite: 29] macOS Seatbelt - Nono Docs: <https://alwaysfurther.mintlify.app/cli/internals/seatbelt>
- [cite: 30] App Sandbox | Apple Developer Forums: <https://developer.apple.com/forums/tags/app-sandbox>
- [cite: 31] Practical Agent Sandbox Configurations: FreeBSD Jails and macOS: <https://wal.sh/research/agent-sandbox-practical-configs>
- [cite: 32] Agent Sandboxes, how to create millions of them - Mrinal Wadhwa: <https://mrinal.com/articles/agent-sandboxes/>
- [cite: 33] carderne/sandbox-runtime - NPM: <https://www.npmjs.com/package/@carderne/sandbox-runtime>
- [cite: 34] Best AI Agent Tools for DevOps on Linux in 2026 - yeet: <https://yeet.cx/topical-takes/best-ai-agent-tools-devops>
- [cite: 35] oddsjam/pi-sandbox · Packages - Pi coding agent: <https://pi.dev/packages/@oddsjam/pi-sandbox>
- [cite: 36] How Claude Code and Codex Sandbox Untrusted Code - Medium: <https://medium.com/@Koukyosyumei/how-claude-code-and-codex-sandbox-untrusted-code-ba39b493046a>
- [cite: 37] pi-plan-execute-auto · Packages - Pi coding agent: <https://pi.dev/packages/pi-plan-execute-auto?name=sub+agents&page=6>
- [cite: 38] Easy Sandboxing on Linux with Bubblewrap: <https://bxt.rs/blog/easy-sandboxing-on-linux-with-bubblewrap/>
- [cite: 39] Bubblewrap - ArchWiki: <https://wiki.archlinux.org/title/Bubblewrap>
- [cite: 40] Codex CLI on Windows 2026: Native vs WSL2 Install Guide - Ofox AI: <https://ofox.ai/blog/codex-windows-wsl-installation/>
- [cite: 41] A Deep Dive into Codex Windows Sandbox - Medium: <https://jonny-johnson.medium.com/a-deep-dive-into-codex-windows-sandbox-a2489bf4ae91>
- [cite: 42] Choose a sandbox environment - Claude Code Docs: <https://code.claude.com/docs/en/sandbox-environments>
- [cite: 43] Landstrip sandbox · Issue #291 · anthropics/sandbox-runtime - GitHub: <https://github.com/anthropics/sandbox-runtime/issues/291>
- [cite: 44] sandbox-runtime - PyPI: <https://pypi.org/project/sandbox-runtime/>
- [cite: 45] The State of Cursor, November 2025: When Sandboxing Leaks Your: <https://luca-becker.me/blog/cursor-sandboxing-leaks-secrets/>
- [cite: 46] Apple Sandbox Guide v1.0 - Reverse Engineering: <https://reverse.put.as/wp-content/uploads/2011/09/Apple-Sandbox-Guide-v1.0.pdf>
- [cite: 47] Agent Safehouse – macOS-native sandboxing for local agents: <https://hn.nuxt.dev/item/47301085>
- [cite: 48] 24 Deadly Sins of Software Security - Repository UNIKOM: <https://repository.unikom.ac.id/45962/1/%5BMichael_Howard%2C_David_LeBlanc%2C_John_Viega%5D_24_Dea%28BookFi.org%29.pdf>
- [cite: 49] importlib code execution in build_deck.py content-extra.py loading: <https://github.com/microsoft/hve-core/issues/1017>
- [cite: 50] Codex on Windows falls back to the unelevated sandbox - Reddit: <https://www.reddit.com/r/OpenAI/comments/1v3t8cj/codex_on_windows_falls_back_to_the_unelevated/>
- [cite: 51] Windows: sandboxed exec leaks 3–5 lsass handles per command: <https://github.com/openai/codex/issues/33356>
- [cite: 52] bwrap man - Linux Command Library: <https://linuxcommandlibrary.com/man/bwrap>
- [cite: 53] ByteBurst #8: Three Agents, Three Philosophies | by Yuri Trukhin: <https://medium.com/trukhinyuri/byteburst-8-three-agents-three-philosophies-1d88af1882b7>
- [cite: 54] Seatbelt Sandboxer (Grade B) - Claude Skill - Skills Directory: <https://www.skillsdirectory.com/skills/bg-szy-seatbelt-sandboxer>
- [cite: 55] PEP 723 – Inline script metadata - Python Enhancement Proposals: <https://peps.python.org/pep-0723/>
- [cite: 56] Clarify that PEP 723 inline script metadata recognition is textual: <https://discuss.python.org/t/clarify-that-pep-723-inline-script-metadata-recognition-is-textual/108089>
- [cite: 57] In Praise of PEP 723 - User Feedback - Discussions on Python.org: <https://discuss.python.org/t/in-praise-of-pep-723/84039>
- [cite: 58] Inline script metadata - Python Packaging User Guide: <https://packaging.python.org/en/latest/specifications/inline-script-metadata/>
- [cite: 59] Using Agent Skills - addyosmani - GitHub: <https://github.com/addyosmani/agent-skills/blob/main/skills/using-agent-skills/SKILL.md>
- [cite: 60] Security Policies for Code Execution — AI Agents | CoddyKit: <https://www.coddykit.com/courses/ai_agents_basic/security-policies-for-code-execution-5341492>
- [cite: 61] ast — Abstract syntax trees — Python 3.15.0 documentation: <https://docs.python.org/3/library/ast.html>

## URLs in the public share data

- <http://googleusercontent.com/immersive_entry_chip/0>
- <http://googleusercontent.com/visual_element_0>
- <http://googleusercontent.com/visual_element_1>
- <http://www.luaxe.dev/blog/2026-05-26-what-openai-s-codex-on-windows-sandbox-tells-us-about-the-state-of-process-isola/>
- <http://www.luaxe.dev/blog/2026-05-26-what-openai-s-codex-on-windows-sandbox-tells-us-about-the-state-of-process-isola/#:~:text=What%20OpenAI%27s%20Codex%2Don%2DWindows%20Sandbox%20Tells%20Us%20About%20the%20State%20of%20Process%20Isolation%20%2A%20The%20shape%20of%20the%20problem,A%20Job%20Object%20wraps%20the%20whole%20tree%20so%20that%20even%20if%20a%20child%20process%20tries%20to%20escape%20via%20CreateProcess%20%2C%20it%20inherits%20the%20same%20restrictions%20and%20counts%20against%20the%20same%20limits.>
- <http://www.luaxe.dev/blog/2026-05-26-what-openai-s-codex-on-windows-sandbox-tells-us-about-the-state-of-process-isola/`>
- <https://agent-safehouse.dev/docs/agent-investigations/codex>
- <https://agent-safehouse.dev/docs/agent-investigations/codex#:~:text=macOS%3A%20Seatbelt%20%28%20sandbox%2Dexec%20%29%20%E2%80%8B%20On%20macOS%2C%20Codex%20uses%20Apple%27s%20Seatbelt%20sandboxing%20via%20/usr/bin/sandbox%2Dexec,Sandbox%20Environment%20Variables%20%E2%80%8B%20Codex%20sets%20environment%20variables%20to%20signal%20sandbox%20state%20to%20child%20processes%3A%20rust%20pub%20const%20CODEX_SANDBOX_NETWORK_DISABLED_ENV_VAR%3A%20%26str%20%3D%20%22CODEX_SANDBOX_NETWORK_DISABLED%22%3B%20pub%20const%20CODEX_SANDBOX_ENV_VAR%3A%20%26str%20%3D%20%22CODEX_SANDBOX%22%3B%20//%20CODEX_SANDBOX%20is%20set%20to%20%22seatbelt%22%20on%20macOS.>
- <https://agentclientprotocol.com/get-started/introduction>
- <https://agentclientprotocol.com/protocol/v1/extensibility>
- <https://agentclientprotocol.com/protocol/v1/extensibility#:~:text=Extensibility%20%2A%20Object%20types%20that%20define%20a%20_meta%20field%20can%20use%20it%20to%20attach%20custom%20information%20with%20type%20%7B%20%5Bkey%3A%20string%5D%3A%20unknown%20%7D,%E2%8C%98I.>
- <https://agentclientprotocol.com/protocol/v1/extensibility`>
- <https://agentclientprotocol.com/protocol/v1/overview>
- <https://agentclientprotocol.com/protocol/v1/overview#:~:text=Overview%20%2A%20The%20Agent%20Client%20Protocol%20allows%20Agents%20and%20Clients%20to%20communicate%20by%20exposing%20methods%20that%20each%20side%20can%20call%20and%20sending%20notifications%20to%20inform%20each%20other%20of%20events,%2A%20Next%20Steps.>
- <https://agentclientprotocol.com/protocol/v1/overview`>
- <https://agentclientprotocol.com/protocol/v1/schema>
- <https://agentclientprotocol.com/protocol/v1/schema#:~:text=Protocol%20%2A%20v1Latest,Type%3A%20Object%20Properties%3A>
- <https://agentclientprotocol.com/protocol/v1/schema`>
- <https://agentclientprotocol.com/protocol/v1/transports>
- <https://agentclientprotocol.com/protocol/v1/transports#:~:text=Protocol%20%2A%20v1Latest,Agent%20Process%20Client%20Agent%20Process%20Client%20loop%20%5BMessage%20Exchange%5D%20Launch%20subprocess%20Write%20to%20stdin%20Write%20to%20stdout%20Optional%20logs%20on%20stderr%20Close%20stdin%2C%20terminate%20subprocess.>
- <https://agentclientprotocol.com/protocol/v1/transports`>
- <https://agentic-ai.readthedocs.io/en/latest/Standards/agent-client-protocol/>
- <https://agentskills.io/home>
- <https://agentskills.io/home#:~:text=On%20this%20page%20%2A%20What%20are%20Agent%20Skills%3F%20%2A%20Why%20Agent%20Skills%3F%20%2A%20How%20do%20Agent%20Skills%20work%3F%20%2A%20Where%20can%20I%20use%20Agent%20Skills%3F%20%2A%20Open%20development,Come%20join%20the%20discussion%20on%20GitHub%20or%20Discord%21>
- <https://agentskills.io/home`>
- <https://agentskills.io/specification>
- <https://agentskills.io/specification#:~:text=On%20this%20page%20%2A%20Directory%20structure,Keep%20file%20references%20one%20level%20deep%20from%20SKILL.md%20.>
- <https://agentskills.io/specification`>
- <https://alwaysfurther.mintlify.app/cli/internals/seatbelt>
- <https://alwaysfurther.mintlify.app/cli/internals/seatbelt#:~:text=Policy%20%2A%20Profiles%20%26%20Groups,The%20inner%20sandbox%20cannot%20grant%20more%20permissions%20than%20the%20outer%20sandbox%20allows.>
- <https://alwaysfurther.mintlify.app/cli/internals/seatbelt`>
- <https://arxiv.org/abs/2607.01456>
- <https://binaryverseai.com/codex-sandbox-windows-linux-wsl-ai-agent-safety/>
- <https://binaryverseai.com/codex-sandbox-windows-linux-wsl-ai-agent-safety/#:~:text=Apps%20ask%20for%20permissions,It%20helps%20control%20file%20writes%2C%20network%20access%2C%20and%20tool%20execution%20so%20the%20agent%20can%20work%20on%20code%20without%20getting%20unrestricted%20access%20to%20the%20whole%20machine.>
- <https://binaryverseai.com/codex-sandbox-windows-linux-wsl-ai-agent-safety/`>
- <https://blog.marcnuri.com/agent-client-protocol-acp-introduction>
- <https://blog.marcnuri.com/agent-client-protocol-acp-introduction#:~:text=Agent%20Client%20Protocol%20%28ACP%29%3A%20The%20LSP%20for%20AI%20Coding%20Agents%20Explained,%2A%20Bring%20Your%20Own%20Agent%20to%20Zed%20%28Zed%2C%2027%20Aug%202025%29%20%2A%20Claude%20Code%20via%20ACP%20%28Zed%2C%203%20Sep%202025%29%20%2A%20JetBrains%20%C3%97%20Zed%20interoperability%20%28Oct%202025%29%20%2A%20Bring%20your%20own%20AI%20agent%20to%20JetBrains%20IDEs%20%28Dec%202025%29%20%2A%20ACP%20Registry%20launch%20%28Zed%2C%20Jan%202026%29>
- <https://blog.marcnuri.com/agent-client-protocol-acp-introduction`>
- <https://blogs.gnome.org/alexl/2016/04/29/using-bubblewrap-in-xdg-app/>
- <https://branchly.io/en/glossary/agent-skills>
- <https://bxt.rs/blog/easy-sandboxing-on-linux-with-bubblewrap/>
- <https://bxt.rs/blog/easy-sandboxing-on-linux-with-bubblewrap/#:~:text=ALLOW_NET%3D%22%24%7BALLOW_NET%3A%2D1%7D%22%20%23%20The%20current%20folder%20that%20we%27re%20binding%20read%2Dwrite,%2A%20no%20sudo%20needed.>
- <https://cdn.jsdelivr.net/npm/chart.js@4.4.7/dist/chart.umd.min.js>
- <https://cdn.jsdelivr.net/npm/chartjs-plugin-datalabels@2.2.0/dist/chartjs-plugin-datalabels.min.js>
- <https://cdn.tailwindcss.com>
- <https://chatwhole.com/learn/python-interview-premium/14-python-ast-and-introspection/>
- <https://code.claude.com/docs/en/sandbox-environments>
- <https://code.claude.com/docs/en/sandbox-environments#:~:text=The%20%40anthropic%2Dai/sandbox%2Druntime%20package%20wraps%20an%20entire%20process%20in%20the%20..,A%20network%20proxy%20enforces%20a%20default%20allowlist%2C%20and%20a%20separate%20proxy%20holds%20your%20GitHub>
- <https://code.claude.com/docs/en/sandbox-environments`>
- <https://comis.mintlify.app/security/exec-sandbox>
- <https://daily.dev/posts/hardening-with-firejail-landlock-and-bubblewrap-kmr8wfkw4>
- <https://dev.to/uenyioha/os-level-sandboxing-kernel-isolation-for-ai-agents-3fdg>
- <https://dev.to/uenyioha/os-level-sandboxing-kernel-isolation-for-ai-agents-3fdg#:~:text=Sandboxing%20is%20the%20only%20structural%20answer,But%20what%20happens%20when%20an%20agent%20has%20legitimate%20network%20access%20and%20gets%20prompt%2Dinjected%3F%20What%20stops%20it%20from%20exfiltrating%20secrets%20through%20an%20allowed%20HTTP%20channel%3F%20What%20prevents%20it%20from%20using%20a%20legitimate%20database%20credential%20to%20DROP%20TABLE%20%3F>
- <https://dev.to/uenyioha/os-level-sandboxing-kernel-isolation-for-ai-agents-3fdg`>
- <https://developer.apple.com/forums/tags/app-sandbox>
- <https://developer.apple.com/forums/tags/app-sandbox#:~:text=App%20Sandbox,Does%20the%20program%20have%20the%20privilege%3F%20If%20a%20process%20tries%20to%20access%20an%20item%20restricted%20by%20MAC%2C%20the%20system%20may%20prompt%20the%20user%20to%20grant%20it%20access%20there%20and%20then.>
- <https://developer.apple.com/forums/tags/app-sandbox`>
- <https://developer.upsun.com/posts/tutorials/sandboxing-ai-agents-on-upsun>
- <https://developer.upsun.com/posts/tutorials/sandboxing-ai-agents-on-upsun#:~:text=On%20this%20page%20%2A%20Step%201%3A%20Strip%20environment%20variables,Fix%20this%20with%20configuration%3A>
- <https://developer.upsun.com/posts/tutorials/sandboxing-ai-agents-on-upsun`>
- <https://discuss.python.org/t/clarify-that-pep-723-inline-script-metadata-recognition-is-textual/108089>
- <https://discuss.python.org/t/clarify-that-pep-723-inline-script-metadata-recognition-is-textual/108089#:~:text=Clarify%20that%20PEP%20723%20inline%20script%20metadata%20recognition%20is%20textual%20%2D%20Packaging%20%2D%20Discussions%20on%20Python.org,Paul%20Moore%3A%20%2A%20As%20a%20result%2C%20the%20behaviour%20of%20scripts%20that%20contain%20data%20that%20looks%20like%20metadata%20within%20another%20Python%20construct%20such%20as%20a%20multi%2Dline%20string%20is%20tool%2Ddependent%20and%20should%20not%20be%20relied%20on.>
- <https://discuss.python.org/t/clarify-that-pep-723-inline-script-metadata-recognition-is-textual/108089`>
- <https://discuss.python.org/t/in-praise-of-pep-723/84039>
- <https://discuss.python.org/t/in-praise-of-pep-723/84039#:~:text=In%20Praise%20of%20PEP%20723,6%20Likes.>
- <https://discuss.python.org/t/in-praise-of-pep-723/84039`>
- <https://discuss.python.org/t/pep-722-723-decision/36763>
- <https://docs.python.org/3/library/ast.html>
- <https://docs.python.org/3/library/ast.html#:~:text=ast%20%E2%80%94%20Abstract%20syntax%20trees,parse%28%27a%20if%20b%20else%20c%27%2C%20mode%3D%27eval%27%29%2C%20indent%3D4%29%29%20Expression%28%20body%3DIfExp%28%20test%3DName%28id%3D%27b%27%29%2C%20body%3DName%28id%3D%27a%27%29%2C%20orelse%3DName%28id%3D%27c%27%29%29%29>
- <https://docs.python.org/3/library/ast.html`>
- <https://docs.rs/crate/sandbox-runtime/latest/source/README.md>
- <https://fonts.googleapis.com>
- <https://fonts.googleapis.com/css2?family=Open+Sans:wght@400;500;600;700&display=swap>
- <https://fonts.gstatic.com>
- <https://fonts.gstatic.com/s/googlesans/v58/4UaRrENHsxJlGDuGo1OIlJfC6l_24rlCK1Yo_Iq2vgCI.woff2>
- <https://github.com/addyosmani/agent-skills/blob/main/skills/using-agent-skills/SKILL.md>
- <https://github.com/addyosmani/agent-skills/blob/main/skills/using-agent-skills/SKILL.md#:~:text=Overview,Table_title%3A%20Quick%20Reference%20Table_content%3A%20%7C%20Phase%20%7C%20Skill%20%7C%20One%2DLine%20Summary%20%7C%20%7C%20%2D%2D%2D%20%7C%20%2D%2D%2D%20%7C%20%2D%2D%2D%20%7C%20%7C%20Define%20%7C%20interview%2Dme%20%7C%20Surface%20what%20the%20user%20actually%20wants%20before%20any%20plan%2C%20spec%2C%20or%20code%20exists%20%7C%20%7C%20Define%20%7C%20idea%2Drefine%20%7C%20Refine%20ideas%20through%20structured%20divergent%20and%20convergent%20thinking%20%7C%20%7C%20Define%20%7C%20spec%2Ddriven%2Ddevelopment%20%7C%20Requirements%20and%20acceptance%20criteria%20before%20code%20%7C%20%7C%20Plan%20%7C%20planning%2Dand%2Dtask%2Dbreakdown%20%7C%20Decompose%20into%20small%2C%20verifiable%20tasks%20%7C%20%7C%20Build%20%7C%20incremental%2Dimplementation%20%7C%20Thin%20vertical%20slices%2C%20test%20each%20before%20expanding%20%7C%20%7C%20Build%20%7C%20source%2Ddriven%2Ddevelopment%20%7C%20Verify%20against%20official%20docs%20before%20implementing%20%7C%20%7C%20Build%20%7C%20doubt%2Ddriven%2Ddevelopment%20%7C%20Adversarial%20fresh%2Dcontext%20review%20of%20every%20non%2Dtrivial%20decision%20%7C%20%7C%20Build%20%7C%20context%2Dengineering%20%7C%20Right%20context%20at%20the%20right%20time%20%7C%20%7C%20Build%20%7C%20frontend%2Dui%2Dengineering%20%7C%20Production%2Dquality%20UI%20with%20accessibility%20%7C>
- <https://github.com/addyosmani/agent-skills/blob/main/skills/using-agent-skills/SKILL.md`>
- <https://github.com/agentclientprotocol>
- <https://github.com/agentclientprotocol#:~:text=The%20Agent%20Client%20Protocol%20%28ACP%29%20standardizes%20communication%20between%20code%20editors%20%28interactive%20programs%20for%20viewing%20and%20editing%20source%20code%29%20and%20coding%20agents>
- <https://github.com/agentclientprotocol`>
- <https://github.com/anthropic-experimental/sandbox-runtime/releases>
- <https://github.com/anthropic-experimental/sandbox-runtime?ref=codeofchange.io>
- <https://github.com/anthropics/sandbox-runtime>
- <https://github.com/anthropics/sandbox-runtime#:~:text=GitHub%20%2D%20anthropics/sandbox%2Druntime%3A%20A%20lightweight%20sandboxing%20tool%20for%20enforcing%20filesystem%20and%20network%20restrictions%20on%20arbitrary%20processes%20at%20the%20OS%20level%2C%20without%20requiring%20a%20container,Certificate%2Dpinning%20clients%20%2D%20clients%20that%20verify%20the%20upstream%27s%20identity%20themselves%20%28custom%20CAs%2C%20SAN%20pinning%29%20and%20reject%20the%20MITM%20certificate.>
- <https://github.com/anthropics/sandbox-runtime/issues/291>
- <https://github.com/anthropics/sandbox-runtime/issues/291#:~:text=Navigation%20Menu,None%20yet.>
- <https://github.com/anthropics/sandbox-runtime`>
- <https://github.com/archie-judd/agent-sandbox.nix>
- <https://github.com/archie-judd/agent-sandbox.nix#:~:text=Declarative%20sandboxing%20for%20AI%20agents%20on%20Linux%20and%20macOS,The%20sandbox%20does%20not%20expose%20the%20superproject%20working%20tree%2C%20or%20the%20git%20directory%20of%20any%20other%20submodule.>
- <https://github.com/jarkkojs/landstrip>
- <https://github.com/jarkkojs/landstrip`>
- <https://github.com/linkedin/shiv/issues/266>
- <https://github.com/microsoft/hve-core/issues/1017>
- <https://github.com/microsoft/hve-core/issues/1017#:~:text=Acceptance%20Criteria%20%2A%20content%2Dextra.py%20scripts%20are%20validated%20against%20a%20known%2Dsafe%20allowlist%20before%20importlib%20execution,Valid%20pptx%20and%20safe%20stdlib%20imports%20pass%20through.>
- <https://github.com/microsoft/hve-core/issues/1017`>
- <https://github.com/openai/codex>
- <https://github.com/openai/codex/issues/32395>
- <https://github.com/openai/codex/issues/33356>
- <https://github.com/openai/codex/issues/33356#:~:text=What%20is%20the%20expected%20behavior%3F%20Handles/tokens/logon%2Dsession%20references%20acquired%20to%20set%20up%20the%20per%2Dcommand%20Windows%20sandbox%20%28restricted%20token%20/%20AppContainer%29%20should%20be%20released%20when%20each%20command%20finishes,Workaround%3A%20%2D%2Dsandbox%20danger%2Dfull%2Daccess%20avoids%20the%20leak%20but%20removes%20filesystem%20isolation%3B%20otherwise%20reboot%20between%20long%20runs.>
- <https://github.com/openai/codex/issues/33356`>
- <https://github.com/openai/codex`>
- <https://github.com/ossf/wg-best-practices-os-developers/issues/631>
- <https://github.com/spaceraccoon/vulnerability-spoiler-alert/issues/116>
- <https://github.com/spaceraccoon/vulnerability-spoiler-alert/issues/116#:~:text=The%20Node.js%20Permission%20Model%20%28introduced%20with%20%2D%2Dexperimental%2Dpermission%20flag%29%20did%20not%20enforce%20filesystem%20read/write%20permission%20checks%20on%20several%20fs/promises%20API>
- <https://github.com/upsun/curb>
- <https://hex.pm/packages/acpex>
- <https://hexdocs.pm/acpex/protocol_overview.html>
- <https://hexdocs.pm/acpex/protocol_overview.html#:~:text=What%20is%20ACP%3F%20The%20Agent%20Client%20Protocol%20%28ACP%29%20is%20a%20JSON%2DRPC%202.0%20based%20protocol%20that%20standardizes%20communication%20between%20code%20editors%20%28clients%29%20and%20AI%20coding%20agents,Advertised%20in%20InitializeResponse%20%3A%20%7B%20%22agentCapabilities%22%3A%20%7B%20%22sessions%22%3A%20%7B%20%22new%22%3A%20true%2C%20%22load%22%3A%20false%20%7D%2C%20%22mcp%22%3A%20%7B%20%22http%22%3A%20false%2C%20%22sse%22%3A%20false%20%7D%2C%20%22prompts%22%3A%20%7B%20%22audio%22%3A%20false%2C%20%22image%22%3A%20true%2C%20%22embeddedContext%22%3A%20true%20%7D%20%7D%20%7D>
- <https://hn.nuxt.dev/item/47301085>
- <https://hn.nuxt.dev/item/47301085#:~:text=A%20few%20notes%3A%20%2A%20I%20built%20this%20because%20I%20like%20my%20agents%20to%20be%20local,%5B%2D%5D>
- <https://humphreytheodore.com/writing/openai-codex-windows-sandbox-engineering-deep-dive>
- <https://humphreytheodore.com/writing/openai-codex-windows-sandbox-engineering-deep-dive#:~:text=%F0%9F%92%A1%20By%20the%20numbers,Windows%20Sandbox%20is%20too%20heavyweight%20for%20per%2Dexecution%20startup.>
- <https://hysenlabs.com/projects/eugene1g-agent-safehouse>
- <https://jonny-johnson.medium.com/a-deep-dive-into-codex-windows-sandbox-a2489bf4ae91>
- <https://jonny-johnson.medium.com/a-deep-dive-into-codex-windows-sandbox-a2489bf4ae91#:~:text=%2D%2D%202,How%20AccessCheck%20Works%20%E2%80%94%20Win32%20apps%20%7C%20Microsoft%20Learn.>
- <https://jonny-johnson.medium.com/a-deep-dive-into-codex-windows-sandbox-a2489bf4ae91`>
- <https://kiro.dev/docs/acp/>
- <https://kiro.dev/docs/acp/#:~:text=Kiro%20IDE%2C%20CLI%2C%20Web%2C%20and%20Mobile%20use%20it%20to%20reach%20the%20same%20unified%20agent%20harness%2C%20so%20the%20agent%20implementation%20is%20shared%20across%20every%20surface,%2A%20Return%20an%20explicit%20JSON%2DRPC%20error%20for%20unsupported%20agent%2Dto%2Dclient%20requests%20instead%20of%20leaving%20the%20agent%20waiting.>
- <https://learn.microsoft.com/en-us/agent-framework/agents/skills>
- <https://learn.microsoft.com/en-us/agent-framework/agents/skills#:~:text=Table_title%3A%20SKILL.md%20format%20Table_content%3A%20%7C%20Field%20%7C%20Required%20%7C%20Description%20%7C%20%7C%20%2D%2D%2D%20%7C%20%2D%2D%2D%20%7C%20%2D%2D%2D%20%7C%20%7C%20name%20%7C%20Yes%20%7C%20Max%2064%20characters,Code%2Ddefined%20skills%20are%20useful%20when%3A%20Skill%20content%20is%20generated%20dynamically%20%28for%20example%2C%20reading%20from%20a%20database%20or%20environment%29.>
- <https://learn.microsoft.com/en-us/agent-framework/agents/skills`>
- <https://lh3.googleusercontent.com/gg/AJWXcNcjkqD1R5jHbjQa2Xs0KBbBXA7X7m7ZFo_DWq0Y9L6AfZco-UQgVdtzO4P9MkBMq-2JX0CInK9Vz935jLxOd-nPlMkyeOB3JTNhym8HgeZd79rS_lcEE2CrkYt9wn25GYnL6hm4OyfHaJWLM-oa-AbmCDwyif4KGCxs61UHJUt43IBejL8=mp2>
- <https://lh3.googleusercontent.com/gg/AJWXcNcjkqD1R5jHbjQa2Xs0KBbBXA7X7m7ZFo_DWq0Y9L6AfZco-UQgVdtzO4P9MkBMq-2JX0CInK9Vz935jLxOd-nPlMkyeOB3JTNhym8HgeZd79rS_lcEE2CrkYt9wn25GYnL6hm4OyfHaJWLM-oa-AbmCDwyif4KGCxs61UHJUt43IBejL8=s0>
- <https://lh3.googleusercontent.com/gg/AJWXcNd_OPRuIt4rEfrgKdbJX7BB4E3X58rHHC85Xwqfqn9oD3-_0hFgE7uSasZWHi57cg7SjiQQG7VH90se-ufXxlTCqURsTHykF80L1eNipdiDvirCAzXEV9Bv3CKXwUh373mR4hFeHtMHNY45HiP19B1L9R1-3TD0aGI53oP5rTuYxcKikT-B=mp2>
- <https://lh3.googleusercontent.com/gg/AJWXcNd_OPRuIt4rEfrgKdbJX7BB4E3X58rHHC85Xwqfqn9oD3-_0hFgE7uSasZWHi57cg7SjiQQG7VH90se-ufXxlTCqURsTHykF80L1eNipdiDvirCAzXEV9Bv3CKXwUh373mR4hFeHtMHNY45HiP19B1L9R1-3TD0aGI53oP5rTuYxcKikT-B=s0>
- <https://lh3.googleusercontent.com/gg/AJWXcNdvMlPRJTxYTPom3xzRTaa01VdLf1NtGVMeze5NKTeAHk1YixNfU7EjayEfWarktA6NYyS7Wx4x_eFvf37-paBVHVs5J5iFm59gemtnMoqauGhxOY3PYzzXUjIhYHIoF8B_aKgSPihSGvTETwbSPSMWOUPvKWeBdapdu4Yxu5zjg8AmC_d7=mp2>
- <https://lh3.googleusercontent.com/gg/AJWXcNdvMlPRJTxYTPom3xzRTaa01VdLf1NtGVMeze5NKTeAHk1YixNfU7EjayEfWarktA6NYyS7Wx4x_eFvf37-paBVHVs5J5iFm59gemtnMoqauGhxOY3PYzzXUjIhYHIoF8B_aKgSPihSGvTETwbSPSMWOUPvKWeBdapdu4Yxu5zjg8AmC_d7=s0>
- <https://lh3.googleusercontent.com/gg/AJWXcNexikMAhHAnLg1LV23Ck_vigvSaxPv5jt4AhXF0UQDBvRxU_4rF6Wcxmf80JPhCP6u5IyO56jgJh-yarw7slH7hUodNobKLx1Cs8w50l-AWY-MYJbCX-3sqYklcIVsh8iGV8LX56hjYOrGsEWZbsk23KEJwfChgPsUulwD1nSm3DwL_OhQ=mp2>
- <https://lh3.googleusercontent.com/gg/AJWXcNexikMAhHAnLg1LV23Ck_vigvSaxPv5jt4AhXF0UQDBvRxU_4rF6Wcxmf80JPhCP6u5IyO56jgJh-yarw7slH7hUodNobKLx1Cs8w50l-AWY-MYJbCX-3sqYklcIVsh8iGV8LX56hjYOrGsEWZbsk23KEJwfChgPsUulwD1nSm3DwL_OhQ=s0>
- <https://linuxcommandlibrary.com/man/bwrap>
- <https://linuxcommandlibrary.com/man/bwrap#:~:text=TLDR%20%2A%20%24%20bwrap%20%2D%2Dro%2Dbind%20/%20/%20%5B/bin/bash%5D%20%2A%20%24%20bwrap%20%2D%2Ddev%2Dbind%20/dev%20/dev%20%2D%2Dproc%20/proc%20%2D%2Dro%2Dbind%20/%20/%20%2D%2Dtmpfs%20/tmp%20%5B/bin/bash%5D%20%2A%20%24%20bwrap%20%2D%2Dunshare%2Dnet%20%2D%2Dro%2Dbind%20/%20/%20%2D%2Ddev%20/dev%20%2D%2Dproc%20/proc%20%5B/bin/bash%5D%20%2A%20%24%20bwrap%20%2D%2Dunshare%2Dall%20%2D%2Ddie%2Dwith%2Dparent%20%2D%2Dro%2Dbind%20/%20/%20%2D%2Ddev%20/dev%20%2D%2Dproc%20/proc%20%5Bcommand%5D%20..,%2A%20nix%20profile%20install%20nixpkgs%23bubblewrap.>
- <https://luca-becker.me/blog/cursor-sandboxing-leaks-secrets/>
- <https://luca-becker.me/blog/cursor-sandboxing-leaks-secrets/#:~:text=You%20can%20add%20the%20path%20to%20your,npmrc%20.>
- <https://manpages.debian.org/unstable/bubblewrap/bwrap.1.en.html>
- <https://medium.com/@Koukyosyumei/how-claude-code-and-codex-sandbox-untrusted-code-ba39b493046a>
- <https://medium.com/@Koukyosyumei/how-claude-code-and-codex-sandbox-untrusted-code-ba39b493046a#:~:text=Bubblewrap%20%28%20bwrap%20%29%20..,Both%20Claude%20Code%20and%20Codex%20use%20it%20as%20their%20Linux%20filesystem%20isolator.>
- <https://medium.com/data-science-collective/skills-md-vs-agent-tools-are-we-reinventing-the-wheel-1eb0308110a2>
- <https://medium.com/trukhinyuri/byteburst-8-three-agents-three-philosophies-1d88af1882b7>
- <https://medium.com/trukhinyuri/byteburst-8-three-agents-three-philosophies-1d88af1882b7#:~:text=Execution%20goes%20through%20/usr/bin/sandbox%2Dexec%20%28hardcoded%20path%20%E2%80%94%20protection%20against%20PATH%20injection%29,macOS%3A%20Seatbelt%20SBPL%20%28deny%20default%20%E2%86%92%20selective%20allow%29>
- <https://mrinal.com/articles/agent-sandboxes/>
- <https://mrinal.com/articles/agent-sandboxes/#:~:text=%23%21/bin/bash%20%23%20sandbox.sh%20%2D%20Run%20a%20command%20in%20a%20sandboxed%20environment%20mkdir%20%2Dp%20/tmp/workspace%20%23%20Create%20the%20sandbox%20profile%20cat%20%3E%20/tmp/sandbox%2Dprofile.sb%20%3C%3C%27EOF%27%20%28version%201%29%20%28deny%20default%29%20%3B%20deny%20everything%20by%20default%20%28allow%20file%2Dread%2A%20%28subpath%20%22/usr%22%29%29%20%3B%20allow%20reading%20system%20binaries%20and%20libraries%20%28allow%20file%2Dread%2A%20%28%20..,It%27s%20an%20allowlist%2C%20not%20a%20denylist.>
- <https://nesbitt.io/2026/09/24/package-manager-sandboxing.html>
- <https://nesbitt.io/2026/09/24/package-manager-sandboxing.html#:~:text=Package%20Manager%20Sandboxing%20%2A%20Homebrew%207.0,Mandiant%20has%20since%20reported%20an%20attacker%20hijacking%20a%20coding%20assistant%20session%20and%20spreading%20Shai%2DHulud%20across%20roughly%20100%20internal%20repositories%20through%20poisoned%20package%20recommendations%3B%20an%20agent%20that%20installs%20dependencies%20on%20your%20behalf%20multiplies%20both%20the%20install%20rate%20and%20the%20blast%20radius.>
- <https://nesbitt.io/2026/09/24/package-manager-sandboxing.html`>
- <https://nevercodealone.de/de/glossare/ki-tools-2026/skill-md-format-aufbau-agent-skills-2026>
- <https://nhimg.org/glossary/nodejs-experimental-permission-model/>
- <https://nhimg.org/glossary/nodejs-experimental-permission-model/#:~:text=Guidance%20on%20Node.js%20permissions%20is%20still%20evolving%2C%20so%20practitioners%20should%20treat%20the%20model%20as%20a%20control%20that%20can%20reduce%20risk%2C%20not%20as%20a%20guarantee%20of%20isolation.>
- <https://nodejs.org/download/release/v21.7.1/docs/api/permissions.html>
- <https://nodejs.org/download/release/v21.7.1/docs/api/permissions.html#:~:text=When%20starting%20Node.js%20with%20%2D%2Dexperimental%2Dpermission%20%2C%20the%20ability%20to%20access%20the%20file%20system%20through%20the%20fs%20module%2C%20spawn%20processes%2C%20use%20node%3A>
- <https://ofox.ai/blog/codex-windows-wsl-installation/>
- <https://ofox.ai/blog/codex-windows-wsl-installation/#:~:text=Codex%20CLI%20on%20Windows%202026%3A%20Native%20vs%20WSL2%20Install%20Guide,Configure%20the%20Sandbox%20%28Important%29Routing%20Through%20OfoxAIOn%20Native%20Windows%20%28PowerShell%29Inside%20WSL2%20%28bash/zsh%29Sandbox%20Comparison%3A%20What%27s%20Actually%20DifferentThree%20Pitfalls%20That%20Bite%20Windows%20Users%20FirstWhich%20One%20Should%20You%20Actually%20Pick%3F%20Sources.>
- <https://ofox.ai/blog/codex-windows-wsl-installation/`>
- <https://packaging.python.org/en/latest/specifications/inline-script-metadata/>
- <https://packaging.python.org/en/latest/specifications/inline-script-metadata/#:~:text=Inline%20script%20metadata%20%2D%20Python%20Packaging%20User%20Guide,History.>
- <https://packaging.python.org/en/latest/specifications/inline-script-metadata/`>
- <https://peps.python.org/pep-0723/>
- <https://peps.python.org/pep-0723/#:~:text=Abstract,Non%2DWindows%20users%20may%20set%20up%20each%20Python%20script%20with%20a%20shebang%20line%20pointing%20to%20the%20desired%20Python%20executable%20or%20script%20runner.>
- <https://peps.python.org/pep-0723/`>
- <https://pi.dev/packages/@oddsjam/pi-sandbox>
- <https://pi.dev/packages/@oddsjam/pi-sandbox#:~:text=Each%20tool%20gets%20gated%20in%20its%20own%20way%3A%20%2A%20Bash%20subprocess%20%E2%80%94%20every%20bash%20tool%20call%20is%20wrapped%20via%20SandboxManager.wrapWithSandbox%28...%29%20from%20the%20upstream%20runtime,sandbox%2Druntime%20gives%20file%2Dlevel%20denyRead%20precedence%20over%20a%20directory%2Dlevel%20allowRead%20ancestor%2C%20so%20the%20agent%20can%20read%20its%20own%20extensions%20and%20skills%20but%20cannot%20exfiltrate%20the%20token%20store%20via%20cat%20~/.pi/agent/auth.json%20.>
- <https://pi.dev/packages/pi-plan-execute-auto?name=sub+agents&page=6>
- <https://pi.dev/packages/pi-plan-execute-auto?name=sub+agents&page=6#:~:text=If%20your%20own%20Claude%20Code%20configuration%20enables%20its%20native%20Bash%20sandbox%20%28for%20example%20sandbox,a%20trusted%20platform%2Dnative%20isolation%20provider%20is%20available%3A%20%2A%20Linux/WSL%3A%20root%2Downed%20bubblewrap%20plus%20usable%20unprivileged%20user%20namespaces%3B%20%2A%20macOS%3A%20Apple%27s%20system%20/usr/bin/sandbox%2Dexec%20Seatbelt%20launcher%3B>
- <https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview>
- <https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview#:~:text=%EE%81%96Copy%20page,%2A%20PDF%20%28pdf%29%3A%20Generate%20formatted%20PDF%20documents%20and%20reports.>
- <https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview`>
- <https://pypi.org/project/ducktools-scriptmetadata/>
- <https://pypi.org/project/sandbox-runtime/>
- <https://pypi.org/project/sandbox-runtime/#:~:text=sandbox%2Druntime%200.2,Details.>
- <https://qoder.com/blog/qoder-desktop-sandbox>
- <https://qoder.com/en/blog/qoder-desktop-sandbox>
- <https://repository.unikom.ac.id/45962/1/%5BMichael_Howard%2C_David_LeBlanc%2C_John_Viega%5D_24_Dea%28BookFi.org%29.pdf>
- <https://repository.unikom.ac.id/45962/1/%5BMichael_Howard%2C_David_LeBlanc%2C_John_Viega%5D_24_Dea%28BookFi.org%29.pdf#:~:text=%E2%96%A1%20Create%20a%20restricted%20primary%20token%20%28such%20as%20by%20using%20CreateRestrictedToken%29%20..,%E2%96%A1%20Create%20a%20job%20object%20%28CreateJobObject%29%20and%20place%20the%20process%20in%20that%20job.%20%7B%22isScientific%22%3Atrue%2C%22citationCount%22%3A0%2C%22authors%22%3A%5B%5D%2C%22doi%22%3A%22%22%2C%22issuedYear%22%3A0%2C%22publisher%22%3A%22%22%2C%22containerTitle%22%3A%22%22%2C%22title%22%3A%22%22%2C%22page%22%3A%22%22%2C%22volume%22%3A%22%22%2C%22abstract%22%3A%22%22%7D>
- <https://research-tool.internal/schemas/tool-manifest-v1.json>
- <https://reverse.put.as/wp-content/uploads/2011/09/Apple-Sandbox-Guide-v1.0.pdf>
- <https://reverse.put.as/wp-content/uploads/2011/09/Apple-Sandbox-Guide-v1.0.pdf#:~:text=3%20%E2%80%93%20How%20can%20it%20be%20used%20or%20implemented%3F%20There%20are%20two%20alternatives%20to%20use%20this%20feature%20%28one%20is%20just%20a%20frontend%20for%20the%20other%29,chmod%3A%20Unable%20to%20change%20file%20mode%20on%20/tmp/test%3A%20Operation%20not%20permitted.>
- <https://reverse.put.as/wp-content/uploads/2011/09/Apple-Sandbox-Guide-v1.0.pdf`>
- <https://robert-scheibe.de/tut_cursor_sandbox.html>
- <https://rywalker.com/research/anthropic-sandbox-runtime>
- <https://safeguard.sh/resources/blog/nodejs-permission-model>
- <https://sloonz.github.io/posts/sandboxing-1/>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=http%3A%2F%2Fwww.luaxe.dev%2Fblog%2F2026-05-26-what-openai-s-codex-on-windows-sandbox-tells-us-about-the-state-of-process-isola%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fagent-safehouse.dev%2Fdocs%2Fagent-investigations%2Fcodex>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fagentclientprotocol.com%2Fprotocol%2Fv1%2Fextensibility>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fagentclientprotocol.com%2Fprotocol%2Fv1%2Foverview>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fagentclientprotocol.com%2Fprotocol%2Fv1%2Fschema>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fagentclientprotocol.com%2Fprotocol%2Fv1%2Ftransports>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fagentskills.io%2Fhome>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fagentskills.io%2Fspecification>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Falwaysfurther.mintlify.app%2Fcli%2Finternals%2Fseatbelt>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fbinaryverseai.com%2Fcodex-sandbox-windows-linux-wsl-ai-agent-safety%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fblog.marcnuri.com%2Fagent-client-protocol-acp-introduction>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fbxt.rs%2Fblog%2Feasy-sandboxing-on-linux-with-bubblewrap%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fcode.claude.com%2Fdocs%2Fen%2Fsandbox-environments>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdev.to%2Fuenyioha%2Fos-level-sandboxing-kernel-isolation-for-ai-agents-3fdg>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdeveloper.apple.com%2Fforums%2Ftags%2Fapp-sandbox>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdeveloper.upsun.com%2Fposts%2Ftutorials%2Fsandboxing-ai-agents-on-upsun>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdiscuss.python.org%2Ft%2Fclarify-that-pep-723-inline-script-metadata-recognition-is-textual%2F108089>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdiscuss.python.org%2Ft%2Fin-praise-of-pep-723%2F84039>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdocs.python.org%2F3%2Flibrary%2Fast.html>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Faddyosmani%2Fagent-skills%2Fblob%2Fmain%2Fskills%2Fusing-agent-skills%2FSKILL.md>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fagentclientprotocol>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fanthropics%2Fsandbox-runtime>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fanthropics%2Fsandbox-runtime%2Fissues%2F291>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Farchie-judd%2Fagent-sandbox.nix>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fmicrosoft%2Fhve-core%2Fissues%2F1017>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fopenai%2Fcodex%2Fissues%2F33356>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fspaceraccoon%2Fvulnerability-spoiler-alert%2Fissues%2F116>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fhexdocs.pm%2Facpex%2Fprotocol_overview.html>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fhn.nuxt.dev%2Fitem%2F47301085>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fhumphreytheodore.com%2Fwriting%2Fopenai-codex-windows-sandbox-engineering-deep-dive>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fjonny-johnson.medium.com%2Fa-deep-dive-into-codex-windows-sandbox-a2489bf4ae91>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fkiro.dev%2Fdocs%2Facp%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Flearn.microsoft.com%2Fen-us%2Fagent-framework%2Fagents%2Fskills>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Flinuxcommandlibrary.com%2Fman%2Fbwrap>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fluca-becker.me%2Fblog%2Fcursor-sandboxing-leaks-secrets%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fmedium.com%2F%40Koukyosyumei%2Fhow-claude-code-and-codex-sandbox-untrusted-code-ba39b493046a>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fmedium.com%2Ftrukhinyuri%2Fbyteburst-8-three-agents-three-philosophies-1d88af1882b7>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fmrinal.com%2Farticles%2Fagent-sandboxes%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fnesbitt.io%2F2026%2F09%2F24%2Fpackage-manager-sandboxing.html>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fnhimg.org%2Fglossary%2Fnodejs-experimental-permission-model%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fnodejs.org%2Fdownload%2Frelease%2Fv21.7.1%2Fdocs%2Fapi%2Fpermissions.html>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fofox.ai%2Fblog%2Fcodex-windows-wsl-installation%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fpackaging.python.org%2Fen%2Flatest%2Fspecifications%2Finline-script-metadata%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fpeps.python.org%2Fpep-0723%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fpi.dev%2Fpackages%2F%40oddsjam%2Fpi-sandbox>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fpi.dev%2Fpackages%2Fpi-plan-execute-auto%3Fname%3Dsub%2Bagents%26page%3D6>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fplatform.claude.com%2Fdocs%2Fen%2Fagents-and-tools%2Fagent-skills%2Foverview>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fpypi.org%2Fproject%2Fsandbox-runtime%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Frepository.unikom.ac.id%2F45962%2F1%2F%255BMichael_Howard%252C_David_LeBlanc%252C_John_Viega%255D_24_Dea%2528BookFi.org%2529.pdf>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Freverse.put.as%2Fwp-content%2Fuploads%2F2011%2F09%2FApple-Sandbox-Guide-v1.0.pdf>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fthecomputersciencebook.com%2Fposts%2Fclaude-code-os-in-miniature%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwal.sh%2Fresearch%2Fagent-sandbox-practical-configs>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwiki.archlinux.org%2Ftitle%2FBubblewrap>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.alekseialeinikov.com%2Fen%2Fblog%2Ftopics%2Fai%2Fagent-skills-explained-skill-md-vs-mcp>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.buildthisnow.com%2Fblog%2Fguide%2Fsetup%2Fsandboxing-guide>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.coddykit.com%2Fcourses%2Fai_agents_basic%2Fsecurity-policies-for-code-execution-5341492>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.nodejs-security.com%2Flearn%2Fnodejs-runtime-security%2Fnodejs-permissions-model>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.npmjs.com%2Fpackage%2F%40carderne%2Fsandbox-runtime>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.reddit.com%2Fr%2FOpenAI%2Fcomments%2F1v3t8cj%2Fcodex_on_windows_falls_back_to_the_unelevated%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.skillsdirectory.com%2Fskills%2Fbg-szy-seatbelt-sandboxer>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fyeet.cx%2Ftopical-takes%2Fbest-ai-agent-tools-devops>
- <https://t0.gstatic.com/faviconV2?url=https://agentic-ai.readthedocs.io/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://blog.marcnuri.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://dev.to/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://developer.apple.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://docs.rs/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://hex.pm/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://hexdocs.pm/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://jonny-johnson.medium.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://luca-becker.me/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://manpages.debian.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://medium.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://nesbitt.io/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://nevercodealone.de/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://platform.claude.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://wiki.archlinux.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://www.buildthisnow.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://www.newosxbook.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://www.npmjs.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://www.philschmid.de/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=http://www.luaxe.dev/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://alwaysfurther.mintlify.app/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://arxiv.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://branchly.io/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://bxt.rs/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://github.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://humphreytheodore.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://mrinal.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://nodejs.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://ofox.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://pi.dev/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://pypi.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://repository.unikom.ac.id/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://safeguard.sh/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://www.coddykit.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://www.contextstudios.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://www.skillsdirectory.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://zed.dev/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://agentclientprotocol.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://blogs.gnome.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://hn.nuxt.dev/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://packaging.python.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://wal.sh/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://waylonwalker.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://www.alekseialeinikov.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://www.nodejs-security.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://www.reddit.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://yeet.cx/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://agent-safehouse.dev/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://agentskills.io/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://binaryverseai.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://chatwhole.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://code.claude.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://comis.mintlify.app/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://daily.dev/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://developer.upsun.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://discuss.python.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://docs.python.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://hysenlabs.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://kiro.dev/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://learn.microsoft.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://linuxcommandlibrary.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://nhimg.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://peps.python.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://qoder.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://reverse.put.as/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://robert-scheibe.de/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://rywalker.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://sloonz.github.io/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://thecomputersciencebook.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://twosixtech.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://www.lukemiloszewski.xyz/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://thecomputersciencebook.com/posts/claude-code-os-in-miniature/>
- <https://thecomputersciencebook.com/posts/claude-code-os-in-miniature/#:~:text=sandbox%2Dadapter,The%20harness%20decides%20%E2%80%9Cshould%20this%20command%20run%20at%20all%3F%E2%80%9D%20The%20sandbox%20decides%2C%20syscall%20by%20syscall%2C%20%E2%80%9Cis%20this%20specific%20operation%20allowed%3F%E2%80%9D%20Even%20if%20the%20harness%20has%20approved%20the%20malicious%20git%20fetch%20we%20saw%20before%2C%20the%20sandbox%20can%20still%20refuse%20the%20fetch%27s%20attempt%20to%20write%20outside%20the%20repo.>
- <https://twosixtech.com/blog/hijacking-the-ast-to-safely-handle-untrusted-python/>
- <https://wal.sh/research/agent-sandbox-practical-configs>
- <https://wal.sh/research/agent-sandbox-practical-configs#:~:text=4,The%20sandbox%2Druntime%20package%20%28below%29%20handles%20this%20automatically.>
- <https://waylonwalker.com/thoughts-460/>
- <https://wiki.archlinux.org/title/Bubblewrap>
- <https://wiki.archlinux.org/title/Bubblewrap#:~:text=Warning%20Bubblewrap%20is%20a%20tool%20which%20provides%20sandboxing%20technologies%20like%20namespaces%20and%20seccomp%20filter,Example%20code%20that%20demonstrates%20how%20to%20use%20zypak%20with%20Chromium/Electron%20can%20be%20found%20at%20%5B1%5D.>
- <https://wiki.archlinux.org/title/Bubblewrap`>
- <https://www.alekseialeinikov.com/en/blog/topics/ai/agent-skills-explained-skill-md-vs-mcp>
- <https://www.alekseialeinikov.com/en/blog/topics/ai/agent-skills-explained-skill-md-vs-mcp#:~:text=%2A%20An%20Agent%20Skill%20is%20a%20folder%20with%20a%20SKILL.md%20file%3A%20YAML%20frontmatter%20with%20a%20name%20and%20a%20description%2C%20then%20Markdown%20instructions%2C%20plus%20optional%20scripts%2C%20references%20and%20assets,%2A%20Context%20the%20skill%20would%20pull%20from%20the%20internet%20at%20runtime.>
- <https://www.alekseialeinikov.com/en/blog/topics/ai/agent-skills-explained-skill-md-vs-mcp`>
- <https://www.buildthisnow.com/blog/guide/setup/sandboxing-guide>
- <https://www.buildthisnow.com/blog/guide/setup/sandboxing-guide#:~:text=It%20pushes%20filesystem%20and%20network%20limits%20down%20to%20the%20kernel%2C%20so%20the%20rules%20no%20longer%20depend%20on%20trust%20or%20on%20how%20a%20prompt%20is%20phrased,Trim%20what%20you%20don%27t%20need%20by%20pulling%20stale%20domains%20back%20out.>
- <https://www.coddykit.com/courses/ai_agents_basic/security-policies-for-code-execution-5341492>
- <https://www.coddykit.com/courses/ai_agents_basic/security-policies-for-code-execution-5341492#:~:text=..,When%20a%20policy%20violation%20is%20detected%20%28blocked%20import%2C%20dangerous>
- <https://www.contextstudios.ai/blog/openai-codex-enterprise-free-trial-windows-sandbox>
- <https://www.lukemiloszewski.xyz/pep-723--inline-script-metadata-with-uv/>
- <https://www.newosxbook.com/MOXiI.pdf>
- <https://www.nodejs-security.com/learn/nodejs-runtime-security/nodejs-permissions-model>
- <https://www.nodejs-security.com/learn/nodejs-runtime-security/nodejs-permissions-model#:~:text=%2A%20Home,Prevent%20Prototype%20Manipulation.>
- <https://www.nodejs-security.com/learn/nodejs-runtime-security/nodejs-permissions-model`>
- <https://www.npmjs.com/package/@carderne/sandbox-runtime>
- <https://www.npmjs.com/package/@carderne/sandbox-runtime#:~:text=Beta%20Research%20Preview,%2A%20Custom%20filtering%20logic%3A%20Implement%20complex%20rules%20beyond%20simple%20domain%20allowlists.>
- <https://www.philschmid.de/acp-overview>
- <https://www.reddit.com/r/OpenAI/comments/1v3t8cj/codex_on_windows_falls_back_to_the_unelevated/>
- <https://www.reddit.com/r/OpenAI/comments/1v3t8cj/codex_on_windows_falls_back_to_the_unelevated/#:~:text=Environment%20%2A%20Windows%20build%3A%2022631,r/OpenaiCodex.>
- <https://www.reddit.com/r/OpenAI/comments/1v3t8cj/codex_on_windows_falls_back_to_the_unelevated/`>
- <https://www.reddit.com/r/Python/comments/1ey9c80/tools_that_implement_pep_723_inline_script/>
- <https://www.skillsdirectory.com/skills/bg-szy-seatbelt-sandboxer>
- <https://www.skillsdirectory.com/skills/bg-szy-seatbelt-sandboxer#:~:text=..,%60%60%60scheme%20%28version%201%29%20%28deny%20default%29%20%3B%3B%20Essential%20for%20any%20process%20%28allow%20process%2Dexec%2A%29%20%28allow%20process%2Dfork%29>
- <https://yeet.cx/topical-takes/best-ai-agent-tools-devops>
- <https://yeet.cx/topical-takes/best-ai-agent-tools-devops#:~:text=Which%20AI%20agent%20confinement%20tools%20run%20without%20root%3A%20Landlock%20or%20bubblewrap%3F%20Landlock%20and%20bubblewrap%2C%20and%20that%20is%20most%20of%20why%20they%20are%20the%20default%20answer%20for%20a%20developer%20box,Both%20of%20these%20isolate%20a%20workload%20rather%20than%20scoping%20a%20trusted%20process.>
- <https://yeet.cx/topical-takes/best-ai-agent-tools-devops`>
- <https://zed.dev/acp>
