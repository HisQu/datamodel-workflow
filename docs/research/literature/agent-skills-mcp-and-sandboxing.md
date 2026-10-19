# Agent Skills, MCP and tool sandboxing: literature audit

Checked on **2026-10-19**, starting at 10:38:21 UTC / 12:38:27 Europe/Berlin (UTC+02:00). The assigned report is [Skills and tool sandboxing](../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md). Its own heading says 19 October 2026. Its directory and several DMW design records say 2026-10-20. Those labels are repository evidence, not proof that tomorrow's events occurred. No claim here was verified on October 20.

Scope: all substantive named source families in that report, plus official MCP SDKs, exact protocol revisions and boundary checks needed for comparison. The report was read in full. Its original citation markers contain no recoverable URLs. The entries below independently resolve the named documents; they do not reconstruct the original browser session. No original report or component specification was changed. No code or sandbox was executed.

## Source evidence and claim checks

### Reading and counting rules

Each LIT entry is one source or an explicit cluster of closely related official pages. Every linked external page below was opened. Redirects and retrieval failures are recorded. Corporate or project authors are used where documents have no individual byline. An undated page is a living document retrieved on 2026-10-19, not a publication from 2026 by inference. Repository branches are moving references unless an exact version is stated. No DOI exists for these documentation sources in the inspected metadata.

**Identity verified** means the publisher, document and working evidence URL were found. **Support verdict** assesses the associated claim bundle, including its limits. Individual C-SKILL claims have one mutually exclusive verdict: **yes**, **partly**, **no**, or **not verifiable**. “Yes” establishes documented behavior, not successful DMW implementation. Supplemental checks are identified explicitly. Proposed designs and predicted benefits are separated from source findings.

### LIT-060 · Agent Skills format and progressive disclosure

**Citation:** Agent Skills maintainers. *Specification* and *Agent Skills Overview*. Agent Skills, undated living documentation; retrieved 2026-10-19. No numbered format release is shown. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

