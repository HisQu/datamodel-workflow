# Skills MCP and sandboxing

29 LIT source records; 29 verified identities; 0 unresolved. Source support: 6 partly, 23 yes.

Audit checked **2026-10-19**. Source clusters count once as sources. They are not unique-paper counts. All resolved notes are conservatively skimmed; no complete-paper study is asserted.

[Completed literature audit](../../literature/agent-skills-mcp-and-sandboxing.md) · [Original supplied report](../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md) · [Research index](../../index.md) · [Implications](../../implications-for-dmw.md) · [[00 Index]]

## Report summary and DMW comparison

The report separates portable skill instructions, versioned executable tools and locally enforced execution rights. It recommends Deno for new JavaScript/TypeScript tools, Wasmtime/WASI for stricter isolation, and native CPython with a pinned environment for compatibility. It proposes platform-specific OS layers, a connector broker that retains secrets, schema validation, digest-bound review, local content-addressed storage, lazy loading and selective result caching. Its main factual foundations are sound. Its rankings, exact deployment stack and predicted DMW benefits remain untested. The exact MCP revision and Deno broker are verified, rather than guessed or dismissed as future inventions. [LIT-065](../../literature/agent-skills-mcp-and-sandboxing.md#lit-065--exact-mcp-2026-07-28-revision), [LIT-072](../../literature/agent-skills-mcp-and-sandboxing.md#lit-072--deno-permission-broker-protocol)

DMW already separates reviewed process items, connector execution and recorded results. Its current proposal deliberately uses Node subprocess restrictions with review as the principal trust decision. It does not claim an OS sandbox. The report proposes a stronger execution boundary and a different artifact format. This audit does not accept those changes. [P-2 to P-6](../../../components/processes.md#p-2--tools-are-versioned-items-one-script-with-a-declared-interface), [ADR-0015](../../../adr/0015-tools-run-on-the-hosts-connector.md)

Johannes's intent favors local execution, small skills, versioned processes, control over folder access and reuse of the v1 embedding flow. His source record is labelled 2026-10-20; it is treated here as supplied design intent. In particular, new sandbox tiers should not force replacement of the sentence-transformers path or a provider-only embedding route. [Intent](../../../sources/johannes-intent-2026-10-20.md), [Vector design](../../../components/vector-search.md)

## Sources

- [[agentskillsndformat|LIT-060 — Specification / Agent Skills Overview]] — documentation_cluster; skimmed; support yes.
- [[anthropicndcodeskills|LIT-061 — Extend Claude with skills]] — documentation; skimmed; support yes.
- [[anthropicndagentskills|LIT-062 — Agent Skills]] — documentation; skimmed; support yes.
- [[openaindbuildskills|LIT-063 — Build skills]] — documentation; skimmed; support yes.
- [[microsoftndvscodeskills|LIT-064 — Use Agent Skills in VS Code]] — documentation; skimmed; support yes.
- [[mcp2026revision|LIT-065 — Specification / Versioning]] — standard_cluster; skimmed; support yes.
- [[mcp2026toolrevisions|LIT-066 — Tools]] — standard_cluster; skimmed; support yes.
- [[mcp2026security|LIT-067 — Overview / Transports: Overview / Security Best Practices]] — standard_cluster; skimmed; support partly.
- [[wright2022jsonschema|LIT-068 — JSON Schema: A Media Type for Describing JSON Documents]] — standard_cluster; skimmed; support yes.
- [[mcp2026typescript|LIT-069 — MCP TypeScript SDK]] — software_documentation_cluster; skimmed; support yes.
- [[mcpndpython|LIT-070 — MCP Python SDK / Protocol versions]] — software_documentation_cluster; skimmed; support yes.
- [[deno2026permissions|LIT-071 — Security and permissions]] — documentation; skimmed; support yes.
- [[denondbroker|LIT-072 — Permission broker]] — software_documentation_cluster; skimmed; support yes.
- [[denondrun|LIT-073 — deno run]] — documentation; skimmed; support yes.
- [[nodendpermissions26|LIT-074 — Permissions]] — documentation; skimmed; support yes.
- [[wasmtimendsecurity|LIT-075 — Security]] — documentation; skimmed; support partly.
- [[wasindinterfaces|LIT-076 — WebAssembly System Interface]] — software_documentation; skimmed; support yes.
- [[pyodidendcompatibility|LIT-077 — Pyodide Python compatibility]] — documentation; skimmed; support partly.
- [[bubblewrapndisolation|LIT-078 — Bubblewrap]] — software_documentation; skimmed; support yes.
- [[linuxndlandlock|LIT-079 — Landlock: unprivileged access control]] — documentation; skimmed; support yes.
- [[microsoft2025appcontainer|LIT-080 — AppContainer isolation / Launch an AppContainer]] — documentation_cluster; skimmed; support partly.
- [[microsoftndjobs|LIT-081 — Job Objects / JOBOBJECT_BASIC_LIMIT_INFORMATION / JOBOBJECT_EXTENDED_LIMIT_INFORMATION]] — documentation_cluster; skimmed; support yes.
- [[applendsandbox|LIT-082 — App Sandbox / App Sandbox Entitlement / Embedding a command-line tool in a sandboxed app]] — documentation_cluster; skimmed; support partly.
- [[astral2026uvlock|LIT-083 — Structure and files / Locking and syncing]] — documentation_cluster; skimmed; support yes.
- [[dockerndrootless|LIT-084 — Rootless mode / Docker Engine security]] — documentation_cluster; skimmed; support partly.
- [[node2025permissions24|LIT-085 — Permissions]] — documentation; skimmed; support yes.
- [[quinn2020sandboxexec|LIT-086 — How to build a replacement for sandbox-exec?]] — vendor_forum; skimmed; support yes.
- [[alexander2026skillsextension|LIT-087 — SEP-2640: Skills Extension / Skills]] — standard_cluster; skimmed; support yes.
- [[linuxndseccomp|LIT-088 — Seccomp BPF (SECure COMPuting with filters)]] — documentation; skimmed; support yes.

## Report-wide claims and evidence limits

These remain in the completed audit. Source notes retain their own exact summary and bounded claim content. The following audit section preserves the additional claim limits and failed-route evidence:

## Inferences, verification gaps and counts

### Report proposals without demonstrated DMW results

These are the remaining substantive assertions and proposed guarantees. They are numbered separately so documented mechanisms do not inflate support for product predictions. They cite the report as their origin. They are not additional literature sources.

- **C-SKILL-050 — not verifiable:** Deno is the best default for DMW, Wasmtime is the strongest option, and all comparison-table security/startup rankings hold for the intended installations. The report supplies no shared threat model, measurements or platform integration results. LIT-071 to LIT-088 support mechanisms only. [Report](../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md#vergleich-der-optionen)
- **C-SKILL-051 — not verifiable:** The exact proposed three-platform stack can run the intended native Python packages with the promised access and resource limits. No runtime closure, packaged helper, deployment matrix or executed abuse tests is supplied. “Full Python” describes the interpreter ecosystem, not freedom from sandbox compatibility limits. [Report](../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md#python-variante)
- **C-SKILL-052 — partly:** Hash-bound approval can prevent a changed payload from inheriting approval. This needs unambiguous canonical encoding, verification immediately before use and protection against later mutation. The proposed concatenated tree-hash sketch does not define separators, length encoding or all path-normalization rules. A digest is integrity evidence, not evidence of safety. [Report](../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md#cas-modell)
- **C-SKILL-053 — not verifiable:** A review lifecycle, generated tests and a human signature make every approved tool safe. They are useful controls, but the report gives no independent evaluation. Its stronger claim should remain a policy aspiration. [Report](../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md#review-und-freigabe-von-llm-erzeugten-tools)
- **C-SKILL-054 — partly:** Result keys containing tool/runtime/input/policy identity can distinguish known inputs. They cannot make tools deterministic, discover hidden external state or freeze a provider behind a reused model ID. Recorded-output replay and fresh execution are different operations. [Report](../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md#result-caching)
- **C-SKILL-055 — not verifiable:** Lazy tool/runtime loading and run leases produce the predicted efficiency and eliminate all GC races in DMW. The architecture is plausible, but no DMW measurements, concurrent eviction tests or storage implementation was assessed. [Report](../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md#garbage-collection-und-laufende-prozesse)
- **C-SKILL-056 — partly:** Thin scripts can route calls through the approved connector. They prevent bypass only if the harness cannot run alternative commands or edit/replace the adapter. The report correctly separates agent instructions from enforcement, but the adapter pattern alone does not enforce that separation. [Report](../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md#regeln-für-maximale-interoperabilität)
- **C-SKILL-057 — not verifiable:** Sandbox strength admits the report's simple ordered comparison `host strength >= manifest minimum`. No shared lattice or required-feature semantics is defined across AppContainer, namespaces, Deno and WASI. Use explicit required controls if this idea is developed. [Report](../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md#approval-als-separates-unveränderliches-attest)
- **C-SKILL-058 — partly:** An independent tool manifest can drive MCP, UI, types and validation. Neither MCP nor Agent Skills requires that internal format. DMW currently uses a single script with a TOML header, so adopting the example `tool.json` and multi-file CAS would be a design change. [Report](../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md#tool-manifest-mcp-projektion-und-reproduzierbarkeit), [P-2](../../../components/processes.md#p-2--tools-are-versioned-items-one-script-with-a-declared-interface)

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

## Open questions

Use the unverified claim units above to define any later experiment. No source-level yes verdict proves DMW effectiveness, safety, speed or cost. Decisions remain with Johannes.

## Completed Gemini supplement

[[Gemini Skills MCP and sandboxing]] records the later report’s conclusions, corrections, complete citation map and advisory comparisons. [Authoritative source audit](../../literature/gemini/skills-and-tool-sandboxing.md), checked 2026-10-19. Earlier cluster claims above retain their original scope and verdicts.

New audited source aliases: [[gem380-package-manager-sandboxing-andrew-nesbitt|LIT-380]], [[gem381-openai-built-codex-s-windows-sandbox-the-hard-way|LIT-381]], [[gem382-codex-sandbox-7-critical-lessons-for-ai-agent-safety-today|LIT-382]], [[gem383-claude-skills-agent-skills-explained-skill-md-vs-mcp|LIT-383]], [[gem384-os-level-sandboxing-kernel-isolation-for-ai-agents-dev-community|LIT-384]], [[gem385-what-openai-s-codex-on-windows-sandbox-tells-us-about-the|LIT-385]], [[gem386-claude-code-is-an-operating-system-in-miniature|LIT-386]], [[gem387-claude-code-sandboxing-build-this-now|LIT-387]], [[gem388-agent-client-protocol-acp-the-lsp-for-ai-coding-agents-explained|LIT-388]], [[gem389-github-anthropics-sandbox-runtime|LIT-389]], [[gem390-agent-skills-microsoft-learn|LIT-390]], [[gem391-openai-codex-cli-sandbox-analysis-report-agent-safehouse|LIT-391]], [[gem392-sandboxing-ai-agents-on-upsun|LIT-392]], [[gem393-agent-client-protocol-acp|LIT-393]], [[gem394-agent-client-protocol-overview-acpex-v0-1-1-hexdocs|LIT-394]], [[gem395-overview-agent-client-protocol|LIT-395]], [[gem396-transports-agent-client-protocol|LIT-396]], [[gem397-schema-agent-client-protocol|LIT-397]], [[gem398-acp-integrations-features-docs-kiro|LIT-398]], [[gem399-extensibility-agent-client-protocol|LIT-399]], [[gem400-github-archie-judd-agent-sandbox-nix-lightweight-and-declarative|LIT-400]], [[gem401-enable-node-js-permission-model|LIT-401]], [[gem402-vulnerability-nodejs-node-permission-model-bypass-116|LIT-402]], [[gem403-what-is-node-js-experimental-permission-model-definition|LIT-403]], [[gem404-permissions-node-js-v21-7-1-documentation|LIT-404]], [[gem405-macos-seatbelt-nono-docs|LIT-405]], [[gem406-app-sandbox-apple-developer-forums|LIT-406]], [[gem407-practical-agent-sandbox-configurations-freebsd-jails-and-macos|LIT-407]], [[gem408-agent-sandboxes-how-to-create-millions-of-them-mrinal-wadhwa|LIT-408]], [[gem409-carderne-sandbox-runtime|LIT-409]], [[gem410-best-ai-agent-tools-for-devops-on-linux-in-2026-yeet|LIT-410]], [[gem411-oddsjam-pi-sandbox-packages-pi-coding-agent|LIT-411]], [[gem412-how-claude-code-and-codex-sandbox-untrusted-code|LIT-412]], [[gem413-pi-plan-execute-auto-packages-pi-coding-agent|LIT-413]], [[gem414-easy-sandboxing-on-linux-with-bubblewrap|LIT-414]], [[gem415-bubblewrap-archwiki|LIT-415]], [[gem416-codex-cli-on-windows-2026-native-vs-wsl2-install-guide-ofox-ai|LIT-416]], [[gem417-a-deep-dive-into-codex-windows-sandbox|LIT-417]], [[gem418-choose-a-sandbox-environment-claude-code-docs|LIT-418]], [[gem419-landstrip-sandbox-issue-291-anthropics-sandbox-runtime|LIT-419]], [[gem420-sandbox-runtime-pypi|LIT-420]], [[gem421-the-state-of-cursor-november-2025-when-sandboxing-leaks-your|LIT-421]], [[gem422-apple-sandbox-guide-v1-0-reverse-engineering|LIT-422]], [[gem423-agent-safehouse-macos-native-sandboxing-for-local-agents|LIT-423]], [[gem424-24-deadly-sins-of-software-security-repository-unikom|LIT-424]], [[gem425-importlib-code-execution-in-build-deck-py-content-extra-py-loadin|LIT-425]], [[gem426-codex-on-windows-falls-back-to-the-unelevated-sandbox-reddit|LIT-426]], [[gem427-windows-sandboxed-exec-leaks-3-5-lsass-handles-per-command|LIT-427]], [[gem428-bwrap-man-linux-command-library|LIT-428]], [[gem429-byteburst-8-three-agents-three-philosophies-by-yuri-trukhin|LIT-429]], [[gem430-seatbelt-sandboxer-grade-b-claude-skill-skills-directory|LIT-430]], [[gem431-pep-723-inline-script-metadata-python-enhancement-proposals|LIT-431]], [[gem432-clarify-that-pep-723-inline-script-metadata-recognition-is-textua|LIT-432]], [[gem433-in-praise-of-pep-723-user-feedback-discussions-on-python-org|LIT-433]], [[gem434-inline-script-metadata-python-packaging-user-guide|LIT-434]], [[gem435-using-agent-skills-addyosmani|LIT-435]], [[gem436-security-policies-for-code-execution-ai-agents-coddykit|LIT-436]], [[gem437-ast-abstract-syntax-trees-python-3-15-0-documentation|LIT-437]], [[gem438-how-we-contain-claude-across-products|LIT-438]], [[gem439-building-a-safe-effective-sandbox-to-enable-codex-on-windows|LIT-439]], [[gem440-homebrew-7-0-0-security-and-linux-sandbox-changes|LIT-440]], [[gem441-s1ngularity-what-happened-how-we-responded-what-we-learned|LIT-441]], [[gem442-shai-hulud-npm-worm-targeting-ai-developer-toolchains|LIT-442]], [[gem443-ai-risk-and-resilience-a-mandiant-special-report-2026|LIT-443]], [[gem444-permission-include-permission-check-on-lib-fs-promises|LIT-444]], [[gem445-running-scripts-caching-commands|LIT-445]], [[gem446-createrestrictedtoken-function-securitybaseapi-h|LIT-446]], [[gem447-file-system-functionality-comparison|LIT-447]], [[gem448-permissions-node-js-v22-12-0|LIT-448]], [[gem449-release-0-12-0|LIT-449]], [[gem450-agent-safehouse|LIT-450]], [[gem451-codex|LIT-451]], [[gem452-landstrip|LIT-452]]