**Opened evidence:** [Specification](https://agentskills.io/specification); [Overview](https://agentskills.io/home). The old `/what-are-skills` URL redirects to `/home`.

**Summary:** A skill is a directory containing `SKILL.md`, with YAML frontmatter and Markdown instructions. `name` and `description` are required. Optional fields include `license`, `compatibility`, string-valued `metadata`, and experimental `allowed-tools`. The specification describes staged loading of metadata, instructions and supporting files. It defines a portable content format, not an OS execution boundary. The report's recommendation to keep security policy outside natural-language instructions is an architectural inference from this distinction. [Specification](https://agentskills.io/specification)

- **C-SKILL-001 — yes:** The report's required fields, optional resource directories, lowercase naming restrictions and relative-file conventions match the specification. Names must also match the parent directory and cannot contain consecutive hyphens.
- **C-SKILL-002 — yes:** Metadata first, instructions on activation and resources on demand are documented. This does not promise a particular DMW download policy or maximum library size.

### LIT-061 · Claude Code skill loading

**Citation:** Anthropic. *Extend Claude with skills*. Claude Code Docs, undated living documentation; retrieved 2026-10-19. Version-specific behavior appears inline, but the page is not a frozen release. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

**Opened evidence:** [Claude Code skills](https://code.claude.com/docs/en/skills).

**Summary:** Claude Code documents personal and repository skill directories, description-based activation, optional host-specific frontmatter and supporting files. It substitutes `CLAUDE_SKILL_DIR` in skill text and applicable tool rules. These are client conventions. They support generating a Claude-specific view from a portable artifact, but do not establish that such a view enforces DMW execution policy. Discovery scope, updates and duplicate names have additional client-specific rules. [Claude Code skills](https://code.claude.com/docs/en/skills)

- **C-SKILL-003 — yes:** `~/.claude/skills/<name>/SKILL.md` and `.claude/skills/` are documented locations, with skills selected using descriptions.
- **C-SKILL-004 — yes:** `CLAUDE_SKILL_DIR` is documented. Keeping that substitution out of the portable core is the report's interoperability advice, not a standard requirement.

### LIT-062 · Anthropic Agent Skills execution model

**Citation:** Anthropic. *Agent Skills*. Claude Platform Docs, undated living documentation; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

**Opened evidence:** [Agent Skills overview](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview).

**Summary:** The page describes filesystem-based progressive disclosure. Claude reads instruction and reference files and can execute bundled scripts through its execution environment, receiving their output without loading all source into context. The hosted API implementation uses its code-execution container. That environment's documented restrictions cannot be transferred to arbitrary local Claude Code or DMW processes. [Agent Skills overview](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview)

- **C-SKILL-005 — yes:** The report correctly says scripts need not be copied in full into model context before execution.
- **C-SKILL-006 — yes:** Supplemental boundary check: the API skills container is documented as having no network access or runtime package installation. This is a property of that platform, not of the Agent Skills format.

### LIT-063 · Codex discovery, budget and metadata

**Citation:** OpenAI. *Build skills*. ChatGPT Learn / official OpenAI documentation, undated living documentation; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

**Opened evidence:** [Build skills](https://learn.chatgpt.com/docs/build-skills). `https://developers.openai.com/codex/skills` redirects there.

**Summary:** The official page confirms progressive disclosure, Codex's initial skill-list budget, repository/user/admin discovery paths, symlink support, explicit and implicit invocation, and optional `agents/openai.yaml` metadata. The budget applies to the initial list, not to the full instructions after selection. All are current host behaviors, so DMW should record or configure them rather than treating them as timeless model facts. [Build skills](https://learn.chatgpt.com/docs/build-skills)

- **C-SKILL-007 — yes:** The reported default is at most 2% of the model context window, or 8,000 characters when unknown. The page also describes shortening descriptions and possibly omitting skills.
- **C-SKILL-008 — yes:** `.agents/skills` discovery from the working directory to repository root, `$HOME/.agents/skills`, `/etc/codex/skills`, symlinks, `/skills` and `$` invocation are documented.
- **C-SKILL-009 — yes:** `agents/openai.yaml` can carry UI metadata, invocation policy and MCP tool dependencies. Deriving it from DMW data remains a product choice.

### LIT-064 · VS Code / Copilot compatibility

**Citation:** Microsoft. *Use Agent Skills in VS Code*. Visual Studio Code documentation, undated living documentation; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

**Opened evidence:** [VS Code Agent Skills](https://code.visualstudio.com/docs/agent-customization/agent-skills). The older `/docs/copilot/customization/agent-skills` URL redirects here.

**Summary:** VS Code supports repository skills in `.github/skills/`, `.claude/skills/` and `.agents/skills/`. It describes progressive loading and distinguishes discovery from guaranteed invocation. This supports a portable renderer with configured client locations. It does not justify assuming that every Copilot product, version or session loads identical folders. [VS Code Agent Skills](https://code.visualstudio.com/docs/agent-customization/agent-skills)

- **C-SKILL-010 — yes:** The report's `.github/skills` and `.claude/skills` compatibility claims are supported. The current documentation also lists `.agents/skills`.

### LIT-065 · Exact MCP 2026-07-28 revision

**Citation:** Model Context Protocol maintainers. *Specification*, revision **2026-07-28**; *Versioning*. Model Context Protocol, 2026 revision plus living version guide; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

**Opened evidence:** [Exact specification](https://modelcontextprotocol.io/specification/2026-07-28); [Versioning](https://modelcontextprotocol.io/docs/2026-07-28/learn/versioning). The old `/specification/versioning` URL redirects to the latter.

**Summary:** The exact dated revision exists. The versioning guide explicitly identifies 2026-07-28 as current. Version labels record the last backward-incompatible change; compatible edits may continue under the same label. The revision uses self-contained requests and per-request metadata. Its existence does not mean DMW's older endpoint already implements it. [Specification](https://modelcontextprotocol.io/specification/2026-07-28), [Versioning](https://modelcontextprotocol.io/docs/2026-07-28/learn/versioning)

- **C-SKILL-011 — yes:** The report's claimed MCP revision **2026-07-28** is real and current in the opened official guide. It is not a suspected invented date.
- **C-SKILL-012 — yes:** Supplemental compatibility check: modern clients can use `server/discover`; protocol version and client capabilities travel per request. Earlier handshake-based revisions require a separate compatibility path.

### LIT-066 · MCP tool schemas, results and controls

**Citation:** Model Context Protocol maintainers. *Tools*. MCP specification revisions **2026-07-28** and **2025-11-25**. Model Context Protocol, 2026 and 2025; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

**Opened evidence:** [2026-07-28 tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools); [2025-11-25 tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools).

**Summary:** Both revisions define schema-based inputs and optional output schemas. The newer text permits any JSON value as structured content; the older text requires an object. Both require conforming structured results when an output schema exists and recommend client validation. Tool annotations are untrusted unless their server is trusted. The specification assigns concrete obligations to servers and recommendations to clients; it does not supply a sandbox implementation. [2026 tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools), [2025 tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)

- **C-SKILL-013 — yes:** The report correctly identifies `inputSchema`, optional `outputSchema`, `structuredContent`, and the 2020-12 default.
- **C-SKILL-014 — yes:** Non-object structured results are allowed in the cited 2026 revision. Object envelopes are a sensible compatibility choice for DMW's documented 2025 endpoint.
- **C-SKILL-015 — yes:** Server input validation, access control, rate limiting and output sanitization are MUSTs. Sensitive-operation confirmation, result validation, timeouts and audit logging are client SHOULDs.

### LIT-067 · MCP transport, authorization and schema security cluster

**Citation:** Model Context Protocol maintainers. *Overview* (base protocol), *Transports: Overview* and *Security Best Practices*. MCP revision 2026-07-28 and its security tutorial, 2026; retrieved 2026-10-19. **Identity verified: yes. Support verdict: partly. Checked: 2026-10-19.**

**Opened evidence:** [Base protocol](https://modelcontextprotocol.io/specification/2026-07-28/basic); [Transports](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports); [Security Best Practices](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/security_best_practices).

**Summary:** The protocol distinguishes transport framing from authorization and execution. Its schema rules prohibit automatic network dereferencing of `$ref` by default and advise validation budgets. Security guidance addresses token audience, confused-deputy risks, redirects and DNS rebinding. These support broker validation but do not prove that keeping credentials outside a tool prevents unauthorized requests or data disclosure through the broker. [Base protocol](https://modelcontextprotocol.io/specification/2026-07-28/basic), [Security guidance](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/security_best_practices)

- **C-SKILL-016 — yes:** The report's redirect revalidation and separate credentials are consistent with official security guidance. The same destination policy should cover resolved addresses, not just host strings.
- **C-SKILL-017 — partly:** The assertion that a prompt-injected tool remains confined to its declared broker operation requires a correctly enforced operation, input, destination, data and budget policy. Protocol compliance alone does not establish it.
- **C-SKILL-018 — yes:** Supplemental check: unresolved external schema references must not silently become permissive validation; remote `$ref` fetching is disabled by default.

### LIT-068 · JSON Schema Draft 2020-12

**Citation:** Austin Wright (editor), Henry Andrews (editor), Ben Hutton (editor), and Greg Dennis. *JSON Schema: A Media Type for Describing JSON Documents*, `draft-bhutton-json-schema-01`, **16 June 2022**, intended status Informational, Internet-Draft. JSON Schema / IETF draft publication. Cluster includes the JSON Schema specification index and Draft 2020-12 release page. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

**Opened evidence:** [Core document](https://json-schema.org/draft/2020-12/json-schema-core); [Draft metadata](https://json-schema.org/draft/2020-12); [Current-version index](https://json-schema.org/specification).

**Summary:** The release name is 2020-12, while the opened editorial publication is dated June 2022. The official index still calls 2020-12 current. JSON Schema describes data structure and validation, with separate Core and Validation documents. It is not an IETF Standards Track RFC and does not enforce file or process capabilities. Generating DMW types, forms and validators from one schema is a proposed implementation strategy. [Core](https://json-schema.org/draft/2020-12/json-schema-core), [Index](https://json-schema.org/specification)

- **C-SKILL-019 — yes:** The report's current-dialect claim is supported. The MCP default comes from MCP's own rules, not from JSON Schema imposing itself on every protocol.

### LIT-069 · Official MCP TypeScript SDK

**Citation:** Model Context Protocol TypeScript SDK contributors. *MCP TypeScript SDK*. Official GitHub repository and SDK documentation, **v2 stable line** and **v1 maintenance line**, living documentation retrieved 2026-10-19. The repository states v2 release date 2026-07-27. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19. Supplemental source.**

**Opened evidence:** [Official repository](https://github.com/modelcontextprotocol/typescript-sdk); [v2 docs](https://ts.sdk.modelcontextprotocol.io/v2/); [v1 docs](https://ts.sdk.modelcontextprotocol.io/).

**Summary:** The official repository identifies v2 as the stable implementation of MCP 2026-07-28, with separate client and server packages. The v1 documentation identifies its supported specification as up to 2025-11-25 and says the newer revision will not be added to v1. SDK identity therefore needs both package version and protocol target. Neither SDK is a code sandbox. [Repository](https://github.com/modelcontextprotocol/typescript-sdk), [v1 docs](https://ts.sdk.modelcontextprotocol.io/)

- **C-SKILL-020 — yes:** Supplemental check: choosing an “official MCP SDK” without choosing its major version is insufficient for DMW interoperability. No exact latest patch release was claimed or verified here.

### LIT-070 · Official MCP Python SDK

**Citation:** Model Context Protocol Python SDK contributors. *MCP Python SDK* and *Protocol versions*. Official repository and documentation, **v2 stable line**, undated living documentation retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19. Supplemental source.**

**Opened evidence:** [Repository](https://github.com/modelcontextprotocol/python-sdk); [SDK documentation](https://py.sdk.modelcontextprotocol.io/); [Protocol modes](https://py.sdk.modelcontextprotocol.io/protocol-versions/).

**Summary:** The documentation identifies v2 as stable, with Python 3.11+ requirements. Its client can probe modern `server/discover` and fall back to the legacy initialize handshake. Explicit legacy and modern modes differ. A pinned modern mode does not itself discover server identity. These are useful interoperability test paths, not evidence that DMW must replace its hand-written endpoint. [SDK](https://py.sdk.modelcontextprotocol.io/), [Protocol modes](https://py.sdk.modelcontextprotocol.io/protocol-versions/)

- **C-SKILL-021 — yes:** Supplemental check: the official Python SDK distinguishes modern MCP 2026-07-28 from handshake-era 2025-11-25 behavior. Exact SDK patch compatibility with DMW remains untested.

### LIT-071 · Deno permissions and untrusted code

**Citation:** Deno authors. *Security and permissions*. Deno Docs, living documentation, displayed update **17 June 2026**; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

**Opened evidence:** [Security and permissions](https://docs.deno.com/runtime/fundamentals/security/).

**Summary:** Deno documents restricted I/O, shared thread privileges, dangerous native/subprocess grants and a static-import exception. It recommends multiple defenses for untrusted code. This supports evaluation, not declaring Deno the best DMW runtime. [Deno security](https://docs.deno.com/runtime/fundamentals/security/)

- **C-SKILL-022 — yes:** Default denial, scoped permissions, and dangerous `allow-run`/`allow-ffi` grants are documented.
- **C-SKILL-023 — yes:** Static imports bypass ordinary I/O permission checks; dependencies must be controlled separately.

### LIT-072 · Deno permission broker protocol

**Citation:** Deno authors. *Permission broker* section and `permission-broker-request.v1.json` / `permission-broker-response.v1.json`. Deno Docs and official Deno repository, broker schema **v1**, moving `main`; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

**Opened evidence:** [Broker documentation](https://docs.deno.com/runtime/fundamentals/security/#permission-broker); [Request schema](https://github.com/denoland/deno/blob/main/cli/schemas/permission-broker-request.v1.json); [Response schema](https://github.com/denoland/deno/blob/main/cli/schemas/permission-broker-response.v1.json).

**Summary:** Broker mode delegates permission decisions over Unix sockets or Windows named pipes and terminates on protocol failure. CLI allow/deny flags are ignored. The broker owns the policy; flags supply no independent deny layer. [Broker documentation](https://docs.deno.com/runtime/fundamentals/security/#permission-broker)

- **C-SKILL-024 — yes:** The report's broker transport and fail-closed claims are supported. Its proposed Node integration is untested.
- **C-SKILL-025 — yes:** Supplemental correction: `DENO_PERMISSION_BROKER_PATH` replaces CLI permission decisions; it does not merely supplement them.

### LIT-073 · Deno dependency and execution controls

**Citation:** Deno authors. *deno run*. Deno CLI reference, undated living documentation retrieved 2026-10-19; no exact runtime release pinned. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

**Opened evidence:** [deno run reference](https://docs.deno.com/runtime/reference/cli/run/).

**Summary:** The CLI reference documents cached-only dependency loading and frozen-lockfile checking as separate controls. They support the report's build-first, run-offline recommendation. They do not attest that a reviewed dependency closure is safe, or constrain arbitrary native code after FFI or subprocess authority is granted. [deno run](https://docs.deno.com/runtime/reference/cli/run/)

- **C-SKILL-026 — yes:** Cached-only execution and refusing an out-of-date lockfile are documented controls. DMW still needs a platform-specific, reviewed runtime and dependency closure; “frozen” alone does not mean all network access is disabled.

### LIT-074 · Current Node permission model

**Citation:** Node.js contributors / OpenJS Foundation. *Permissions*. Node.js **v26.12.0** documentation as served by `/api/permissions.html`; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

**Opened evidence:** [Node permissions](https://nodejs.org/api/permissions.html).

**Summary:** Node expressly excludes malicious code from the Permission Model's security guarantees. The opened version includes network restrictions and warns about pre-initialization reads, file descriptors, symlinks and same-user process interactions. Restricting APIs reduces accidental access but does not make generated code safe. Version-specific grants and bypasses must be checked against the shipped runtime. [Node permissions](https://nodejs.org/api/permissions.html)

- **C-SKILL-027 — yes:** The report correctly rejects Node Permissions as the sole boundary against hostile tools.
- **C-SKILL-028 — yes:** Current network permissions and documented exceptions are real. This does not make the same features available in Node 24.0.0; see LIT-085.

### LIT-075 · Wasmtime security

**Citation:** Bytecode Alliance / Wasmtime contributors. *Security*. Wasmtime documentation, undated living documentation; retrieved 2026-10-19. No exact Wasmtime release is pinned by the report. **Identity verified: yes. Support verdict: partly. Checked: 2026-10-19.**

**Opened evidence:** [Wasmtime security](https://docs.wasmtime.dev/security.html).

**Summary:** Wasmtime documents sandboxed execution of untrusted code, bounds-checked linear memory, explicit host imports and capability-based WASI filesystem access. It also discusses implementation mitigations and unsafe terminal effects. These mechanisms substantiate a useful isolation option. They do not establish a universal assurance ranking or measured DMW cold-start cost. Host functions remain responsible for the authority they expose. [Wasmtime security](https://docs.wasmtime.dev/security.html)

- **C-SKILL-029 — yes:** The report's memory, explicit-import and WASI filesystem claims are supported.
- **C-SKILL-030 — partly:** Calling Wasmtime the strongest cross-platform choice is a design judgment. The security page establishes mechanisms, not superiority over all listed options.
- **C-SKILL-031 — yes:** Untrusted terminal control sequences are a documented risk. Output handling remains necessary despite runtime isolation.

### LIT-076 · WASI identity and interface boundary

**Citation:** WebAssembly Community Group / WASI Subgroup contributors. *WebAssembly System Interface*. Official WASI repository, undated living repository; retrieved 2026-10-19. No single WASI interface version is selected in the report. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19. Supplemental source.**

**Opened evidence:** [Official WASI repository](https://github.com/WebAssembly/WASI).

**Summary:** WASI is the WebAssembly System Interface, with individual APIs developed through separate proposals. It is an interface family, not a synonym for Wasmtime, browser WebAssembly or Pyodide. A runtime comparison must specify the actual interface version and host imports. The report's general WASI direction is compatible with that distinction, but leaves its runtime contract open. [WASI repository](https://github.com/WebAssembly/WASI)

- **C-SKILL-032 — yes:** Supplemental check: “supports WASI” is not enough to establish package compatibility. DMW would need explicit interface/runtime requirements.

### LIT-077 · Pyodide compatibility and host authority

**Citation:** Pyodide contributors and Mozilla. *Pyodide Python compatibility*. Official Pyodide documentation, **version 314.0.7** shown by the stable page at retrieval; retrieved 2026-10-19. **Identity verified: yes. Support verdict: partly. Checked: 2026-10-19.**

**Opened evidence:** [Python compatibility](https://pyodide.org/en/stable/usage/wasm-constraints.html).

**Summary:** The compatibility page lists missing or nonfunctional OS-related modules, limited SSL, and untested synchronous HTTP behavior under Node. It confirms that Pyodide is not a drop-in desktop CPython replacement. A compatibility list does not prove that the JavaScript host exposes no sensitive functions. Wasm memory isolation and host authority are separate questions. [Pyodide compatibility](https://pyodide.org/en/stable/usage/wasm-constraints.html)

- **C-SKILL-033 — yes:** The report's multiprocessing, threading, ordinary sockets and SSL limitations match the opened page, including removed modules such as `fcntl`, `resource`, `venv`, `msvcrt` and `winreg`.
- **C-SKILL-034 — partly:** Its high-isolation rating supports only the qualified Wasm mechanism claim. Complete DMW isolation depends on the embedding host and imported JavaScript capabilities, which were not tested.

### LIT-078 · bubblewrap

**Citation:** bubblewrap contributors, containers project. *Bubblewrap*, README. Official GitHub repository, moving `main`, undated living source; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

**Opened evidence:** [Official bubblewrap repository](https://github.com/containers/bubblewrap).

**Summary:** bubblewrap constructs a mount namespace and can add user, PID, IPC, network and UTS namespaces and supplied seccomp filters. Its authors explicitly leave policy to the caller. They warn that mounted sockets, such as D-Bus, can expose host operations. Current documentation says its former setuid fallback was removed. This supports Linux-specific layered isolation, not a ready-made safe policy. [bubblewrap README](https://github.com/containers/bubblewrap)

- **C-SKILL-035 — yes:** The report's namespace features, argument-dependent security and D-Bus warning are supported.
- **C-SKILL-036 — yes:** Functional unprivileged user namespaces are a deployment prerequisite for the current mechanism. DMW must detect actual availability rather than infer it from the OS name.

### LIT-079 · Linux Landlock

**Citation:** Linux kernel Landlock maintainers. *Landlock: unprivileged access control*. Linux kernel documentation, undated living documentation; retrieved 2026-10-19. ABI-dependent features are described; no DMW minimum ABI is specified. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

**Opened evidence:** [Landlock userspace API](https://docs.kernel.org/userspace-api/landlock.html).

**Summary:** Landlock lets unprivileged processes restrict ambient rights for themselves and descendants. It stacks with existing access controls and exposes runtime ABI discovery. Protection differs across kernel configurations and supported rights; it is not a portable policy language for all three desktop platforms. [Landlock documentation](https://docs.kernel.org/userspace-api/landlock.html)

- **C-SKILL-037 — yes:** The report's self-restriction, non-escalation and kernel-support qualifications are supported. Its choice to combine Landlock with namespaces is proposed engineering, not a kernel-mandated recipe.

### LIT-080 · Windows AppContainer

**Citation:** Microsoft. *AppContainer isolation* (**8 July 2025**) and *Launch an AppContainer* (**3 September 2025**). Microsoft Learn, Win32 documentation; retrieved 2026-10-19. **Identity verified: yes. Support verdict: partly. Checked: 2026-10-19.**

**Opened evidence:** [Isolation](https://learn.microsoft.com/en-us/windows/win32/secauthz/appcontainer-isolation); [Launching classic processes](https://learn.microsoft.com/en-us/windows/win32/secauthz/implementing-an-appcontainer).

**Summary:** AppContainer controls access through user and package/capability identities. Microsoft documents launching ordinary processes with the required startup security attributes. Regular AppContainers can access some common system resources; LPAC is more restrictive. Microsoft also notes resources that remain available. Thus “only this run directory” is a DMW policy goal needing tested ACLs and capabilities, not a universal default. [Isolation](https://learn.microsoft.com/en-us/windows/win32/secauthz/appcontainer-isolation), [Launch](https://learn.microsoft.com/en-us/windows/win32/secauthz/implementing-an-appcontainer)

- **C-SKILL-038 — yes:** AppContainer and Win32 launch support are real. File, registry, network and process isolation are documented.
- **C-SKILL-039 — partly:** The report's broad default-denial description is useful shorthand but overstates total isolation. A DMW runtime, staged files, pipe access and system-library access need an explicit tested policy.

### LIT-081 · Windows Job Objects

**Citation:** Microsoft. *Job Objects*, *JOBOBJECT_BASIC_LIMIT_INFORMATION* and *JOBOBJECT_EXTENDED_LIMIT_INFORMATION*. Microsoft Learn, Win32 API documentation, living pages; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

**Opened evidence:** [Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects); [Basic limits](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_limit_information); [Extended limits](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_extended_limit_information).

**Summary:** Jobs group processes for accounting, limits and termination. `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` terminates associated processes when the last job handle closes. Child association and breakaway have exceptions. Job limits complement access restrictions; they do not replace AppContainer or process security. [Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects), [Basic limits](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_limit_information)

- **C-SKILL-040 — yes:** The report correctly distinguishes resource/process management from file/network access isolation and correctly names kill-on-close.

### LIT-082 · Apple App Sandbox and signed helper cluster

**Citation:** Apple Inc. *App Sandbox*, *App Sandbox Entitlement* and *Embedding a command-line tool in a sandboxed app*. Apple Developer Documentation, undated living documentation; retrieved 2026-10-19. **Identity verified: yes. Support verdict: partly. Checked: 2026-10-19.**

**Opened evidence:** [App Sandbox](https://developer.apple.com/documentation/security/app-sandbox), with readable [official JSON](https://developer.apple.com/tutorials/data/documentation/security/app-sandbox.json); [App Sandbox Entitlement](https://developer.apple.com/documentation/bundleresources/entitlements/com.apple.security.app-sandbox), with readable [official JSON](https://developer.apple.com/tutorials/data/documentation/bundleresources/entitlements/com.apple.security.app-sandbox.json); [Helper article](https://developer.apple.com/documentation/xcode/embedding-a-helper-tool-in-a-sandboxed-app), with readable [official JSON](https://developer.apple.com/tutorials/data/documentation/xcode/embedding-a-helper-tool-in-a-sandboxed-app.json).

**Summary:** Apple documents resource restrictions through entitlements. Its helper guide describes signed embedded command-line tools, including tools built outside Xcode, and sandbox inheritance. It says the process also applies to independent Developer ID distribution. This supports a helper as an implementation direction. It does not validate arbitrary CPython/native-wheel execution or a fresh per-run policy for DMW. The HTML pages required JavaScript; Apple's JSON content was opened and read instead. [App Sandbox data](https://developer.apple.com/tutorials/data/documentation/security/app-sandbox.json), [Helper data](https://developer.apple.com/tutorials/data/documentation/xcode/embedding-a-helper-tool-in-a-sandboxed-app.json)

- **C-SKILL-041 — yes:** Entitlement-based sandboxing and a signed embedded-helper route are documented.
- **C-SKILL-042 — partly:** The exact proposed Connector → sandbox helper → Deno/Python arrangement is plausible but untested. Signing alone neither assigns least privilege nor supplies per-script dynamic entitlements.

### LIT-083 · uv lockfiles and synchronization

**Citation:** Astral. *Structure and files* (**21 July 2026** displayed) and *Locking and syncing*. uv documentation, living documentation; retrieved 2026-10-19. No uv binary release pinned. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

**Opened evidence:** [Project layout and lockfile](https://docs.astral.sh/uv/concepts/projects/layout/); [Locking and syncing](https://docs.astral.sh/uv/concepts/projects/sync/).

**Summary:** `uv.lock` records exact resolved dependencies across Python platform markers and is intended for version control. Lock checking and environment synchronization have distinct modes. A lockfile helps reproduce dependency selection, but it is not a digest of the Python interpreter, built native artifacts, model weights or external responses. The report correctly asks for additional runtime identity. [Lockfile](https://docs.astral.sh/uv/concepts/projects/layout/), [Sync](https://docs.astral.sh/uv/concepts/projects/sync/)

- **C-SKILL-043 — yes:** The report's cross-platform resolved-version claim is supported. Its runtime pinning and offline build distribution are additional DMW design proposals, not guarantees supplied by `uv.lock` alone.

### LIT-084 · Rootless containers

**Citation:** Docker Inc. *Rootless mode* and *Docker Engine security*. Docker Docs, undated living documentation; retrieved 2026-10-19. **Identity verified: yes. Support verdict: partly. Checked: 2026-10-19.**

**Opened evidence:** [Rootless mode](https://docs.docker.com/engine/security/rootless/); [Engine security](https://docs.docker.com/engine/security/).

**Summary:** Rootless mode runs the daemon and containers without host-root privileges using a user namespace, subject to host prerequisites. Container isolation still depends on kernel, capabilities, mounts and configuration. On desktop systems the Linux host may itself be a VM. The report's “high” security and “higher” startup rankings are not measured by these pages. [Rootless mode](https://docs.docker.com/engine/security/rootless/), [Engine security](https://docs.docker.com/engine/security/)

- **C-SKILL-044 — partly:** Rootless isolation is real, but “high security” and its startup position in the comparison table are configuration judgments. There is no report benchmark or threat-model-based ranking to verify.

### LIT-085 · Frozen Node 24 comparison

**Citation:** Node.js contributors / OpenJS Foundation. *Permissions*. Node.js **v24.0.0** documentation, 2025 release documentation; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19. Supplemental source for DMW comparison.**

**Opened evidence:** [Node v24.0.0 permissions](https://nodejs.org/download/release/v24.0.0/docs/api/permissions.html).

**Summary:** This exact release lists filesystem, subprocess, worker, addon, WASI and inspector restrictions, but no network scope. It also explicitly excludes malicious code from its guarantees. This explains DMW's historical Node 24 warning while avoiding the false inference that current Node has no network permissions. “Node 24” must eventually be narrowed to the actual shipped patch. [v24.0.0 permissions](https://nodejs.org/download/release/v24.0.0/docs/api/permissions.html)

- **C-SKILL-045 — yes:** Supplemental check: DMW's permission-model socket warning is supported for v24.0.0. It should not be generalized to every later Node version or silently erased because v26 offers additional scopes.

### LIT-086 · sandbox-exec support status

**Citation:** Quinn “The Eskimo!” (full surname not supplied), Apple Developer Technical Support. Replies in *How to build a replacement for sandbox-exec?*, Apple Developer Forums, **September 2020 and November 2021**, thread subsequently updated; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

**Opened evidence:** [Apple staff replies](https://developer.apple.com/forums/thread/661939).

**Summary:** Apple staff state that the custom sandbox profile language is not documented for third-party use and connect this to sandbox-exec deprecation. They distinguish the supported entitlement-based App Sandbox. This is primary vendor guidance, though older than the retrieval date. It supports avoiding reliance on an unsupported profile language; it does not prove that sandbox-exec has been removed from current macOS. [Apple forum](https://developer.apple.com/forums/thread/661939)

- **C-SKILL-046 — yes:** The report's recommendation against sandbox-exec as a strategic product foundation has vendor support. No removal date or availability guarantee is established.

### LIT-087 · Official Skills-over-MCP extension

**Citation:** Peter Alexander, Ola Hungerford, Sambhav Kothari and Aditya Kumar, on behalf of the Skills Over MCP Working Group. *SEP-2640: Skills Extension*, created **23 April 2026**, Final; official charter records final merge **13 September 2026**. Cluster includes *Skills* extension overview and official `ext-skills` repository. Model Context Protocol, 2026; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19. Supplemental source.**

**Opened evidence:** [Final SEP](https://modelcontextprotocol.io/seps/2640-skills-extension); [Current overview](https://modelcontextprotocol.io/extensions/skills/overview); [Repository](https://github.com/modelcontextprotocol/ext-skills); [Charter](https://modelcontextprotocol.io/community/working-groups/skills-over-mcp).

**Summary:** The official optional extension uses skills discovery and Resources-based file reading, with origin identity, file manifests, digest checks and approval rules. Its current overview warns that SDK and host support is still being implemented. This is directly relevant to DMW's proposed skill reads, but optional extension existence is not universal host support. [Overview](https://modelcontextprotocol.io/extensions/skills/overview), [Charter](https://modelcontextprotocol.io/community/working-groups/skills-over-mcp)

- **C-SKILL-047 — yes:** Supplemental check: an official extension now exists. DMW's custom `list_skills` / `read_skill` tools are not automatically that extension's `skills/list` / `skills/get` methods.
- **C-SKILL-048 — yes:** Supplemental check: the extension distinguishes content integrity from trust and binds persisted approval to the complete file manifest. Its cached files must preserve MCP origin and stay outside native filesystem-skill discovery paths.

### LIT-088 · Linux seccomp

**Citation:** Linux kernel contributors. *Seccomp BPF (SECure COMPuting with filters)*. Linux kernel userspace API documentation, undated living documentation; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

**Opened evidence:** [Seccomp BPF](https://docs.kernel.org/userspace-api/seccomp_filter.html).

**Summary:** Seccomp filters constrain syscalls and reduce exposed kernel surface. The kernel documentation explicitly says syscall filtering alone is not a sandbox. A filter needs architecture-aware rules and works alongside other access controls. This supplies primary evidence for the report's Linux layer and prevents treating a syscall allowlist as a complete file or information-flow policy. [Seccomp documentation](https://docs.kernel.org/userspace-api/seccomp_filter.html)

- **C-SKILL-049 — yes:** Seccomp is an available complementary Linux mechanism. The report's complete Linux policy still needs implementation and negative tests.

## Inferences, verification gaps and counts

### Report proposals without demonstrated DMW results

These are the remaining substantive assertions and proposed guarantees. They are numbered separately so documented mechanisms do not inflate support for product predictions. They cite the report as their origin. They are not additional literature sources.

- **C-SKILL-050 — not verifiable:** Deno is the best default for DMW, Wasmtime is the strongest option, and all comparison-table security/startup rankings hold for the intended installations. The report supplies no shared threat model, measurements or platform integration results. LIT-071 to LIT-088 support mechanisms only. [Report](../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md#vergleich-der-optionen)
- **C-SKILL-051 — not verifiable:** The exact proposed three-platform stack can run the intended native Python packages with the promised access and resource limits. No runtime closure, packaged helper, deployment matrix or executed abuse tests is supplied. “Full Python” describes the interpreter ecosystem, not freedom from sandbox compatibility limits. [Report](../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md#python-variante)
- **C-SKILL-052 — partly:** Hash-bound approval can prevent a changed payload from inheriting approval. This needs unambiguous canonical encoding, verification immediately before use and protection against later mutation. The proposed concatenated tree-hash sketch does not define separators, length encoding or all path-normalization rules. A digest is integrity evidence, not evidence of safety. [Report](../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md#cas-modell)
- **C-SKILL-053 — not verifiable:** A review lifecycle, generated tests and a human signature make every approved tool safe. They are useful controls, but the report gives no independent evaluation. Its stronger claim should remain a policy aspiration. [Report](../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md#review-und-freigabe-von-llm-erzeugten-tools)
- **C-SKILL-054 — partly:** Result keys containing tool/runtime/input/policy identity can distinguish known inputs. They cannot make tools deterministic, discover hidden external state or freeze a provider behind a reused model ID. Recorded-output replay and fresh execution are different operations. [Report](../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md#result-caching)
- **C-SKILL-055 — not verifiable:** Lazy tool/runtime loading and run leases produce the predicted efficiency and eliminate all GC races in DMW. The architecture is plausible, but no DMW measurements, concurrent eviction tests or storage implementation was assessed. [Report](../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md#garbage-collection-und-laufende-prozesse)
- **C-SKILL-056 — partly:** Thin scripts can route calls through the approved connector. They prevent bypass only if the harness cannot run alternative commands or edit/replace the adapter. The report correctly separates agent instructions from enforcement, but the adapter pattern alone does not enforce that separation. [Report](../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md#regeln-für-maximale-interoperabilität)
- **C-SKILL-057 — not verifiable:** Sandbox strength admits the report's simple ordered comparison `host strength >= manifest minimum`. No shared lattice or required-feature semantics is defined across AppContainer, namespaces, Deno and WASI. Use explicit required controls if this idea is developed. [Report](../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md#approval-als-separates-unveränderliches-attest)
- **C-SKILL-058 — partly:** An independent tool manifest can drive MCP, UI, types and validation. Neither MCP nor Agent Skills requires that internal format. DMW currently uses a single script with a TOML header, so adopting the example `tool.json` and multi-file CAS would be a design change. [Report](../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md#tool-manifest-mcp-projektion-und-reproduzierbarkeit), [P-2](../../components/processes.md#p-2--tools-are-versioned-items-one-script-with-a-declared-interface)

### Could not verify

**Unresolved named source identities: none.** All named substantive source families were resolved through official material. LIT-060 groups Agent Skills Specification and Overview; LIT-066 groups the exact two MCP tool revisions; LIT-080 to LIT-083 group related vendor pages. Extra SDK, WASI, frozen-runtime and extension sources are labelled supplemental. LIT-089 remains unused. No unsupported paper title or author was found. **Suspected invention flag: none established.** The original browser markers cannot identify which exact page the author saw, so citation-session identity remains unrecoverable even where the named source is real.

Failed retrievals were not used as evidence:

- Apple App Sandbox and entitlement HTML returned JavaScript shells. Markdown links and the directly tried `.md` data URLs returned **“Internal Error”**. The App Sandbox JSON and helper JSON succeeded and were read. The entitlement JSON initially returned **“Internal Error”** in the web tool, but a direct public HTTP retrieval of the same exact URL succeeded. Its metadata and content were read: the entitlement is Boolean and is added by enabling App Sandbox in Xcode. All three named Apple documents are therefore covered in LIT-082. The recovered URL was `https://developer.apple.com/tutorials/data/documentation/bundleresources/entitlements/com.apple.security.app-sandbox.json`.
- Old Apple archive URLs for `AppSandboxInDepth/AppSandboxInDepth.html` and `DesigningYourSandbox/DesigningYourSandbox.html` redirected to the current App Sandbox shell. They supplied no separate archival evidence.
- `https://docs.deno.com/runtime/fundamentals/modules/management/` and `https://docs.deno.com/runtime/fundamentals/modules/dependency_management/` returned **“Internal Error”**. The general Modules page opened but did not establish lockfile semantics. LIT-073 uses the successfully opened CLI reference instead.
- `https://modelcontextprotocol.io/extensions/skills` returned **“Internal Error”**. The official charter linked to the working `/extensions/skills/overview`, which was opened along with the Final SEP and repository. LIT-087 is verified through those exact pages.

The search `site.developer.apple.com "sandbox-exec" deprecated` located the Apple staff thread, which was then opened. It supports LIT-086; search snippets were not treated as proof. The OpenAI-specific search for Codex skill context limits was followed by opening the official redirected documentation. No unresolved named source was quietly dropped.

### Auditable counts

- **Source entries: 29**, LIT-060 through LIT-088. **Verified identities and working evidence URLs: 29. Unresolved identities: 0.** This counts clusters once, not every page URL. Failed alternative URLs do not count as working evidence.
- **Source support verdicts: yes 23; partly 6; no 0; not verifiable 0. Total 29.** The partly entries are LIT-067, LIT-075, LIT-077, LIT-080, LIT-082 and LIT-084. A verified source identity can still only partly support the report's use of it.
- **Claim verdicts: yes 43; partly 10; no 0; not verifiable 5. Total 58**, C-SKILL-001 through C-SKILL-058, each counted once. This ledger includes the explicitly marked supplemental checks. Recommendations below are advice and are not counted again as verified factual claims.

## Report conclusions and DMW comparison notes

### English report summary

The report separates portable skill instructions, versioned executable tools and locally enforced execution rights. It recommends Deno for new JavaScript/TypeScript tools, Wasmtime/WASI for stricter isolation, and native CPython with a pinned environment for compatibility. It proposes platform-specific OS layers, a connector broker that retains secrets, schema validation, digest-bound review, local content-addressed storage, lazy loading and selective result caching. Its main factual foundations are sound. Its rankings, exact deployment stack and predicted DMW benefits remain untested. The exact MCP revision and Deno broker are verified, rather than guessed or dismissed as future inventions. [LIT-065](#lit-065--exact-mcp-2026-07-28-revision), [LIT-072](#lit-072--deno-permission-broker-protocol)

DMW already separates reviewed process items, connector execution and recorded results. Its current proposal deliberately uses Node subprocess restrictions with review as the principal trust decision. It does not claim an OS sandbox. The report proposes a stronger execution boundary and a different artifact format. This audit does not accept those changes. [P-2 to P-6](../../components/processes.md#p-2--tools-are-versioned-items-one-script-with-a-declared-interface), [ADR-0015](../../adr/0015-tools-run-on-the-hosts-connector.md)

Johannes's intent favors local execution, small skills, versioned processes, control over folder access and reuse of the v1 embedding flow. His source record is labelled 2026-10-20; it is treated here as supplied design intent. In particular, new sandbox tiers should not force replacement of the sentence-transformers path or a provider-only embedding route. [Intent](../../sources/johannes-intent-2026-10-20.md), [Vector design](../../components/vector-search.md)

### Recommendations for the separate synthesis

Every suggestion below is advice. “Agrees with the design” means it matches the read specification, not that implementation was inspected. “Design differs” identifies an actual format, runtime or policy difference. “New idea not yet covered” means the compared documents do not define the proposed mechanism.

- **REC-SKILL-01 · Portable skills — agrees with the design.** P-8 and ADR-0016 already render valid Agent Skills from versioned DMW items. **Suggestion:** preserve this renderer, short descriptions and lazy references; validate the output, including parent-name rules, without replacing DMW's stored header. [P-8](../../components/processes.md#p-8--skills-are-versioned-items-in-the-agent-skills-format), [ADR-0016](../../adr/0016-skills-as-versioned-agent-skills.md), LIT-060.
- **REC-SKILL-02 · Harness projections — agrees with the design.** P-10 configures skill directories and uses MCP as a fallback; the report proposes the same separation. **Suggestion:** keep discovery locations and host metadata in route configuration, with explicit handling for duplicate names and supported host versions. [P-10](../../components/processes.md#p-10--how-skills-reach-the-agent-a-synced-folder-and-dmws-mcp), LIT-061 to LIT-064.
- **REC-SKILL-03 · Native skill visibility — agrees with the design, with a limit.** Native delivery exposes a session-wide skill union while MCP checks each turn. **Suggestion:** present native skill visibility as broader than per-turn tool authority; enforce all executable grants at `run_tool` even if an old instruction remains in context. [ADR-0016 consequences](../../adr/0016-skills-as-versioned-agent-skills.md#consequences), [P-9](../../components/processes.md#p-9--how-a-step-offers-skills-and-how-much-freedom-the-agent-gets), LIT-060 to LIT-063.
- **REC-SKILL-04 · Internal tool contract — design differs.** The report proposes `tool.json`, JSON Schema and multi-file artifacts; P-2 specifies one script with a TOML header and closed value kinds. **Suggestion:** derive any MCP schemas from the approved DMW interface first; treat a new manifest or multi-file item format as a separate proposal for Johannes. [P-2](../../components/processes.md#p-2--tools-are-versioned-items-one-script-with-a-declared-interface), [Content D-3](../../components/content.md#d-3--items-files-and-stable-ids), LIT-066 and LIT-068.
- **REC-SKILL-05 · Protocol revision — design differs.** The report discusses current MCP 2026-07-28; the endpoint specifies 2025-11-25 and 2025-06-18. **Suggestion:** keep the configured revision explicit and test its actual request/result shapes before proposing an upgrade; adding a version string alone is insufficient. [MCP transport](../../components/mcp-endpoint.md#transport), [Configuration](../../components/mcp-endpoint.md#configuration), LIT-065 to LIT-070.
- **REC-SKILL-06 · Output envelopes — agrees with the design.** DMW emits structured objects plus serialized text, which suits its older protocol target and the report's compatibility preference. **Suggestion:** retain bounded object envelopes and validate successful results and errors against their respective contracts. [MCP tools](../../components/mcp-endpoint.md#tools), [Errors](../../components/mcp-endpoint.md#errors), LIT-066.
- **REC-SKILL-07 · SDK selection — new idea not yet covered at this version detail.** DMW's server intentionally uses no MCP library; its connector/tests use an SDK. **Suggestion:** pin and record the exact SDK major/patch and negotiated protocol in interoperability tests; use official SDK clients without assuming that newest SDK means unchanged wire behavior. [As built in M3](../../components/mcp-endpoint.md#as-built-in-m3), [Connector CN-7](../../components/connector.md#cn-7--dmws-tools-for-the-agent-scoped-to-one-thread), LIT-069 and LIT-070.
- **REC-SKILL-08 · Standards-based skill delivery — new idea not yet covered.** DMW defines custom skill-reading tools, while an optional official Skills extension now exists. **Suggestion:** keep the current fallback and evaluate a later extension view only for hosts that report and demonstrate support; keep MCP-origin caches outside filesystem discovery. [P-10](../../components/processes.md#p-10--how-skills-reach-the-agent-a-synced-folder-and-dmws-mcp), [Capabilities](../../components/capabilities.md), LIT-087.
- **REC-SKILL-09 · Execution boundary — design differs.** The report recommends runtime plus OS isolation; ADR-0015 deliberately relies on reviewed Node code with restrictions. **Suggestion:** keep the honest reviewed-code threat model visible and ask Johannes to evaluate a separately scoped isolation tier before making hostile-code containment claims. [ADR-0015](../../adr/0015-tools-run-on-the-hosts-connector.md), [CN-8](../../components/connector.md#cn-8--permissions-and-isolation-on-the-pc), LIT-074 and LIT-085.
- **REC-SKILL-10 · Deno default — design differs.** Deno is absent from the proposed MVP runtime choices. **Suggestion:** evaluate it as an optional runtime with recorded identity and denied subprocess/FFI authority; do not replace Node or commit to its superiority from this documentation audit. [P-4](../../components/processes.md#p-4--where-tools-run), LIT-071 to LIT-073.
- **REC-SKILL-11 · Deno broker authority — new idea not yet covered.** The broker replaces CLI allow/deny decisions. **Suggestion:** if introduced, make one tested broker policy authoritative, fail closed on any broker fault, and verify the actual runtime build and broker schema. [Connector](../../components/connector.md), LIT-072.
- **REC-SKILL-12 · WASI tier — agrees with the design's later path.** ADR-0015 leaves room for a Wasm runtime. **Suggestion:** select exact WASI interfaces, Wasmtime version, host imports, resource controls and negative tests before enabling unreviewed trials. [ADR-0015 consequences](../../adr/0015-tools-run-on-the-hosts-connector.md#consequences), LIT-075 and LIT-076.
- **REC-SKILL-13 · Preserve native embedding compatibility — design differs in priority.** The report allows native Python, but the current vector proposal lists JavaScript seed tools and API-compatible embedding routes; Johannes explicitly requests the v1 flow first. **Suggestion:** prioritize a versioned native sentence-transformers adapter with pinned model/checkpoint, preprocessing and runtime evidence; do not make Pyodide/WASI or an API migration a prerequisite. [Intent answers to Q-80](../../sources/johannes-intent-2026-10-20.md#answers-to-q-80-condensing-the-v1-workflow-and-q-81-same-day-verbatim), [V-2](../../components/vector-search.md#v-2--the-search-code-is-item-tools), [V-4](../../components/vector-search.md#v-4--embedding-runs-through-the-connectors-routes), LIT-077 and LIT-083.
- **REC-SKILL-14 · Linux layer — new idea not yet covered in detail.** The report supplies a concrete namespace/Landlock/seccomp direction. **Suggestion:** detect user-namespace and Landlock ABI support, keep host sockets out, and define an explicit minimum control set with fail-closed behavior for that tier. [P-4](../../components/processes.md#p-4--where-tools-run), LIT-078, LIT-079 and LIT-088.
- **REC-SKILL-15 · Windows layer — new idea not yet covered in detail.** AppContainer plus Job Objects is stronger than a plain restricted process but needs native launch and ACL integration. **Suggestion:** prototype staged files, local IPC, runtime loading, process-tree kill and resource limits with fictional fixtures; distinguish regular AppContainer from LPAC. [ADR-0015](../../adr/0015-tools-run-on-the-hosts-connector.md), LIT-080 and LIT-081.
- **REC-SKILL-16 · macOS layer — new idea not yet covered in detail.** A signed helper is a documented route but not a ready implementation of the report's pipeline. **Suggestion:** verify inheritance, Deno/CPython packaging and broker IPC on target Macs; avoid promising dynamic per-script entitlements or relying on unsupported sandbox-exec policy APIs. [CN-8](../../components/connector.md#cn-8--permissions-and-isolation-on-the-pc), LIT-082 and LIT-086.
- **REC-SKILL-17 · Containers — agrees with the design as a later option.** CN-8 leaves a container or separate OS user open; the report treats containers as optional. **Suggestion:** keep rootless containers optional and assess kernel/mount policy and desktop VM costs before recommending them as a default. [CN-8](../../components/connector.md#cn-8--permissions-and-isolation-on-the-pc), LIT-084.
- **REC-SKILL-18 · Staging and folder consent — agrees with the design.** P-6 uses a fresh run folder; Johannes asks for folder opt-in and a usable fallback. **Suggestion:** stage explicitly authorized files behind opaque handles, validate paths and extracted artifacts, and keep a private-workspace mode when folder access is denied. [P-6](../../components/processes.md#p-6--the-tool-run), [Johannes Q-81](../../sources/johannes-intent-2026-10-20.md#answers-to-q-80-condensing-the-v1-workflow-and-q-81-same-day-verbatim), LIT-074 and LIT-080.
- **REC-SKILL-19 · Brokered credentials — agrees with the design; general HTTP is new.** P-6 already brokers embeddings and withholds provider keys; the report adds HTTP and broader LLM operations. **Suggestion:** retain the narrow embedding broker; propose additional operations with per-run authentication, method/destination/data budgets and redirect/address checks, while keeping completion generation in agent steps under current P-2. [P-2](../../components/processes.md#p-2--tools-are-versioned-items-one-script-with-a-declared-interface), [P-6](../../components/processes.md#p-6--the-tool-run), [CN-9](../../components/connector.md#cn-9--keys-stay-on-the-pc-by-default-fr-conn-4), LIT-067.
- **REC-SKILL-20 · Schema and output safety — agrees with the design, with added controls.** DMW specifies schemas and bounded outputs. **Suggestion:** reject unresolved network `$ref`s by default, bound validation complexity and stdout/stderr, and render control characters inert before terminal or UI display. [MCP quality](../../components/mcp-endpoint.md#quality), [P-6](../../components/processes.md#p-6--the-tool-run), LIT-067, LIT-068 and LIT-075.
- **REC-SKILL-21 · Approval identity — agrees with the design's exact-version principle; attests are new.** DMW's VersionRef identifies bytes and main reachability gates execution; the report proposes a separate signed digest approval. **Suggestion:** verify the fetched bytes against the pinned reference and keep approval provenance; propose a separate attestation only if a concrete trust/distribution requirement needs it. [Content D-2](../../components/content.md#d-2--what-a-reference-names), [P-5](../../components/processes.md#p-5--only-reviewed-tool-versions-run), [ADR-0008](../../adr/0008-steps-and-workflows-as-pinned-definitions.md).
- **REC-SKILL-22 · Review history — design differs in revocation semantics.** The report allows policy changes to mark approval stale; Johannes says past curator approvals still count after their role is removed. **Suggestion:** preserve historical approval and authority-at-review evidence, while recording any new execution-policy block separately from rewriting earlier decisions. [Johannes intent](../../sources/johannes-intent-2026-10-20.md#verbatim), [P-5](../../components/processes.md#p-5--only-reviewed-tool-versions-run).
- **REC-SKILL-23 · Review and abuse tests — agrees with the design; stronger testing is proposed.** Reviewed-only execution is already required, while unmerged trials await stronger isolation. **Suggestion:** define independent negative tests for file escape, sockets, FFI, subprocesses, malformed input, broker failure and resource limits before a new tier is accepted; do not run unreviewed native tools to obtain those tests. [P-5](../../components/processes.md#p-5--only-reviewed-tool-versions-run), [Testing](../../components/processes.md#testing), LIT-071, LIT-074 and LIT-088.
- **REC-SKILL-24 · Runtime and dependency identity — agrees with the reproducibility goal; design is less detailed.** P-6 records runtime and SDK versions; the report additionally hashes runtime/dependency artifacts and platform ABI. **Suggestion:** record enough local runtime, dependency and model-checkpoint identity to distinguish native executions; resolve dependencies before user runs and retain verified offline artifacts where feasible. [P-6](../../components/processes.md#p-6--the-tool-run), [ADR-0018](../../adr/0018-curated-artifacts-and-local-derived-data.md), LIT-073 and LIT-083.
- **REC-SKILL-25 · Result memo semantics — design differs.** P-6 memoizes by run digest, while the report excludes live HTTP/LLM tools by default. **Suggestion:** distinguish replaying recorded results from executing again; restrict transparent memoization to declared deterministic inputs and include model/checkpoint, preprocessing and effective policy identity where they affect results. [P-6](../../components/processes.md#p-6--the-tool-run), [V-4](../../components/vector-search.md#v-4--embedding-runs-through-the-connectors-routes), [ADR-0018 consequences](../../adr/0018-curated-artifacts-and-local-derived-data.md#consequences).
- **REC-SKILL-26 · Artifact storage — design differs.** DMW uses Git blobs for reviewed items and local manifests for derived data; the report proposes an additional executable tree CAS. **Suggestion:** reuse existing references and lazy blob fetches first; specify canonical tree encoding, safe extraction, symlink policy and atomic publication only if multi-file runtime bundles are adopted. [Content D-2 to D-5](../../components/content.md#d-2--what-a-reference-names), [P-7](../../components/processes.md#p-7--what-a-tool-step-produces-values-proposals-and-derived-data).
- **REC-SKILL-27 · Lazy loading and GC — agrees with the design; leases are new.** P-15 already specifies local caches, batch fetches and LRU limits. **Suggestion:** pin artifacts and runtimes for active runs before eviction, retain rebuildable inputs, and test concurrent cleanup rather than assuming cache immutability prevents every race. [P-15](../../components/processes.md#p-15--local-first-lazy-and-memoised), [ADR-0018](../../adr/0018-curated-artifacts-and-local-derived-data.md).
- **REC-SKILL-28 · Provenance and resume — agrees with the design.** The report's runtime/input/policy records fit frozen turns and log-as-truth; extra caches must not replace those records. **Suggestion:** record actual controls, denied grants, runtime identity and whether outputs were replayed in the existing turn result and journal path. [ADR-0007](../../adr/0007-thread-log-and-agent-sessions.md), [Threads T-4](../../components/threads.md#t-4--turns-and-frozen-input), [CN-12](../../components/connector.md#cn-12--crash-reconnect-and-the-journal).
- **REC-SKILL-29 · Capability discovery — agrees with the design.** Runtime availability, native skills, extension support and model support are different facts. **Suggestion:** keep each fact sourced and dated, leave unknowns unknown and use explicit probes rather than hardcoded provider/model assumptions or a single scalar sandbox-strength label. [Capabilities CAP-1 to CAP-5](../../components/capabilities.md#cap-1--facts-come-from-five-places-each-named), [ADR-0017](../../adr/0017-capabilities-as-discovered-facts.md), LIT-065, LIT-076 and LIT-087.
- **REC-SKILL-30 · Adoption and measurement — design differs in ambition, not yet in an accepted decision.** The report recommends several new runtimes and OS integrations at once. **Suggestion:** preserve the local-first v1 working path, use one fictional conformance corpus across proposed tiers, measure startup/memory/compatibility and denied access, and bring any resulting spec changes to Johannes as advice. [Intent](../../sources/johannes-intent-2026-10-20.md), [ADR-0015 status](../../adr/0015-tools-run-on-the-hosts-connector.md), [Vector search](../../components/vector-search.md).
