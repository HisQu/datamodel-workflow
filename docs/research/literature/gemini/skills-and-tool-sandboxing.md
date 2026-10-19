# Safe versioned skills and tool sandboxing: secondary-report audit

Checked on **2026-10-19**, starting **11:09:15 UTC / 13:09:15 Europe/Berlin (CEST)**. The folder label 2026-10-20 is not the verification date. No October 20 event is treated as verified.

Assigned source: [captured report](../../2026-10-20-gemini/safe-versioned-agent-skills.md), including its full body and citation map. This is an independent audit of its new claims. It does not replace [the original audit](../agent-skills-mcp-and-sandboxing.md), whose LIT-060–LIT-088 records and findings were read. Relevant source identities in other literature clusters were checked before assigning new IDs. The captured report and existing audits remain unchanged.

The useful core is portable skill instructions, enforced execution policy, exact-version review and local caches. The report repeatedly turns these mechanisms into guarantees that the sources do not establish. The most serious errors concern AST-enforced offline execution, compulsory MCP mediation, universal compatibility and determinism. Several exact details are real: the 93% vendor telemetry, the Claude compaction budgets, Homebrew 7.0, the bubblewrap 0.12 change and the PEP 723 parser discussion.

## Source evidence and citation coverage

### Method and denominators

A **source identity** and a **claim verdict** are separate. A reachable page does not establish a technical claim. “Yes” means the bounded statement is supported by the evidence read. “Partly” means important qualifications or proposed implementation remain. “No” means the assertion is contradicted, or the named source does not support that attribution. “Not verifiable” means evidence was unavailable or the prediction was not tested. One verdict is assigned to each source bundle and each numbered claim. Repeated report assertions count once.

All **61 numbered citation IDs** were opened at the supplied URL. Relevant passages were read through the web tool or direct public HTTP extraction. Exact supplied pages yielded readable evidence for **59/61**: cite 33 was blocked and was identified through npm registry metadata; cite 47 remained unavailable. Web extraction sometimes succeeded where direct HTTP returned Cloudflare, and vice versa. These differences are recorded below. No blocked page is described as read.

There are **64 distinct substantive report URLs**: 61 numbered URLs, two additional upstream repository URLs, and the example’s internal schema URL. The repositories were opened; the schema URL is an illustrative private hostname, not a published schema. Two googleusercontent visual placeholders and two capture-provenance share URLs are not literature. They were not used as evidence.

The captured public-share inventory has **348 URL strings**. It includes **132 favicon requests** and **216 other strings**. Removing text fragments and trailing capture backticks leaves **118 non-favicon normalized URLs**. That inventory also includes fonts, images, scripts, unused discovery links and placeholders. It is not a 348-reference bibliography. Only the 64 report-attributed substantive URLs have a claim-bearing coverage requirement here. Uncited inventory-only links, including arXiv 2607.01456, were not silently promoted to report sources or checked publications.

New identities use **LIT-380–LIT-452**. Exact previously verified sources retain their original IDs. Frozen Node revisions, the current Landstrip repository and its older proposal issue have distinct records. Corporate authors or public handles are used when a full individual byline could not be established. No DOI applies to the opened documentation, repositories, articles or book. Undated living pages have a retrieval date, not an inferred publication year.

### Citation coverage table

“Primary” names the original evidence used for technical conclusions. It does not erase or reattribute the supplied secondary citation. Claim detail is in the GEM-CL-SKILL ledger below. All checks are **2026-10-19**.

| Citation ID | Supplied URL | Checked identity; canonical primary evidence | Open/read outcome | Attribution/support |
|---|---|---|---|---|
| 1 | <https://nesbitt.io/2026/09/24/package-manager-sandboxing.html> | LIT-380; primary LIT-440 | Exact supplied page opened; relevant sections read. | **partly** |
| 2 | <https://humphreytheodore.com/writing/openai-codex-windows-sandbox-engineering-deep-dive> | LIT-381; primary LIT-439 | Web timeout; direct HTTP 200, article read. | **partly** |
| 3 | <https://binaryverseai.com/codex-sandbox-windows-linux-wsl-ai-agent-safety/> | LIT-382; primary LIT-439 | Exact supplied page opened; relevant sections read. | **partly** |
| 4 | <https://www.alekseialeinikov.com/en/blog/topics/ai/agent-skills-explained-skill-md-vs-mcp> | LIT-383; primary LIT-060 | Exact supplied page opened; relevant sections read. | **partly** |
| 5 | <https://dev.to/uenyioha/os-level-sandboxing-kernel-isolation-for-ai-agents-3fdg> | LIT-384; primary LIT-079 | Exact supplied page opened; relevant sections read. | **partly** |
| 6 | <http://www.luaxe.dev/blog/2026-05-26-what-openai-s-codex-on-windows-sandbox-tells-us-about-the-state-of-process-isola/> | LIT-385; primary LIT-439 | Web error; direct HTTP 200, article read. | **partly** |
| 7 | <https://thecomputersciencebook.com/posts/claude-code-os-in-miniature/> | LIT-386; primary LIT-389 | Exact supplied page opened; relevant sections read. | **partly** |
| 8 | <https://www.buildthisnow.com/blog/guide/setup/sandboxing-guide> | LIT-387; primary LIT-389 | Exact supplied page opened; relevant sections read. | **partly** |
| 9 | <https://agentskills.io/specification> | LIT-060; primary LIT-060 | Exact supplied page opened; relevant sections read. | **partly** |
| 10 | <https://blog.marcnuri.com/agent-client-protocol-acp-introduction> | LIT-388; primary LIT-395 | Exact supplied page opened; relevant sections read. | **partly** |
| 11 | <https://github.com/anthropics/sandbox-runtime> | LIT-389; primary LIT-389 | Exact supplied page opened; relevant sections read. | **partly** |
| 12 | <https://agentskills.io/home> | LIT-060; primary LIT-060 | Exact supplied page opened; relevant sections read. | **partly** |
| 13 | <https://learn.microsoft.com/en-us/agent-framework/agents/skills> | LIT-390; primary LIT-390 | Exact supplied page opened; relevant sections read. | **partly** |
| 14 | <https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview> | LIT-062; primary LIT-062 | Exact supplied page opened; relevant sections read. | **partly** |
| 15 | <https://agent-safehouse.dev/docs/agent-investigations/codex> | LIT-391; primary LIT-439 | Exact supplied page opened; relevant sections read. | **partly** |
| 16 | <https://developer.upsun.com/posts/tutorials/sandboxing-ai-agents-on-upsun> | LIT-392; primary LIT-389 | Exact supplied page opened; relevant sections read. | **partly** |
| 17 | <https://github.com/agentclientprotocol> | LIT-393; primary LIT-393 | Exact supplied page opened; relevant sections read. | **yes** |
| 18 | <https://hexdocs.pm/acpex/protocol_overview.html> | LIT-394; primary LIT-397 | Exact supplied page opened; relevant sections read. | **partly** |
| 19 | <https://agentclientprotocol.com/protocol/v1/overview> | LIT-395; primary LIT-395 | Exact supplied page opened; relevant sections read. | **yes** |
| 20 | <https://agentclientprotocol.com/protocol/v1/transports> | LIT-396; primary LIT-396 | Exact supplied page opened; relevant sections read. | **yes** |
| 21 | <https://agentclientprotocol.com/protocol/v1/schema> | LIT-397; primary LIT-397 | Exact supplied page opened; relevant sections read. | **partly** |
| 22 | <https://kiro.dev/docs/acp/> | LIT-398; primary LIT-397 | Web rendering read; direct HTML had no extractable body. | **partly** |
| 23 | <https://agentclientprotocol.com/protocol/v1/extensibility> | LIT-399; primary LIT-399 | Exact supplied page opened; relevant sections read. | **partly** |
| 24 | <https://github.com/archie-judd/agent-sandbox.nix> | LIT-400; primary LIT-400 | Exact supplied page opened; relevant sections read. | **partly** |
| 25 | <https://www.nodejs-security.com/learn/nodejs-runtime-security/nodejs-permissions-model> | LIT-401; primary LIT-448 | Exact supplied page opened; relevant sections read. | **partly** |
| 26 | <https://github.com/spaceraccoon/vulnerability-spoiler-alert/issues/116> | LIT-402; primary LIT-444 | Exact supplied page opened; relevant sections read. | **partly** |
| 27 | <https://nhimg.org/glossary/nodejs-experimental-permission-model/> | LIT-403; primary LIT-074 | Exact supplied page opened; relevant sections read. | **partly** |
| 28 | <https://nodejs.org/download/release/v21.7.1/docs/api/permissions.html> | LIT-404; primary LIT-404 | Exact supplied page opened; relevant sections read. | **yes** |
| 29 | <https://alwaysfurther.mintlify.app/cli/internals/seatbelt> | LIT-405; primary LIT-405 | Exact supplied page opened; relevant sections read. | **partly** |
| 30 | <https://developer.apple.com/forums/tags/app-sandbox> | LIT-406; primary LIT-086 | Exact supplied page opened; relevant sections read. | **no** |
| 31 | <https://wal.sh/research/agent-sandbox-practical-configs> | LIT-407; primary LIT-389 | Exact supplied page opened; relevant sections read. | **partly** |
| 32 | <https://mrinal.com/articles/agent-sandboxes/> | LIT-408; primary LIT-079 | Exact supplied page opened; relevant sections read. | **partly** |
| 33 | <https://www.npmjs.com/package/@carderne/sandbox-runtime> | LIT-409; primary LIT-389 | Supplied page blocked; registry metadata 200. Implementation not verified. | **partly** |
| 34 | <https://yeet.cx/topical-takes/best-ai-agent-tools-devops> | LIT-410; primary LIT-079 | Exact supplied page opened; relevant sections read. | **partly** |
| 35 | <https://pi.dev/packages/@oddsjam/pi-sandbox> | LIT-411; primary LIT-389 | Exact supplied page opened; relevant sections read. | **partly** |
| 36 | <https://medium.com/@Koukyosyumei/how-claude-code-and-codex-sandbox-untrusted-code-ba39b493046a> | LIT-412; primary LIT-078 | Web article read; direct HTTP 403. | **partly** |
| 37 | <https://pi.dev/packages/pi-plan-execute-auto?name=sub+agents&page=6> | LIT-413; primary LIT-078 | Web query failed; exact query URL direct HTTP 200, README read. | **partly** |
| 38 | <https://bxt.rs/blog/easy-sandboxing-on-linux-with-bubblewrap/> | LIT-414; primary LIT-078 | Exact supplied page opened; relevant sections read. | **partly** |
| 39 | <https://wiki.archlinux.org/title/Bubblewrap> | LIT-415; primary LIT-078 | Web anti-bot; direct HTTP 200, article read. | **partly** |
| 40 | <https://ofox.ai/blog/codex-windows-wsl-installation/> | LIT-416; primary LIT-439 | Exact supplied page opened; relevant sections read. | **partly** |
| 41 | <https://jonny-johnson.medium.com/a-deep-dive-into-codex-windows-sandbox-a2489bf4ae91> | LIT-417; primary LIT-439 | Web article read; direct HTTP 403. | **partly** |
| 42 | <https://code.claude.com/docs/en/sandbox-environments> | LIT-418; primary LIT-418 | Exact supplied page opened; relevant sections read. | **partly** |
| 43 | <https://github.com/anthropics/sandbox-runtime/issues/291> | LIT-419; primary LIT-452 | Exact supplied page opened; relevant sections read. | **partly** |
| 44 | <https://pypi.org/project/sandbox-runtime/> | LIT-420; primary LIT-389 | Exact supplied page opened; relevant sections read. | **partly** |
| 45 | <https://luca-becker.me/blog/cursor-sandboxing-leaks-secrets/> | LIT-421; primary LIT-440 | Exact supplied page opened; relevant sections read. | **partly** |
| 46 | <https://reverse.put.as/wp-content/uploads/2011/09/Apple-Sandbox-Guide-v1.0.pdf> | LIT-422; primary LIT-389 | PDF title/intro/profile sections read. | **partly** |
| 47 | <https://hn.nuxt.dev/item/47301085> | LIT-423; primary LIT-450 | Web and direct HTTP timeout; thread not read. | **not verifiable** |
| 48 | <https://repository.unikom.ac.id/45962/1/%5BMichael_Howard%2C_David_LeBlanc%2C_John_Viega%5D_24_Dea%28BookFi.org%29.pdf> | LIT-424; primary LIT-446 | Web follow-up timeout; direct PDF 200, selected pages read in memory. | **partly** |
| 49 | <https://github.com/microsoft/hve-core/issues/1017> | LIT-425; primary LIT-425 | Exact supplied page opened; relevant sections read. | **partly** |
| 50 | <https://www.reddit.com/r/OpenAI/comments/1v3t8cj/codex_on_windows_falls_back_to_the_unelevated/> | LIT-426; primary LIT-447 | Web thread read; direct HTML was a thin shell. | **no** |
| 51 | <https://github.com/openai/codex/issues/33356> | LIT-427; primary LIT-427 | Exact supplied page opened; relevant sections read. | **partly** |
| 52 | <https://linuxcommandlibrary.com/man/bwrap> | LIT-428; primary LIT-078 | Exact supplied page opened; relevant sections read. | **yes** |
| 53 | <https://medium.com/trukhinyuri/byteburst-8-three-agents-three-philosophies-1d88af1882b7> | LIT-429; primary LIT-389 | Web article read; direct HTTP 403. | **partly** |
| 54 | <https://www.skillsdirectory.com/skills/bg-szy-seatbelt-sandboxer> | LIT-430; primary LIT-430 | Web error; direct HTTP 200 and upstream skill read. | **partly** |
| 55 | <https://peps.python.org/pep-0723/> | LIT-431; primary LIT-431 | Exact supplied page opened; relevant sections read. | **yes** |
| 56 | <https://discuss.python.org/t/clarify-that-pep-723-inline-script-metadata-recognition-is-textual/108089> | LIT-432; primary LIT-434 | Exact supplied page opened; relevant sections read. | **yes** |
| 57 | <https://discuss.python.org/t/in-praise-of-pep-723/84039> | LIT-433; primary LIT-445 | Exact supplied page opened; relevant sections read. | **partly** |
| 58 | <https://packaging.python.org/en/latest/specifications/inline-script-metadata/> | LIT-434; primary LIT-434 | Exact supplied page opened; relevant sections read. | **yes** |
| 59 | <https://github.com/addyosmani/agent-skills/blob/main/skills/using-agent-skills/SKILL.md> | LIT-435; primary LIT-435 | Exact supplied page opened; relevant sections read. | **no** |
| 60 | <https://www.coddykit.com/courses/ai_agents_basic/security-policies-for-code-execution-5341492> | LIT-436; primary LIT-437 | Web lesson read; direct HTTP 403. | **partly** |
| 61 | <https://docs.python.org/3/library/ast.html> | LIT-437; primary LIT-437 | Exact supplied page opened; relevant sections read. | **yes** |

| Additional report URL | Identity | Open/read outcome | Support |
|---|---|---|---|
| <https://github.com/jarkkojs/landstrip> | LIT-452; redirects to <https://github.com/landstrip/landstrip> | Current README, platform choices and licensing read. | partly |
| <https://github.com/openai/codex> | LIT-451 | Public root/README read; exact windows-sandbox-rs internal name not resolved there. | partly |
| `https://research-tool.internal/schemas/tool-manifest-v1.json` | Illustrative schema identifier, not a publication | No public resolution attempted against a private hostname. No schema content is supplied. | not verifiable |

### Reused cited source records

#### LIT-060 — Agent Skills specification and overview

**Citation:** Agent Skills maintainers. *Specification* and *Agent Skills Overview*. Agent Skills, undated living format documentation; retrieved **2026-10-19**. **Identity: verified. Source support: partly.** URLs: [Specification](https://agentskills.io/specification), [Overview](https://agentskills.io/home). Cites **9 and 12**.

The specification defines the portable folder/frontmatter format and progressive disclosure. It recommends small instruction bodies and shallow reference chains. The report mostly follows it, but imports host-specific name restrictions and hard validation rules that the portable format does not impose. Evidence read: directory structure, fields, optional directories, disclosure and validation. New attribution: report sections 1, 4–6; claims 05–10, 15–17.

#### LIT-062 — Claude platform skill execution

**Citation:** Anthropic. *Agent Skills*. Claude Platform Docs, undated living documentation; retrieved **2026-10-19**. **Identity: verified. Source support: partly.** [Working URL](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview). Cite **14**.

The page explains filesystem-based skill loading and executing scripts without first loading their source. It also names Claude-specific reserved names and platform constraints. These are not universal guarantees of the open format or a local Node runtime. Evidence read: execution model and skill structure requirements. New attribution: sections 1 and 4, especially claims 06 and 10.

### New cited source records

Every record below was checked **2026-10-19**. “Evidence read” identifies the inspected portion, not an assertion that the whole site or repository was audited. A source paragraph summarizes that source; the separate attribution field states what the report claimed.

#### LIT-380 — Package Manager Sandboxing - Andrew Nesbitt

**Citation:** Andrew Nesbitt. *Package Manager Sandboxing - Andrew Nesbitt*. Andrew Nesbitt, 24 September 2026. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://nesbitt.io/2026/09/24/package-manager-sandboxing.html>. Citation **1**.

A maintainer survey separates code gating, confinement and declarative replacement. It links real package-manager changes and security incidents. The report combines different campaigns and adds DMW guarantees that this survey does not test.

**Report attribution:** Introduction; sections 2 and 4: approval fatigue, nx, Shai-Hulud, Homebrew fetch/install and IPC escapes. **Evidence read:** Article sections Agents and Primitives; primary follow-ups LIT-438–LIT-443.

#### LIT-381 — OpenAI Built Codex's Windows Sandbox the Hard Way

**Citation:** Humphrey Theodore K. Ng’ambi. *OpenAI Built Codex's Windows Sandbox the Hard Way*. Personal publication, 28 May 2026. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://humphreytheodore.com/writing/openai-codex-windows-sandbox-engineering-deep-dive>. Citation **2**.

The article summarizes OpenAI’s Windows sandbox design. It describes rejecting general developer workflows in AppContainer and using restricted tokens. It is commentary, with no benchmark for the report’s 15–50 ms process-start figure.

**Report attribution:** Section 2: Windows compatibility and startup cost. **Evidence read:** Web open timed out; direct public HTTP 200 recovered title, author, date and article summary. LIT-439 supplies original evidence.

#### LIT-382 — Codex Sandbox: 7 Critical Lessons For AI Agent Safety Today

**Citation:** Azmat (full name not established). *Codex Sandbox: 7 Critical Lessons For AI Agent Safety Today*. BinaryVerse AI, 14 May 2026. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://binaryverseai.com/codex-sandbox-windows-linux-wsl-ai-agent-safety/>. Citation **3**.

This secondary account describes the transition from an unelevated prototype to dedicated users and firewall controls. Its developer-workload argument is consistent with OpenAI. It does not establish that every Python tool fails in AppContainer.

**Report attribution:** Section 2: SID checks, advisory networking, elevated setup and AppContainer rejection. **Evidence read:** Sections 4–8; independently checked against LIT-439 and LIT-446.

#### LIT-383 — Claude Skills & Agent Skills Explained: SKILL.md vs MCP

**Citation:** Aleksei Aleinikov. *Claude Skills & Agent Skills Explained: SKILL.md vs MCP*. Personal publication, 1 October 2026. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://www.alekseialeinikov.com/en/blog/topics/ai/agent-skills-explained-skill-md-vs-mcp>. Citation **4**.

This guide distinguishes skills, MCP and repository instructions. It describes discovery budgets, paths and compaction behavior. Several detailed claims are now confirmed in official host docs. Its universal statements about routing and invisible skills need host-specific qualifications.

**Report attribution:** Section 1; sections 4–6: skill schema, discovery, 200 skills, symlinks, source-context and compaction survival. **Evidence read:** Progressive disclosure, discovery and supply-chain sections; LIT-060–LIT-064 rechecked.

#### LIT-384 — OS-Level Sandboxing: Kernel Isolation for AI Agents - DEV Community

**Citation:** Ugo Enyioha. *OS-Level Sandboxing: Kernel Isolation for AI Agents - DEV Community*. DEV Community, 10 March 2026. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://dev.to/uenyioha/os-level-sandboxing-kernel-isolation-for-ai-agents-3fdg>. Citation **5**.

The author proposes layered containment and a restrictiveness merge for an OpenCode-related design. The example ranks backends numerically and uses a maximum, with Boolean conjunction for networking. It is not a proved cross-platform capability lattice or a DMW implementation.

**Report attribution:** Sections 2, 4 and 7: kernel confinement, lattice, WASM and approval ledger. **Evidence read:** Architecture and Restrictiveness Lattice sections; author/date recovered from the public DEV article API. No formal proof or DMW benchmark.

#### LIT-385 — What OpenAI's Codex-on-Windows Sandbox Tells Us About the

**Citation:** Author not established; luaxe.dev. *What OpenAI's Codex-on-Windows Sandbox Tells Us About the*. Personal publication, 26 May 2026. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <http://www.luaxe.dev/blog/2026-05-26-what-openai-s-codex-on-windows-sandbox-tells-us-about-the-state-of-process-isola/>. Citation **6**.

This commentary describes the mismatch between open-ended developer tooling and existing Windows isolation options. It explains combining restricted tokens, jobs and network controls. It does not prove a universal impossibility of unprivileged Windows network confinement.

**Report attribution:** Section 2: Windows helper, jobs, private desktop and native compatibility. **Evidence read:** HTTP citation failed in web tool; direct HTTP 200 recovered article. Primary controls checked in LIT-439, LIT-446 and LIT-081.

#### LIT-386 — Claude Code is an operating system in miniature

**Citation:** Tom Johnson. *Claude Code is an operating system in miniature*. The Computer Science Book, 29 May 2026. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://thecomputersciencebook.com/posts/claude-code-os-in-miniature/>. Citation **7**.

The post interprets coding-harness behavior using OS concepts. It explicitly relies on a leaked-source mirror. It is useful explanatory context but cannot establish a supported vendor API or arbitrary native-package compatibility.

**Report attribution:** Sections 1–2 and review checklist: policy versus enforcement, environment and native Python. **Evidence read:** Article introduction and permission/sandbox discussion; technical conclusions use official SRT, Apple and kernel material instead.

#### LIT-387 — Claude Code Sandboxing | Build This Now

**Citation:** Build This Now. *Claude Code Sandboxing | Build This Now*. Build This Now, 16 February 2026. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://www.buildthisnow.com/blog/guide/setup/sandboxing-guide>. Citation **8**.

This setup guide explains filesystem and network restrictions for Claude Code. It supports evaluating a configured sandbox. It does not substantiate the report’s specific wheel-fetch command, runtime packaging or universal no-admin deployment.

**Report attribution:** Sections 2 and 4: installing sandbox-runtime and fetching dependencies. **Evidence read:** Guide body and setup sections; original implementation is LIT-389.

#### LIT-388 — Agent Client Protocol (ACP): The LSP for AI Coding Agents Explained

**Citation:** Marc Nuri. *Agent Client Protocol (ACP): The LSP for AI Coding Agents Explained*. Personal publication, 10 September 2025; updated 9 October 2026. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://blog.marcnuri.com/agent-client-protocol-acp-introduction>. Citation **10**.

The article correctly separates editor-to-agent ACP from agent-to-tool MCP. It lists native agents and adapters. These descriptions do not make MCP the only available tool path or turn callback negotiation into an OS boundary.

**Report attribution:** Section 1 and final synthesis: protocol direction, native agents, adapters and enforced mediation. **Evidence read:** How ACP works and ACP ecosystem; official ACP documents and organization were opened.

#### LIT-389 — GitHub - anthropics/sandbox-runtime

**Citation:** Anthropic and sandbox-runtime contributors. *GitHub - anthropics/sandbox-runtime*. GitHub, undated moving repository; retrieved 2026-10-19. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://github.com/anthropics/sandbox-runtime>. Citation **11**.

The implementation documents macOS Seatbelt, Linux bubblewrap plus proxy bridging and seccomp, and alpha Windows support with elevated one-time setup. Its current helper uses nested isolation and has explicit inherited-FD limits. None of this proves the report’s sample profiles enforce all declared limits.

**Report attribution:** Sections 2, 4 and 7: dual isolation, proxies, Windows helper, AF_UNIX and native execution. **Evidence read:** README platform requirements, Windows alpha, TLS termination, Unix socket restrictions and known limitations.

#### LIT-390 — Agent Skills | Microsoft Learn

**Citation:** Microsoft; contributor metadata handle SergeyMenshykh. *Agent Skills | Microsoft Learn*. Microsoft Learn, undated living documentation; retrieved 2026-10-19. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://learn.microsoft.com/en-us/agent-framework/agents/skills>. Citation **13**.

The page documents progressive skill loading for .NET, Python and Go. Default resource/script filters and two-level search are configurable. It explicitly warns that demonstration script runners need production sandboxing, validation and resource limits.

**Report attribution:** Section 1: AgentSkillsProvider, SearchDepth=2 and extensions; sections 4–6: validator and universal nesting rules. **Evidence read:** File-based skills, default filters, Go provider and runner warning. Search depth is not a universal format restriction.

#### LIT-391 — OpenAI Codex CLI -- Sandbox Analysis Report - Agent Safehouse

**Citation:** Agent Safehouse maintainers; individual byline not shown. *OpenAI Codex CLI -- Sandbox Analysis Report - Agent Safehouse*. Agent Safehouse, analysis dated 12 February 2026; stated commit 26d9bddc52f88d9c88f5dd3740b65f675b7eac42. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://agent-safehouse.dev/docs/agent-investigations/codex>. Citation **15**.

This third-party analysis names a Codex source commit and sandbox-related environment markers. It is a snapshot, not a timeless statement of Codex behavior. Environment markers describe sandbox state; they do not create confinement.

**Report attribution:** Sections 1–2 and review checklist: CODEX_SANDBOX, Seatbelt path and protected configuration. **Evidence read:** Analysis header and sandbox/environment sections. No local Codex state or credentials were inspected.

#### LIT-392 — Sandboxing AI agents on Upsun

**Citation:** Upsun Developer; individual byline not established. *Sandboxing AI agents on Upsun*. Upsun Developer, displayed modification 29 April 2026. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://developer.upsun.com/posts/tutorials/sandboxing-ai-agents-on-upsun>. Citation **16**.

The tutorial demonstrates in-container layering and secret-environment removal. It discusses constrained namespace setup and weaker nested sandbox settings. Host visibility here means visibility relative to the outer container namespace, not necessarily the physical machine.

**Report attribution:** Sections 1–4: environment scrubbing, weaker nested mode and visible /proc. **Evidence read:** What needs protecting and agent sandbox sections; SRT README checked independently.

#### LIT-393 — Agent Client Protocol (ACP)

**Citation:** Agent Client Protocol contributors. *Agent Client Protocol (ACP) - GitHub*. GitHub organization, undated living catalog; retrieved 2026-10-19. **Identity: verified. Source support: yes. Checked: 2026-10-19.** Working evidence URL: <https://github.com/agentclientprotocol>. Citation **17**.

The organization hosts ACP protocol repositories, SDKs and agent adapters. It verifies that the named adapter projects exist. An organization listing alone does not establish the methods implemented by a particular installed adapter release.

**Report attribution:** Section 1: protocol origin and adapter availability. **Evidence read:** Organization repository list, including claude-agent-acp and codex-acp.

#### LIT-394 — Agent Client Protocol Overview — ACPex v0.1.1 - Hexdocs

**Citation:** ACPex contributors; individual guide author not established. *Agent Client Protocol Overview — ACPex v0.1.1 - Hexdocs*. HexDocs, ACPex v0.1.1, undated; retrieved 2026-10-19. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://acpex.hexdocs.pm/protocol_overview.html>. Citation **18**.

This package guide explains ACP in Elixir terms. Some example field shapes differ from the current official schema. It is documentation for a binding, so wire-level requirements must be taken from the negotiated official protocol revision.

**Report attribution:** Section 1: initialize, session lifecycle, streamed updates and cancellation. **Evidence read:** Exact URL redirected to acpex.hexdocs.pm/protocol_overview.html; connection and session examples read.

#### LIT-395 — Overview - Agent Client Protocol

**Citation:** Agent Client Protocol contributors. *Overview - Agent Client Protocol*. Agent Client Protocol, v1 living specification; retrieved 2026-10-19. **Identity: verified. Source support: yes. Checked: 2026-10-19.** Working evidence URL: <https://agentclientprotocol.com/protocol/v1/overview>. Citation **19**.

The overview defines bidirectional agent/client methods and notifications. File paths are absolute and line numbers start at one. It describes communication responsibilities, without restricting what an agent subprocess can do through its own OS authority.

**Report attribution:** Section 1: ACP roles, lifecycle and argument conventions. **Evidence read:** Argument requirements, protocol overview and error handling.

#### LIT-396 — Transports - Agent Client Protocol

**Citation:** Agent Client Protocol contributors. *Transports - Agent Client Protocol*. Agent Client Protocol, v1 living specification; retrieved 2026-10-19. **Identity: verified. Source support: yes. Checked: 2026-10-19.** Working evidence URL: <https://agentclientprotocol.com/protocol/v1/transports>. Citation **20**.

The transport specification requires UTF-8 JSON-RPC messages separated by newlines and reserves stdout for protocol traffic. Logging can use stderr. Escaped newline characters inside JSON strings are distinct from raw newline framing.

**Report attribution:** Section 1: stdio framing, child-agent direction and diagnostics. **Evidence read:** stdio transport requirements read.

#### LIT-397 — Schema - Agent Client Protocol

**Citation:** Agent Client Protocol contributors. *Schema - Agent Client Protocol*. Agent Client Protocol, v1 living schema; retrieved 2026-10-19. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://agentclientprotocol.com/protocol/v1/schema>. Citation **21**.

The schema defines initialize, client filesystem/terminal capabilities and session methods. Load uses loadSession; resume and close use their own sessionCapabilities. Compaction notifications need the client’s advertised compaction support. These are negotiated protocol facts.

**Report attribution:** Section 1: initialization, fs callbacks, MCP servers, load/resume/close, resource blocks, thought/plan/compaction updates and cancellation. **Evidence read:** InitializeRequest, AgentCapabilities, ClientCapabilities, LoadSessionRequest, CloseSession and compaction update definitions.

#### LIT-398 — ACP integrations - Features - Docs - Kiro

**Citation:** Amazon Web Services / Kiro. *ACP integrations - Features - Docs - Kiro*. Kiro documentation, undated living page; retrieved 2026-10-19. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://kiro.dev/docs/acp/>. Citation **22**.

Kiro documents its ACP integration and supported client-facing behavior. It can corroborate an implementation’s use of callbacks and permissions. It cannot establish universal confinement or preservation rules for every ACP host.

**Report attribution:** Section 1: callback policy and metadata extensions. **Evidence read:** Exact web page opened; direct HTML extraction was empty. Only rendered documentation evidence is used, with official ACP normative text taking precedence.

#### LIT-399 — Extensibility - Agent Client Protocol

**Citation:** Agent Client Protocol contributors. *Extensibility - Agent Client Protocol*. Agent Client Protocol, v1 living specification; retrieved 2026-10-19. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://agentclientprotocol.com/protocol/v1/extensibility>. Citation **23**.

The extension mechanism allows metadata on types that define _meta and underscore-prefixed custom methods. Unknown custom requests receive method-not-found behavior. It does not require arbitrary metadata to survive storage, compaction or every adapter.

**Report attribution:** Section 1: traceparent, hashes, _research/tool_audit and -32601. **Evidence read:** The _meta Field and Custom Requests sections.

#### LIT-400 — GitHub - archie-judd/agent-sandbox.nix: Lightweight and declarative

**Citation:** Archie Judd and agent-sandbox.nix contributors. *GitHub - archie-judd/agent-sandbox.nix: Lightweight and declarative*. GitHub, undated moving repository; retrieved 2026-10-19. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://github.com/archie-judd/agent-sandbox.nix>. Citation **24**.

This Nix wrapper documents workspace permissions, optional domain access and Unix socket/host-port controls. It demonstrates one configurable Linux/macOS policy. Its presence does not verify support on every macOS build or that broad read allowances protect every secret.

**Report attribution:** Section 2 and review checklist: Seatbelt, Unix sockets, loopback and credential masking. **Evidence read:** README allowed access, network and Unix socket options, plus security scope.

#### LIT-401 — Enable Node.js Permission Model

**Citation:** Learn Node.js Security maintainers; individual byline not shown. *Enable Node.js Permission Model*. Learn Node.js Security, undated living guide; retrieved 2026-10-19. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://www.nodejs-security.com/learn/nodejs-runtime-security/nodejs-permissions-model>. Citation **25**.

The guide distinguishes experimental Node 22.12 behavior from the later --permission flag. It warns about bypasses. Its examples reverse the official filesystem flag word order, so the exact Node CLI reference is needed.

**Report attribution:** Section 2: v22.12+ flag/version, permissions, bypasses and <5 ms overhead. **Evidence read:** Guide note and examples; frozen official Node 22.12 and current Node docs rechecked.

#### LIT-402 — [Vulnerability] nodejs/node: Permission Model Bypass #116

**Citation:** spaceraccoon repository; github-actions issue, with later owner analysis. *[Vulnerability] nodejs/node: Permission Model Bypass #116 - GitHub*. GitHub issue #116, 24 March 2026; owner analysis 16 May 2026. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://github.com/spaceraccoon/vulnerability-spoiler-alert/issues/116>. Citation **26**.

This third-party tracker describes missing fs/promises checks and links a real Node patch. It is not itself a Node security advisory. The upstream patch verifies the historical correction, without showing that an installed patched runtime remains vulnerable.

**Report attribution:** Section 2: historical fs/promises bypass. **Evidence read:** Issue description and linked upstream commit LIT-444; no exploit was executed.

#### LIT-403 — What Is Node.js Experimental Permission Model? Definition

**Citation:** NHI Management Group; individual byline not established. *What Is Node.js Experimental Permission Model? Definition*. nhimg.org glossary, undated living page; retrieved 2026-10-19. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://nhimg.org/glossary/nodejs-experimental-permission-model/>. Citation **27**.

This glossary describes the Node permission model as an API access control. It is tertiary explanatory material. Release-specific security guarantees and CLI syntax come from the official Node documentation.

**Report attribution:** Section 2: permission model limitations. **Evidence read:** Definition and runtime-security discussion; no benchmark or security evaluation.

#### LIT-404 — Permissions | Node.js v21.7.1 Documentation

**Citation:** Node.js contributors / OpenJS Foundation. *Permissions | Node.js v21.7.1 Documentation*. Node.js v21.7.1 release documentation, 2024; retrieved 2026-10-19. **Identity: verified. Source support: yes. Checked: 2026-10-19.** Working evidence URL: <https://nodejs.org/download/release/v21.7.1/docs/api/permissions.html>. Citation **28**.

The frozen documentation describes the experimental permission model and warns that child processes are not constrained by the parent’s runtime permissions. This supports the boundary warning for that release, not a current-version feature inventory.

**Report attribution:** Section 2: native subprocesses leave the Node API-permission boundary. **Evidence read:** Permission Model constraints and child-process warnings.

#### LIT-405 — macOS Seatbelt - Nono Docs

**Citation:** Always Further / nono contributors. *macOS Seatbelt - Nono Docs*. Nono Docs, undated living documentation; retrieved 2026-10-19. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://alwaysfurther.mintlify.app/cli/internals/seatbelt>. Citation **29**.

Nono documents its use of private Seatbelt APIs, generated profiles, inheritance and metadata-versus-content rules. The page acknowledges private API use. This is original implementation documentation, not an Apple support commitment or proof of the report’s copied profile.

**Report attribution:** Section 2: Seatbelt profiles, file-map-executable, metadata discovery and inherited restrictions. **Evidence read:** What is Seatbelt, generated profile and macOS-specific considerations.

#### LIT-406 — App Sandbox | Apple Developer Forums

**Citation:** Apple Developer Forums participants. *App Sandbox | Apple Developer Forums*. Apple forum tag index, undated living index; retrieved 2026-10-19. **Identity: verified. Source support: no. Checked: 2026-10-19.** Working evidence URL: <https://developer.apple.com/forums/tags/app-sandbox>. Citation **30**.

The supplied URL is a changing index of App Sandbox discussions. It is not the specific Apple statement about sandbox-exec deprecation and does not establish a macOS 27 beta availability guarantee. The identifiable Apple staff statement is separately reused as LIT-086.

**Report attribution:** Section 2: deprecation, API replacement and OS availability. **Evidence read:** Tag index opened; primary staff thread LIT-086 independently opened.

#### LIT-407 — Practical Agent Sandbox Configurations: FreeBSD Jails and macOS

**Citation:** Jason Walsh. *Practical Agent Sandbox Configurations: FreeBSD Jails and macOS*. wal.sh research notes, 19 June 2026. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://wal.sh/research/agent-sandbox-practical-configs/>. Citation **31**.

The runbook labels configurations as verified or documented for particular personal FreeBSD/macOS environments. Those labels are author reports, not DMW validation. It supports concrete policy examples, without proving universal CPython compatibility or beta availability.

**Report attribution:** Section 2: Seatbelt native libraries and OS support. **Evidence read:** Scope, boundary and Seatbelt configuration sections; no local commands executed.

#### LIT-408 — Agent Sandboxes, how to create millions of them - Mrinal Wadhwa

**Citation:** Mrinal Wadhwa. *Agent Sandboxes, how to create millions of them - Mrinal Wadhwa*. mrinal.com, February 2026. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://mrinal.com/articles/agent-sandboxes/>. Citation **32**.

The article explains lightweight agent sandboxes and Landlock code. Its large-scale product narrative is not a benchmark of DMW’s three-platform connector. The report’s exact per-backend and hydration latencies were not found as reproducible measurements.

**Report attribution:** Sections 2, 5 and 7: startup costs, Landlock behavior and sub-30 ms warm starts. **Evidence read:** Article body and Landlock sample; search for ms did not locate the report’s timing evidence.

#### LIT-409 — carderne/sandbox-runtime

**Citation:** carderne fork maintainers; package metadata names Anthropic PBC. *carderne/sandbox-runtime - NPM*. npm, @carderne/sandbox-runtime 0.0.76 in registry when checked; retrieved 2026-10-19. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://registry.npmjs.org/@carderne%2fsandbox-runtime/latest>. Citation **33**.

The scoped package exists and points to carderne/sandbox-runtime. This is a fork identity, distinct from Anthropic’s official package. Metadata and a working registry endpoint do not verify the report’s Windows implementation claims.

**Report attribution:** Section 2: cross-platform runtime, proxy and Windows helper. **Evidence read:** Supplied npm page blocked (403); public registry metadata 200 verified name, version and repository. Implementation evidence uses LIT-389 instead.

#### LIT-410 — Best AI Agent Tools for DevOps on Linux in 2026 - yeet

**Citation:** Necco Ceresani. *Best AI Agent Tools for DevOps on Linux in 2026 - yeet*. yeet, 17 September 2026. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://yeet.cx/topical-takes/best-ai-agent-tools-devops>. Citation **34**.

This vendor comparison separates enforcement and observability tools. It helps identify Landlock and bubblewrap options. It is not the canonical kernel specification; the report’s assertion that Landlock has no native audit records is outdated against the opened current kernel documentation.

**Report attribution:** Section 2: Landlock/bubblewrap deployment, fallback, no audit log and runtime rankings. **Evidence read:** Comparison and platform-requirement sections; LIT-079 and LIT-449 provide primary checks.

#### LIT-411 — oddsjam/pi-sandbox — Packages - Pi coding agent

**Citation:** zackify / oddsjam maintainers. *oddsjam/pi-sandbox — Packages - Pi coding agent*. Pi package catalog, @oddsjam/pi-sandbox v0.1.2, published 12 May 2026. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://pi.dev/packages/@oddsjam/pi-sandbox>. Citation **35**.

The package exposes a sandbox configuration UI and delegates Bash restrictions to sandbox-runtime. It documents its own read/write paths and approval callbacks. An empty domain list can prompt here, so it is not automatically the report’s immutable deny policy.

**Report attribution:** Sections 2 and 5: SRT helpers, deny/read/write policy and proxy bridging. **Evidence read:** Package README, default policy and permission prompts; source repository linked but not treated as executed evidence.

#### LIT-412 — How Claude Code and Codex Sandbox Untrusted Code

**Citation:** Hideaki Takahashi. *How Claude Code and Codex Sandbox Untrusted Code - Medium*. Medium, 27 June 2026. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://medium.com/@Koukyosyumei/how-claude-code-and-codex-sandbox-untrusted-code-ba39b493046a>. Citation **36**.

This comparison explains namespaces, bubblewrap, seccomp and agent-specific policies. It distinguishes resource limits from filesystem and networking. It is a secondary account and cannot establish the report’s universal startup timings or a ready DMW sandbox.

**Report attribution:** Sections 2 and 4: namespaces, native libraries, environment baseline and offline tests. **Evidence read:** Web extraction read primitives and policy sections; direct HTTP was blocked by Cloudflare.

#### LIT-413 — pi-plan-execute-auto — Packages - Pi coding agent

**Citation:** f4te96 / ZyqAlwaysCool. *pi-plan-execute-auto — Packages - Pi coding agent*. Pi package catalog, pi-plan-execute-auto v0.2.2, published 16 October 2026. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://pi.dev/packages/pi-plan-execute-auto?name=sub+agents&page=6>. Citation **37**.

The package describes separate execution/review workspaces and trusted OS providers. It fails closed when self-tests fail, while preserving ordinary agent networking. It does not show that every SRT deployment needs its exact binary dependencies.

**Report attribution:** Section 2: Linux/WSL support and bwrap/socat/rg prerequisites. **Evidence read:** Supplied query URL failed in web tool; exact URL direct HTTP 200 recovered package README and version.

#### LIT-414 — Easy Sandboxing on Linux with Bubblewrap

**Citation:** Ivan Molodetskikh. *Easy Sandboxing on Linux with Bubblewrap*. Personal publication, 9 August 2026. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://bxt.rs/blog/easy-sandboxing-on-linux-with-bubblewrap/>. Citation **38**.

This original tutorial builds a configurable bubblewrap wrapper using host binds and overlays. Its sample defaults retain the environment and configurable networking. It demonstrates primitives, not the report’s stronger empty-environment/offline defaults.

**Report attribution:** Section 2: unprivileged bwrap command, native interpreter binds and environment. **Evidence read:** Article and sample wrapper; environment warning and bind/overlay sections.

#### LIT-415 — Bubblewrap - ArchWiki

**Citation:** ArchWiki contributors. *Bubblewrap - ArchWiki*. ArchWiki, undated living page; retrieved 2026-10-19. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://wiki.archlinux.org/title/Bubblewrap>. Citation **39**.

The wiki describes namespaces and seccomp and warns that bubblewrap is a building block rather than a complete safe policy. Kernel/user-namespace prerequisites matter. Exact release history was checked upstream, because this is community documentation.

**Report attribution:** Section 2: namespace capabilities, hardening and setuid removal. **Evidence read:** Web tool returned an anti-bot page; direct public HTTP 200 recovered the article. Primary README and release are LIT-078/LIT-449.

#### LIT-416 — Codex CLI on Windows 2026: Native vs WSL2 Install Guide - Ofox AI

**Citation:** Ofox.ai. *Codex CLI on Windows 2026: Native vs WSL2 Install Guide - Ofox AI*. Ofox AI, 17 May 2026; updated 9 September 2026. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://ofox.ai/blog/codex-windows-wsl-installation/>. Citation **40**.

The install guide compares native Windows and WSL. Its introduction calls the native sandbox AppContainer while a later table describes ACLs and sandbox users. This internal inconsistency makes it unsuitable for deciding the Windows architecture.

**Report attribution:** Section 2: WSL setup, unelevated limits and required elevation. **Evidence read:** Introduction and sandbox comparison; OpenAI’s original engineering post takes precedence.

#### LIT-417 — A Deep Dive into Codex Windows Sandbox

**Citation:** Jonathan Johnson. *A Deep Dive into Codex Windows Sandbox - Medium*. Medium, 21 May 2026. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://jonny-johnson.medium.com/a-deep-dive-into-codex-windows-sandbox-a2489bf4ae91>. Citation **41**.

The author examines the elevated Codex sandbox using users, tokens, ACLs, pipes and firewall auditing. This is a version-sensitive technical investigation. It supports the multi-layer shape, without proving compatibility for DMW’s package set or the report’s startup estimates.

**Report attribution:** Section 2: Windows identity, WFP and restricted-token helper. **Evidence read:** Setup, Users, Restricted Tokens and Firewall/WFP sections via web extraction; direct HTTP blocked.

#### LIT-418 — Choose a sandbox environment - Claude Code Docs

**Citation:** Anthropic. *Choose a sandbox environment - Claude Code Docs*. Claude Code Docs, undated living documentation; retrieved 2026-10-19. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://code.claude.com/docs/en/sandbox-environments>. Citation **42**.

The page compares local and managed sandbox environments. It describes process wrapping and credential-aware networking. Product environment choices do not ensure that every bundled script reaches DMW’s approved MCP path.

**Report attribution:** Section 2: integrating sandbox-runtime and network boundary. **Evidence read:** Sandbox environment comparison; primary runtime README independently checked.

#### LIT-419 — Landstrip sandbox — Issue #291 — anthropics/sandbox-runtime

**Citation:** @jarkkojs (full name not established in the opened issue) and participants. *Landstrip sandbox — Issue #291 — anthropics/sandbox-runtime - GitHub*. GitHub issue #291, opened 1 June 2026; updated 7 June 2026. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://github.com/anthropics/sandbox-runtime/issues/291>. Citation **43**.

The proposal describes Landstrip as a replacement backend using Landlock, Seatbelt and LPAC AppContainer. It is an open issue, not proof that official SRT adopted it. Current upstream packaging and backend choices are separately recorded under LIT-452.

**Report attribution:** Sections 2 and 7: drop-in replacement and universal Windows restricted-token stack. **Evidence read:** Issue body and status; repository URL redirected to landstrip/landstrip.

#### LIT-420 — sandbox-runtime - PyPI

**Citation:** sandbox-runtime Python package maintainers; individual author not established. *sandbox-runtime - PyPI*. PyPI, sandbox-runtime v0.2.0; release date not established; retrieved 2026-10-19. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://pypi.org/project/sandbox-runtime/>. Citation **44**.

This Python implementation mirrors Anthropic’s TypeScript runtime. It is a distinct package and implementation. Its README supports platform examples and configuration, but should not silently inherit the official implementation’s current Windows behavior.

**Report attribution:** Section 2: filesystem/network options, nested sandbox and TLS limits. **Evidence read:** PyPI description, platform features and configuration sections.

#### LIT-421 — The State of Cursor, November 2025: When Sandboxing Leaks Your

**Citation:** Luca Becker. *The State of Cursor, November 2025: When Sandboxing Leaks Your*. Personal publication, 4 November 2025; update 5 November 2025. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://luca-becker.me/blog/cursor-sandboxing-leaks-secrets/>. Citation **45**.

The author reports credential exposure under a Cursor configuration and supplies mitigation hooks and examples. This illustrates that read access plus network access can leak secrets despite a sandbox. It is a historical case, not a current universal Cursor defect.

**Report attribution:** Sections 2 and 4: credential visibility and configuration persistence. **Evidence read:** Article’s credential exposure explanation and example policies. Nothing was run against a user profile.

#### LIT-422 — Apple Sandbox Guide v1.0 - Reverse Engineering

**Citation:** fG! (@osxreverser); full name not established from the document. *Apple Sandbox Guide v1.0 - Reverse Engineering*. reverse.put.as, Apple’s Sandbox Guide v1.0, 13 September 2011. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://reverse.put.as/wp-content/uploads/2011/09/Apple-Sandbox-Guide-v1.0.pdf>. Citation **46**.

This independent reverse-engineering guide covers Snow Leopard 10.6.8 operations and profiles. It explicitly says the mechanism is private and subject to change. It is not an Apple-authored specification and cannot verify 2026 OS support.

**Report attribution:** Section 2 and example profiles: sandbox-exec, Scheme syntax, operations and filters. **Evidence read:** 48-page PDF opened; title/intro, implementation and custom-profile sections read. No downloaded file saved.

#### LIT-423 — Agent Safehouse — macOS-native sandboxing for local agents

**Citation:** HN mirror participants; exact thread identity not recovered. *Agent Safehouse — macOS-native sandboxing for local agents*. hn.nuxt.dev item 47301085, date not verified. **Identity: unresolved exact thread. Source support: not verifiable. Checked: 2026-10-19.** Attempted URL: <https://hn.nuxt.dev/item/47301085>. Citation **47**.

The supplied mirror timed out in both web and direct HTTP retrieval. The linked title suggests Agent Safehouse, whose original product page is real, but that does not recover this discussion or its precise claims.

**Report attribution:** Section 2: App Sandbox limits, Seatbelt survival, tmpfs and environment guidance. **Evidence read:** Exact cited URL unavailable. LIT-450 identifies the likely product only; it is not a recovered thread.

#### LIT-424 — 24 Deadly Sins of Software Security - Repository UNIKOM

**Citation:** Michael Howard, David LeBlanc and John Viega. *24 Deadly Sins of Software Security - Repository UNIKOM*. McGraw-Hill, copyright 2010; 24 Deadly Sins of Software Security: Programming Flaws and How to Fix Them. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://repository.unikom.ac.id/45962/1/%5BMichael_Howard%2C_David_LeBlanc%2C_John_Viega%5D_24_Dea%28BookFi.org%29.pdf>. Citation **48**.

The book recommends least privilege and lists restricted tokens, private desktops and jobs as Windows mobile-code controls. It predates current Codex and modern Windows packaging. It corroborates the API ideas, not a current product’s exact flags or startup performance.

**Report attribution:** Section 2: CreateRestrictedToken, private desktop and job-object restrictions. **Evidence read:** 433-page PDF metadata/title/copyright read in memory. Relevant printed discussion found on PDF pages 289, 310–311 and 313; not all pages read.

#### LIT-425 — importlib code execution in build_deck.py content-extra.py loading

**Citation:** Bill Berry (@WilliamBerryiii) and Microsoft hve-core contributors. *importlib code execution in build_deck.py content-extra.py loading*. GitHub issue #1017, 13 March 2026; closed 15 March 2026 through #1027. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://github.com/microsoft/hve-core/issues/1017>. Citation **49**.

The issue describes an AST allowlist and restricted builtins for PowerPoint content-extra scripts, including a trusted opt-out. This is a concrete narrow validator pattern. It does not establish a general Python security sandbox or no-network guarantee.

**Report attribution:** Section 4 and final synthesis: blocked imports, builtins, reflection and production gate. **Evidence read:** Issue acceptance criteria, implementation details and test coverage. No tests or code executed.

#### LIT-426 — Codex on Windows falls back to the unelevated sandbox - Reddit

**Citation:** Reddit r/OpenAI participants; author handle not established. *Codex on Windows falls back to the unelevated sandbox - Reddit*. Reddit thread 1v3t8cj, undated in evidence read; retrieved 2026-10-19. **Identity: verified. Source support: no. Checked: 2026-10-19.** Working evidence URL: <https://www.reddit.com/r/OpenAI/comments/1v3t8cj/codex_on_windows_falls_back_to_the_unelevated/>. Citation **50**.

The thread reports unelevated fallback, EPERM and child-process problems. Searches of the opened text found neither NTFS nor exFAT. It does not substantiate the report’s blanket non-NTFS and network-drive statement.

**Report attribution:** Section 2: split writable roots fail on FAT32/exFAT or network drives. **Evidence read:** Web thread opened; direct HTTP returned a thin Reddit shell. Filesystem feature support was checked separately in LIT-447.

#### LIT-427 — Windows: sandboxed exec leaks 3—5 lsass handles per command

**Citation:** Codex issue #33356 participants, including jrf1001; full names not established. *Windows: sandboxed exec leaks 3—5 lsass handles per command*. GitHub issue #33356, 2026 discussion; open when checked. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://github.com/openai/codex/issues/33356>. Citation **51**.

Participants report LSASS handle accumulation during repeated sandboxed commands. A later analysis explicitly says process/thread handles are closed and limits the suspected cause to a logon/cleanup path. Reports and hypotheses must not become a confirmed root cause.

**Report attribution:** Section 2: 3–5 leaked handles and a claimed deterministic handle-release fix. **Evidence read:** Issue body and 9 August follow-up; no reproduction or endpoint measurements performed.

#### LIT-428 — bwrap man - Linux Command Library

**Citation:** Linux Command Library contributors. *bwrap man - Linux Command Library*. Linux Command Library, undated living manual summary; retrieved 2026-10-19. **Identity: verified. Source support: yes. Checked: 2026-10-19.** Working evidence URL: <https://linuxcommandlibrary.com/man/bwrap>. Citation **52**.

The manual summary describes read-only binds, namespaces, process lifetime flags and optional seccomp. It supports the existence and general meanings of bwrap options. A safe executable policy still needs the upstream implementation and actual deployment tests.

**Report attribution:** Section 2 and Linux example: bwrap options and namespace confinement. **Evidence read:** Synopsis, parameters and caveats; upstream README/release checked independently.

#### LIT-429 — ByteBurst #8: Three Agents, Three Philosophies | by Yuri Trukhin

**Citation:** Yuri Trukhin. *ByteBurst #8: Three Agents, Three Philosophies | by Yuri Trukhin*. Medium, 31 March 2026. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://medium.com/trukhinyuri/byteburst-8-three-agents-three-philosophies-1d88af1882b7>. Citation **53**.

This broad architecture comparison discusses agent loops, tools and security layers. It is secondary and includes inferred internals. It cannot by itself validate a stable Seatbelt API or the report’s minimal profile.

**Report attribution:** Section 2: Scheme profile construction and harness architecture. **Evidence read:** Article metadata and sandbox/security sections via web extraction; direct HTTP blocked.

#### LIT-430 — Seatbelt Sandboxer (Grade B) - Claude Skill - Skills Directory

**Citation:** bg-szy / TOP-SKILLS maintainers; Skills Directory index. *Seatbelt Sandboxer (Grade B) - Claude Skill - Skills Directory*. GitHub skill, undated moving master; directory scan 8 September 2026; retrieved 2026-10-19. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://www.skillsdirectory.com/skills/bg-szy-seatbelt-sandboxer>. Citation **54**.

The upstream skill advises deny-first profiling and empirical functional checks. It is an instruction artifact, not a verified OS specification. Its directory grade is a scanner label and has no bearing on DMW safety.

**Report attribution:** Section 2: process-exec/fork, metadata discovery, file-map-executable and least-privilege profile. **Evidence read:** Directory direct HTTP 200 after web failure; exact upstream raw SKILL.md opened and relevant profile instructions read.

#### LIT-431 — PEP 723 — Inline script metadata - Python Enhancement Proposals

**Citation:** Ofek Lev; sponsor Adam Turner; delegate Brett Cannon. *PEP 723 — Inline script metadata - Python Enhancement Proposals*. Python Enhancement Proposals, PEP 723; created 4 August 2023; accepted 8 January 2024; Final. **Identity: verified. Source support: yes. Checked: 2026-10-19.** Working evidence URL: <https://peps.python.org/pep-0723/>. Citation **55**.

PEP 723 defines inline script metadata and tool configuration for single-file Python scripts. The document now points to the PyPA specification as canonical. It does not standardize uv’s lock format, sandboxing or a first-line-only rule.

**Report attribution:** Sections 3–4: Final PEP 723 and inline dependency/runtime metadata. **Evidence read:** PEP header, specification, reference implementation and security implications.

#### LIT-432 — Clarify that PEP 723 inline script metadata recognition is textual

**Citation:** Zsolt Dollenstein and Paul Moore. *Clarify that PEP 723 inline script metadata recognition is textual*. Discussions on Python.org, 8–12 July 2026. **Identity: verified. Source support: yes. Checked: 2026-10-19.** Working evidence URL: <https://discuss.python.org/t/clarify-that-pep-723-inline-script-metadata-recognition-is-textual/108089>. Citation **56**.

The discussion identifies a real textual-versus-AST parser difference among uv, pipx and Pex. Moore rejects mandating the regex as the sole definition and proposes leaving embedded-string behavior tool-dependent. The current canonical text includes that qualification.

**Report attribution:** Section 3: multiline-string ambiguity and proposed validation. **Evidence read:** All three discussion posts read; linked current PyPA specification also read.

#### LIT-433 — In Praise of PEP 723 - User Feedback - Discussions on Python.org

**Citation:** Sam Weber and discussion participants. *In Praise of PEP 723 - User Feedback - Discussions on Python.org*. Discussions on Python.org, opened 11 March 2025. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://discuss.python.org/t/in-praise-of-pep-723/84039>. Citation **57**.

The thread demonstrates PEP 723 with uv’s exclude-newer setting and reports user experience. It does not define lockfile semantics or promise identical cross-platform execution. Official uv documentation verifies the commands separately.

**Report attribution:** Sections 3–4: exclude-newer, script lockfiles, offline and binary-only installation. **Evidence read:** Opening example and replies; command semantics checked in LIT-445.

#### LIT-434 — Inline script metadata - Python Packaging User Guide

**Citation:** Python Packaging Authority contributors; format originally by Ofek Lev. *Inline script metadata - Python Packaging User Guide*. Python Packaging User Guide, undated living specification; retrieved 2026-10-19. **Identity: verified. Source support: yes. Checked: 2026-10-19.** Working evidence URL: <https://packaging.python.org/en/latest/specifications/inline-script-metadata/>. Citation **58**.

The canonical spec defines top-level metadata blocks, duplicate-type errors and supported fields. The prose takes precedence over the optional regex. Metadata-looking text within another Python construct is explicitly tool-dependent.

**Report attribution:** Section 3: PEP 723 syntax, regex and parser ambiguity. **Evidence read:** Specification and reference implementation, including current multiline-string note.

#### LIT-435 — Using Agent Skills - addyosmani

**Citation:** Addy Osmani and agent-skills contributors. *Using Agent Skills - addyosmani - GitHub*. GitHub, using-agent-skills/SKILL.md, undated moving main; retrieved 2026-10-19. **Identity: verified. Source support: no. Checked: 2026-10-19.** Working evidence URL: <https://github.com/addyosmani/agent-skills/blob/main/skills/using-agent-skills/SKILL.md>. Citation **59**.

The exact file is a meta-skill for choosing engineering workflow skills by phase. It lists discovery and invocation guidance. It is not an empirical study of agents producing 1,000 versus 100 lines or silently changing unrelated code.

**Report attribution:** Section 4 and checklist: engineering drift, simplicity and verification claims. **Evidence read:** Exact GitHub file text read; it does not contain the report’s empirical attribution.

#### LIT-436 — Security Policies for Code Execution — AI Agents | CoddyKit

**Citation:** CoddyKit; individual author not shown. *Security Policies for Code Execution — AI Agents | CoddyKit*. CoddyKit course, undated living lesson; retrieved 2026-10-19. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://www.coddykit.com/courses/ai_agents_basic/security-policies-for-code-execution-5341492>. Citation **60**.

The lesson presents AST import and dangerous-call checks alongside container/resource controls. It explicitly labels AST scanning defense in depth rather than a replacement for OS restrictions. The report’s claim that it eliminates injection overstates this source.

**Report attribution:** Sections 4 and 7: static import and dangerous-call validation. **Evidence read:** Web extraction read AST and output-limit sections; direct HTTP 403. Technical guarantees use Python docs and OS sources.

#### LIT-437 — ast — Abstract syntax trees — Python 3.15.0 documentation

**Citation:** Python Software Foundation / CPython documentation contributors. *ast — Abstract syntax trees — Python 3.15.0 documentation*. Python 3.15.0 documentation, living /3 page; displayed update 19 October 2026. **Identity: verified. Source support: yes. Checked: 2026-10-19.** Working evidence URL: <https://docs.python.org/3/library/ast.html>. Citation **61**.

The ast module parses and traverses syntax trees without executing the submitted body. Parsing is not full validation and can exhaust stack/resources on complex input. It provides syntax-analysis machinery, not a malicious-code security boundary.

**Report attribution:** Section 4: ast.parse/ast.walk and non-executing validation. **Evidence read:** Introduction, ast.parse warnings and ast.walk. Runtime-specific parser version remains a DMW choice.

### Additional primary checks

These records resolve secondary attributions and new report assertions. They are additional evidence, not evidence that DMW has implemented the proposals.

#### LIT-438 — How we contain Claude across products

**Citation:** Anthropic. *How we contain Claude across products*. Anthropic Engineering, 25 May 2026. **Identity: verified. Source support: yes. Checked: 2026-10-19.** [Working evidence URL](https://www.anthropic.com/engineering/how-we-contain-claude).

The vendor reports roughly 93% approval of permission prompts and explains fatigue and containment. This is reported product telemetry, with no public sampling method or raw dataset here. It is not a measured DMW approval rate.

**Report attribution:** Introduction: the 93% figure and containment rationale. **Evidence read:** Opening risk discussion and human-in-the-loop paragraph.

#### LIT-439 — Building a safe, effective sandbox to enable Codex on Windows

**Citation:** David Wiesen. *Building a safe, effective sandbox to enable Codex on Windows*. OpenAI, 13 May 2026. **Identity: verified. Source support: partly. Checked: 2026-10-19.** [Working evidence URL](https://openai.com/index/building-codex-windows-sandbox/).

The original engineer explains synthetic SIDs, write-restricted tokens, advisory prototype networking and the elevated redesign. AppContainer was the wrong fit for broad developer workflows. That is not a finding that narrowly packaged Win32 tools can never use it.

**Report attribution:** Sections 2 and 7: Windows architecture, elevation, AppContainer and proxy limits. **Evidence read:** Existing Windows tools; unelevated prototype; network suppression; elevated redesign. The primary date differs from LIT-381’s claimed 27 May origin.

#### LIT-440 — Homebrew 7.0.0 security and Linux sandbox changes

**Citation:** Homebrew maintainers; Linux PR by Mike McQuaid. *Homebrew 7.0.0 security and Linux sandbox changes*. Homebrew, 13 September 2026; Linux Landlock PR merged 23 July 2026. **Identity: verified. Source support: partly. Checked: 2026-10-19.** [Working evidence URL](https://brew.sh/2026/09/13/homebrew-7.0.0/).

The release documents IPC escape fixes and an ongoing fetch/install migration. The Landlock PR shows a real July migration for CI compatibility. These are real releases, not future inventions, but the text explicitly does not promise safe execution of arbitrary untrusted packages.

**Report attribution:** Introduction and sections 2/4: Homebrew version, Landlock switch, LaunchServices fix and two-phase install. **Evidence read:** Security release sections; https://github.com/Homebrew/brew/pull/23255 ; https://github.com/Homebrew/brew/security/advisories/GHSA-5263-whxq-77hp . All three opened.

#### LIT-441 — S1ngularity — What Happened, How We Responded, What We Learned

**Citation:** Nx team; individual byline not established in evidence. *S1ngularity — What Happened, How We Responded, What We Learned*. Nx Blog, 2025 incident postmortem; exact publication date not independently captured. **Identity: verified. Source support: yes. Checked: 2026-10-19.** [Working evidence URL](https://nx.dev/blog/s1ngularity-postmortem).

The project postmortem describes the August 2025 package compromise and credential-harvesting payload involving local assistant CLIs. It supplies incident evidence for dependency execution risk. It does not quantify the risk of a DMW installation.

**Report attribution:** Introduction: August 2025 nx compromise. **Evidence read:** Postmortem attack and payload account; original project publication opened.

#### LIT-442 — Shai-Hulud: npm Worm Targeting AI Developer Toolchains

**Citation:** Cloud Security Alliance AI Safety Initiative. *Shai-Hulud: npm Worm Targeting AI Developer Toolchains*. CSA Lab Space, 25 April 2026. **Identity: verified. Source support: partly. Checked: 2026-10-19.** [Working evidence URL](https://labs.cloudsecurityalliance.org/research/csa-research-note-shai-hulud-npm-worm-ai-developer-supply-ch/).

This research note distinguishes several worm campaigns from September 2025 through April 2026 and explains later developer-tool persistence. It cites other investigators. It is not primary evidence that the initial September campaign, hook persistence and Mandiant’s 100-repository incident were the same event.

**Report attribution:** Introduction: Shai-Hulud persistence and chronology. **Evidence read:** Background and variant discussion. Treated as a research synthesis, not a first-party incident report.

#### LIT-443 — AI risk and resilience: A Mandiant special report 2026

**Citation:** Mandiant. *AI risk and resilience: A Mandiant special report 2026*. Google Cloud, September 2026. **Identity: verified. Source support: yes. Checked: 2026-10-19.** [Working evidence URL](https://cloud.google.com/security/resources/ai-risk-and-resilience-2026).

Case study 1 describes an investigation in which a hijacked assistant session led to malicious dependency installation and Shai-Hulud spread across about 100 internal repositories. The public case does not date the intrusion or equate it with September 2025.

**Report attribution:** Introduction: approximately 100 repositories. **Evidence read:** Case study 1, read on the official report page. The secondary discovery article was opened but is not substituted for this evidence.

#### LIT-444 — permission: include permission check on lib/fs/promises

**Citation:** RafaelGSS (upstream author handle); Node.js contributors. *permission: include permission check on lib/fs/promises*. Node.js GitHub commit 3a04e0f, authored 5 January 2026 as linked by the tracker. **Identity: verified. Source support: yes. Checked: 2026-10-19.** [Working evidence URL](https://github.com/nodejs/node/commit/3a04e0f).

The upstream change adds permission checks on promise-based filesystem operations and names CVE-2026-21716. It verifies that the historical defect and fix are real. It does not establish which exact deployed versions remain affected.

**Report attribution:** Section 2: historical permission bypass. **Evidence read:** Commit message and diff; no private tracker content opened. A guessed January advisory URL returned 404 and was discarded.

#### LIT-445 — Running scripts; Caching; Commands

**Citation:** Astral and uv contributors. *Running scripts; Caching; Commands*. uv documentation, undated living pages; retrieved 2026-10-19; no binary version pinned. **Identity: verified. Source support: partly. Checked: 2026-10-19.** [Working evidence URL](https://docs.astral.sh/uv/guides/scripts/).

The guide confirms adjacent script lockfiles and exclude-newer. Cache docs describe concurrent access, file locks and a same-filesystem linking requirement, with copy fallback. Offline uses available cache data; it does not manufacture missing interpreters or wheels. This supports controls, not identical outputs or zero disk cost.

**Report attribution:** Sections 3–5: uv locking, offline, cutoff, environment reuse and hardlink savings. **Evidence read:** Script locking/reproducibility; https://docs.astral.sh/uv/concepts/cache/ ; https://docs.astral.sh/uv/reference/cli/ . All opened; reference flag definitions were checked.

#### LIT-446 — CreateRestrictedToken function (securitybaseapi.h)

**Citation:** Microsoft. *CreateRestrictedToken function (securitybaseapi.h)*. Microsoft Learn, updated 13 October 2021; retrieved 2026-10-19. **Identity: verified. Source support: yes. Checked: 2026-10-19.** [Working evidence URL](https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-createrestrictedtoken).

The API defines restricted tokens, WRITE_RESTRICTED, privilege removal and dual access checks. It also warns about the default desktop. Merely adding restricting SIDs is not the same as selecting write-only restriction; the flag matters.

**Report attribution:** Section 2: Windows token, write checks and private desktop. **Evidence read:** Flags, Remarks and Warning. Public article body was readable despite the page’s generic authorization banner.

#### LIT-447 — File System Functionality Comparison

**Citation:** Microsoft. *File System Functionality Comparison*. Microsoft Learn, undated living comparison; retrieved 2026-10-19. **Identity: verified. Source support: yes. Checked: 2026-10-19.** [Working evidence URL](https://learn.microsoft.com/en-us/windows/win32/fileio/filesystem-functionality-comparison).

The Security table lists ACLs for NTFS and none for exFAT/FAT32. This supports a specific local-filesystem limitation. It does not establish that every network share lacks enforceable ACLs or that ReFS is unsupported.

**Report attribution:** Section 2: non-NTFS and network-drive limits. **Evidence read:** Security table and scope. Public article body was readable.

#### LIT-448 — Permissions — Node.js v22.12.0

**Citation:** Node.js contributors / OpenJS Foundation. *Permissions — Node.js v22.12.0*. Node.js frozen release documentation, 2024; retrieved 2026-10-19. **Identity: verified. Source support: yes. Checked: 2026-10-19.** [Working evidence URL](https://nodejs.org/download/release/v22.12.0/docs/api/permissions.html).

This exact release places the model behind --experimental-permission and documents --allow-fs-read and --allow-fs-write. It directly corrects the report’s 22.12+ stable-flag shorthand and reversed flag example.

**Report attribution:** Section 2: Node 22.12 behavior and CLI spelling. **Evidence read:** Permission Model, stability label and filesystem permissions. Different revision from LIT-074, LIT-085 and LIT-404.

#### LIT-449 — Release 0.12.0

**Citation:** Alexander Larsson and bubblewrap contributors. *Release 0.12.0*. containers/bubblewrap GitHub release v0.12.0, displayed 26 August; year not independently extracted. **Identity: verified. Source support: yes. Checked: 2026-10-19.** [Working evidence URL](https://github.com/containers/bubblewrap/releases/tag/v0.12.0).

The release removes setuid-build support and fixes a symlink issue during setup. It also introduces an option that tolerates some setup failures. Version and effective flags therefore matter when assessing a sandbox floor.

**Report attribution:** Section 2: setuid removal specifically in 0.12.0. **Evidence read:** Enhancements and bug fixes; no release binary downloaded or run.

#### LIT-450 — Agent Safehouse

**Citation:** Agent Safehouse / eugene1g maintainers. *Agent Safehouse*. Official project site, undated living page; retrieved 2026-10-19. **Identity: verified. Source support: partly. Checked: 2026-10-19.** [Working evidence URL](https://agent-safehouse.dev/).

The product page documents a macOS wrapper and configurable directory permissions. It identifies the likely product in the inaccessible HN citation. Its zero-risk wording is marketing, not independent proof. It supplies no Apple long-term support promise.

**Report attribution:** Section 2: likely subject of unavailable cite 47. **Evidence read:** Product description, access model and setup. Not treated as recovery of HN thread 47301085.

#### LIT-451 — Codex

**Citation:** OpenAI and Codex contributors. *Codex*. GitHub, undated moving main repository; retrieved 2026-10-19. **Identity: verified. Source support: partly. Checked: 2026-10-19.** [Working evidence URL](https://github.com/openai/codex).

The official repository verifies product and source identity. Only its public root and README were read for this URL. The report calls a Windows helper windows-sandbox-rs; that exact internal component name was not verified from this root page.

**Report attribution:** Section 2: supplied source repository and Windows helper naming. **Evidence read:** Repository root/README; detailed architecture instead uses LIT-439. No source-wide implementation audit.

#### LIT-452 — landstrip

**Citation:** Landstrip contributors; issue author @jarkkojs. *landstrip*. GitHub, undated moving main; retrieved 2026-10-19. **Identity: verified. Source support: partly. Checked: 2026-10-19.** [Working evidence URL](https://github.com/landstrip/landstrip).

The current project documents Landlock on Linux, Seatbelt on macOS and AppContainer or restricted users on Windows. Packaging is now @landstrip/landstrip-api. Native code is LGPL-3.0-or-later; API/extensions use Apache-2.0. This differs from treating the old package and one backend stack as universal.

**Report attribution:** Sections 2 and 7: inline jarkkojs/landstrip URL, drop-in engine and Windows choices. **Evidence read:** Old URL redirects here; README quick start, platform note and licenses. Distinct current-source record from issue #291.

### Further reused primary records

These exact sources already have full records in [the original audit](../agent-skills-mcp-and-sandboxing.md) or [the session audit](../agent-sessions-caching-and-compaction.md). They are counted once here. The bounded support below concerns this report. The listed pages were opened again in this pass. The full earlier clusters remain in their original audits.

| Existing ID | Citation / working primary URL | Evidence and new claim relevance | Source support |
|---|---|---|---|
| LIT-061 | Anthropic. Extend Claude with skills. Living docs, retrieved 2026-10-19. [Source](https://code.claude.com/docs/en/skills) | Discovery/symlinks and exact compaction limits; older skills may be dropped. | yes |
| LIT-063 | OpenAI. Build skills. Living docs, retrieved 2026-10-19. [Source](https://learn.chatgpt.com/docs/build-skills) | Native paths, symlinks, explicit invocation and variable catalog budget; no universal 200-skill limit. | yes |
| LIT-064 | Microsoft. Use Agent Skills in VS Code. Living docs, retrieved 2026-10-19. [Source](https://code.visualstudio.com/docs/agent-customization/agent-skills) | Supported project locations; discovery is not guaranteed invocation. | yes |
| LIT-066 | MCP maintainers. Tools. Revision 2025-11-25, retrieved 2026-10-19. [Source](https://modelcontextprotocol.io/specification/2025-11-25/server/tools) | Input/output schemas and advisory annotations for DMW’s stated revision. | yes |
| LIT-068 | Austin Wright, Henry Andrews, Ben Hutton and Greg Dennis. JSON Schema Core, draft-bhutton-json-schema-01, 16 June 2022. [Source](https://json-schema.org/draft/2020-12/json-schema-core) | Schema composition does not prevent an envelope containing separate contracts. | yes |
| LIT-071 | Deno authors. Security and permissions. Living docs, retrieved 2026-10-19. [Source](https://docs.deno.com/runtime/fundamentals/security/) | Subprocess/FFI authority and import exceptions. | yes |
| LIT-074 | Node.js contributors / OpenJS Foundation. Permissions. Served as v26.12.0, retrieved 2026-10-19. [Source](https://nodejs.org/api/permissions.html) | Not a malicious-code boundary; current permissions differ from frozen Node 24. | yes |
| LIT-075 | Bytecode Alliance / Wasmtime contributors. Security. Living docs, retrieved 2026-10-19. [Source](https://docs.wasmtime.dev/security.html) | Guest memory and explicit host imports; no absolute security ranking. | partly |
| LIT-076 | WebAssembly Community Group / WASI contributors. WebAssembly System Interface. Moving repository, retrieved 2026-10-19. [Source](https://github.com/WebAssembly/WASI) | WASI is an interface family, not another name for Pyodide. | yes |
| LIT-077 | Pyodide contributors. Pyodide Python compatibility. Stable page showed 314.0.7, retrieved 2026-10-19. [Source](https://pyodide.org/en/stable/usage/wasm-constraints.html) | Missing/nonfunctional OS modules and Node-specific limits; host authority remains separate. | partly |
| LIT-078 | bubblewrap contributors. Bubblewrap README. Moving main, retrieved 2026-10-19. [Source](https://github.com/containers/bubblewrap) | Namespaces, caller policy and mounted IPC hazards; release 0.12 is separately LIT-449. | yes |
| LIT-079 | Linux kernel Landlock maintainers. Landlock: unprivileged access control. Living docs, retrieved 2026-10-19. [Source](https://docs.kernel.org/userspace-api/landlock.html) | ABI-dependent filesystem/network/IPC rights, audit from ABI 7 and tracepoints. | yes |
| LIT-080 | Microsoft. AppContainer isolation. 8 July 2025, retrieved 2026-10-19. [Source](https://learn.microsoft.com/en-us/windows/win32/secauthz/appcontainer-isolation) | Native isolation exists; a narrow workload is different from a full developer shell. | partly |
| LIT-081 | Microsoft. Job Objects. Updated 14 July 2025, retrieved 2026-10-19. [Source](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects) | Resource/process grouping and kill-on-close; not a filesystem/network boundary. | yes |
| LIT-082 | Apple. App Sandbox. Living official JSON documentation, retrieved 2026-10-19. [Source](https://developer.apple.com/tutorials/data/documentation/security/app-sandbox.json) | Supported entitlement-based boundary; the prior record also covers signed-helper inheritance. No new arbitrary-CPython experiment. | partly |
| LIT-084 | Docker Inc. Rootless mode. Living docs, retrieved 2026-10-19. [Source](https://docs.docker.com/engine/security/rootless/) | Installation/run without root is possible when uid-map and host prerequisites already hold. | yes |
| LIT-085 | Node.js contributors / OpenJS Foundation. Permissions. Frozen v24.0.0, 2025, retrieved 2026-10-19. [Source](https://nodejs.org/download/release/v24.0.0/docs/api/permissions.html) | Prior audit comparison only: DMW’s Node 24 socket warning must be narrowed to its actual release. Exact page re-opened in this pass. | yes |
| LIT-086 | Quinn “The Eskimo!”, Apple Developer Technical Support. How to build a replacement for sandbox-exec? 2020–2021 replies, retrieved 2026-10-19. [Source](https://developer.apple.com/forums/thread/661939) | Custom Seatbelt profile APIs are unsupported/deprecated; no removal date is promised. | yes |
| LIT-087 | MCP Skills extension maintainers. Skills. Living extension overview, retrieved 2026-10-19. [Source](https://modelcontextprotocol.io/extensions/skills/overview) | MCP-origin content must remain outside filesystem-skill discovery; digest consistency is not trust. | yes |
| LIT-088 | Linux kernel contributors. Seccomp BPF. Living docs, retrieved 2026-10-19. [Source](https://docs.kernel.org/userspace-api/seccomp_filter.html) | The kernel explicitly states that syscall filtering alone is not a sandbox. | yes |
| LIT-120 | ACP contributors. Session Setup. v1 living spec, retrieved 2026-10-19; same exact page as prior cluster. [Source](https://agentclientprotocol.com/protocol/v1/session-setup) | Separate loadSession and sessionCapabilities.resume; load and resume have different replay contracts. | yes |
| LIT-124 | ACP contributors; @benbrandt. Session Compaction. Completed RFD, retrieved 2026-10-19. [Source](https://agentclientprotocol.com/rfds/session-compaction) | Capability-gated compaction events; a display summary is not complete portable agent state. | yes |

## Claim audit, gaps and counts

### Independent claim ledger

The report-origin statement is italicized. The following explanation separates source evidence from assessment or inference. A **no** is not an allegation that a source was invented. Predictions without measurements remain **not verifiable**.

- **GEM-CL-SKILL-01 — yes.** *Introduction: Anthropic reports approximately 93% approval of permission prompts.* LIT-438 states the number. It is vendor telemetry, not DMW data.

- **GEM-CL-SKILL-02 — partly.** *Introduction: approval fatigue makes permission prompts structurally ineffective and grants ambient authority.* LIT-438 explains fatigue. Universal causation and unavoidable ambient authority are stronger inferences; approvals can remain one layer.

- **GEM-CL-SKILL-03 — yes.** *Introduction: the August 2025 nx payload used local assistant tools for credential harvesting.* The original project postmortem LIT-441 supports the incident description.

- **GEM-CL-SKILL-04 — no.** *Introduction: September 2025 Shai-Hulud persistence hooks and approximately 100 internal repositories describe one evidenced campaign.* LIT-442 separates later variants; LIT-443 describes a separate undated intrusion reported in September 2026. The report merges events.

- **GEM-CL-SKILL-05 — yes.** *Section 1: a skill directory has SKILL.md, required name/description and optional scripts, references and assets.* LIT-060 supports this format. Extra directories are permitted.

- **GEM-CL-SKILL-06 — no.** *Section 1: Anthropic/Claude reserved words and XML exclusions are universal Agent Skills validation rules.* LIT-062 contains those host restrictions; LIT-060 does not make them universal.

- **GEM-CL-SKILL-07 — yes.** *Section 1: required name lengths, parent-name match, single hyphens, description/compatibility limits and string metadata.* These are specified by LIT-060. Compatibility is optional and must be non-empty if present.

- **GEM-CL-SKILL-08 — partly.** *Section 1: allowed-tools grants portable scoped execution permission.* LIT-060 calls it experimental and host-dependent. It does not set an OS policy or override DMW authorization.

- **GEM-CL-SKILL-09 — yes.** *Section 1: discovery, activation and on-demand resources; approximately 100 metadata tokens and recommended small bodies.* LIT-060 describes these estimates and recommendations. They are not fixed costs or hard size limits.

- **GEM-CL-SKILL-10 — no.** *Section 1: bundled script source never enters model context.* LIT-062 explains that source need not be loaded before running. A harness or agent can still read it; never is unsupported.

- **GEM-CL-SKILL-11 — yes.** *Section 1: current Claude, Codex and VS Code skill locations and symlink discovery.* LIT-061, LIT-063 and LIT-064 support the stated current paths. Claude plugin symlinks have separate behavior.

- **GEM-CL-SKILL-12 — not verifiable.** *Section 1: installing 200 or more skills universally degrades selection and makes tail skills invisible.* Host list budgets are documented, but no shared 200-skill threshold or accuracy experiment was supplied. LIT-383 is a guide, not that benchmark.

- **GEM-CL-SKILL-13 — yes.** *Section 1: Claude reattaches the first 5,000 tokens per invoked skill within 25,000 shared tokens.* Current official LIT-061 states these exact values.

- **GEM-CL-SKILL-14 — no.** *Sections 1/4/6: putting safety rules in the first 5,000 tokens guarantees compaction survival.* LIT-061 says older invoked skills can be omitted entirely when the shared budget fills. Instructions also do not enforce security.

- **GEM-CL-SKILL-15 — yes.** *Section 1: Microsoft skill providers have configurable search depth and resource/script filters, including a default depth of two.* LIT-390 confirms .NET/Python defaults and the Go provider. The report’s extension list omits supported .yml/.csx details.

- **GEM-CL-SKILL-16 — no.** *Sections 1/4: skills-ref validates the claimed third-person description rule, and the report mandates two-level nesting for universal default interoperability.* LIT-060 recommends shallow reference chains and validates frontmatter, not third-person grammar. LIT-390 documents configurable depth. A stricter nesting rule is report advice, not a universal format requirement.

- **GEM-CL-SKILL-17 — not verifiable.** *Section 1: one fixed .agents tree plus relative .claude symlinks gives universal cross-platform compatibility.* Current clients support the pattern in some locations. Windows link creation, host versions, dedicated profiles and name collisions were not tested.

- **GEM-CL-SKILL-18 — yes.** *Section 1: ACP client-to-agent direction differs from MCP host/client-to-tool-server direction.* Official ACP overview/schema and MCP tools support this separation; LIT-395, LIT-397 and LIT-066.

- **GEM-CL-SKILL-19 — partly.** *Section 1: Gemini/Goose have native ACP commands and Claude/Codex use adapters.* The projects and advertised integrations are real (LIT-388/LIT-393). Exact commands and capabilities still require installed-release checks; no adapters were launched.

- **GEM-CL-SKILL-20 — yes.** *Section 1: ACP stdio is UTF-8 newline-delimited JSON-RPC with diagnostics on stderr.* LIT-396 directly specifies this framing. Embedded newlines refers to raw framing, not escaped JSON string content.

- **GEM-CL-SKILL-21 — yes.** *Section 1: initialize negotiates protocolVersion and client filesystem/terminal capabilities.* LIT-397 defines protocolVersion and clientCapabilities.fs.readTextFile/writeTextFile plus terminal. The dotted names in prose are not wire method spellings.

- **GEM-CL-SKILL-22 — no.** *Section 1: disabling client terminal/write callbacks prevents a CLI agent from bypassing connector isolation.* Those flags govern callbacks only. They do not remove an agent’s native shell/filesystem authority; LIT-397 and LIT-439 distinguish protocol from OS authority.

- **GEM-CL-SKILL-23 — no.** *Section 1: session/load and session/resume are both advertised under agentCapabilities.sessionCapabilities.* LIT-397/LIT-120 use top-level loadSession for load; sessionCapabilities.resume for resume.

- **GEM-CL-SKILL-24 — yes.** *Section 1: session provisioning takes absolute cwd and a required mcpServers array; paths are absolute and lines are one-based.* LIT-395/LIT-397 directly support those requirements.

- **GEM-CL-SKILL-25 — partly.** *Section 1: sending Resource content avoids disk reads and all agents stream thoughts/plans/compaction notices.* Embedded content is capability-dependent. Compaction requires a client capability (LIT-124/LIT-397); optional event support and fewer disk reads are not universal guarantees.

- **GEM-CL-SKILL-26 — partly.** *Section 1: cancel or close immediately halts generation and tools and returns cancelled.* Cancellation behavior is specified, but close requires its own capability. A protocol obligation is not a zero-latency or successful OS-kill guarantee (LIT-397).

- **GEM-CL-SKILL-27 — partly.** *Section 1: _meta and custom methods safely preserve trace context and hashes across standard harnesses.* LIT-399 permits metadata only on defined _meta-bearing types and supports unknown-method errors. Durable preservation through adapters/storage is not guaranteed.

- **GEM-CL-SKILL-28 — yes.** *Section 2: Node permissions alone are not a malicious-code boundary.* LIT-074 and the frozen LIT-404/LIT-448 document runtime limitations.

- **GEM-CL-SKILL-29 — no.** *Section 2: Node --permission is the documented stable flag from v22.12 and --allow-read-fs is valid syntax.* LIT-448 uses --experimental-permission and --allow-fs-read. LIT-401 itself distinguishes 22.12 from later behavior.

- **GEM-CL-SKILL-30 — yes.** *Section 2: a historical fs/promises permission-check gap existed.* The upstream patch LIT-444 verifies the correction. LIT-402 is a third-party tracker, not the vendor advisory or a current deployment test.

- **GEM-CL-SKILL-31 — yes.** *Section 2: allowing native subprocesses does not propagate Node/Deno runtime API restrictions to arbitrary child binaries.* LIT-404 and LIT-071 support the boundary warning; OS isolation is separate.

- **GEM-CL-SKILL-32 — yes.** *Section 2: WebAssembly isolation and explicitly granted host interfaces can limit guest memory and filesystem authority.* LIT-075/LIT-076 support the mechanism with host-function qualifications.

- **GEM-CL-SKILL-33 — no.** *Section 2: Pyodide/WASI runs identically via V8 or Wasmtime and is the only 100% uniform zero-admin sandbox.* Pyodide’s Emscripten environment is not interchangeable with WASI. Host imports and bridges matter; LIT-075–LIT-077 do not establish exclusivity or 100% assurance.

- **GEM-CL-SKILL-34 — yes.** *Section 2: arbitrary native wheels, subprocess/multiprocessing and ordinary sockets limit Pyodide compatibility.* LIT-077 explicitly documents important gaps. It also describes Node-specific HTTP limitations.

- **GEM-CL-SKILL-35 — not verifiable.** *Sections 2/5/7: all numeric cold/warm timings and startup budgets hold for DMW.* No shared benchmark verifies Node <5 ms; Deno 15–40 ms; Pyodide 1,500–4,000/50 ms; Seatbelt 5–15; bwrap 5–20; Landlock <5; Windows 15–50; containers 500–5,000+; indexing <10, activation <1, hydration 200–800 and warm 5–30 ms; or connector <50 ms. LIT-408 is not this benchmark.

- **GEM-CL-SKILL-36 — yes.** *Section 2: bubblewrap supplies namespaces, bind mounts and caller-selected seccomp, without a daemon.* LIT-078/LIT-428 document these building blocks and warn that the caller defines the policy.

- **GEM-CL-SKILL-37 — partly.** *Section 2: unshare-net removes all network including loopback.* It separates the host network and host loopback; the new namespace still has its own loopback. LIT-412 explains this. Host-socket bridging is a separate grant.

- **GEM-CL-SKILL-38 — partly.** *Section 2: seccomp AF_UNIX blocking prevents all host IPC escapes.* LIT-389 documents socket-creation blocking, nested helper isolation and io_uring handling, but explicitly excludes inherited or passed socket descriptors. Mach and other IPC need separate policy.

- **GEM-CL-SKILL-39 — yes.** *Section 2: bubblewrap removed setuid build support in 0.12.0.* Exact release LIT-449 verifies this. User-namespace support and local policy still need probing.

- **GEM-CL-SKILL-40 — partly.** *Section 2: bubblewrap requires bwrap, socat and ripgrep.* Those are SRT Linux integration dependencies (LIT-389), not intrinsic dependencies of every bubblewrap use (LIT-078).

- **GEM-CL-SKILL-41 — yes.** *Section 2: Landlock lets unprivileged processes restrict themselves and descendants with ABI-dependent rights.* LIT-079 supports self-restriction and runtime ABI discovery. This does not implement a portable DMW fallback automatically.

- **GEM-CL-SKILL-42 — no.** *Section 2: Landlock has no built-in audit records and denials are necessarily silent.* Current LIT-079 documents Landlock audit controls from ABI 7 and tracepoints. Older deployments differ.

- **GEM-CL-SKILL-43 — partly.** *Section 2: weaker nested mode exposes host /proc and is the required solution to every unprivileged-container failure.* LIT-389/LIT-392 describe a weaker container accommodation. Visible processes belong to the outer namespace; it is neither a universal fix nor necessarily the physical host.

- **GEM-CL-SKILL-44 — yes.** *Section 2: generated Seatbelt profiles can restrict file, process, IPC and network operations with inherited policy.* LIT-389/LIT-405/LIT-422 support the implementation mechanism. The latter is private reverse engineering, not Apple documentation.

- **GEM-CL-SKILL-45 — not verifiable.** *Section 2: sandbox-exec is guaranteed present and functional on macOS 26 and all macOS 27 betas.* No Apple compatibility promise or target-machine test was found. The tag index LIT-406 does not establish this; current Homebrew support is only corroborating project evidence.

- **GEM-CL-SKILL-46 — partly.** *Section 2: Apple App Sandbox cannot serve this workload because it only allows static signed entitlements.* LIT-082 documents signed helper inheritance, while LIT-086 warns against custom Seatbelt APIs. Dynamic per-invocation policy is a real design constraint; universal unusability was not shown.

- **GEM-CL-SKILL-47 — yes.** *Section 2: broad loopback/Mach/Unix-socket permissions create host-service escape surfaces.* Homebrew’s original advisory/release LIT-440 verifies a concrete LaunchServices handoff escape and IPC restrictions.

- **GEM-CL-SKILL-48 — yes.** *Section 2: write-restricted token access checks and Job Objects can limit writes and resources; private desktops reduce messaging exposure.* LIT-446 and LIT-081 support these distinct controls. WRITE_RESTRICTED must actually be selected.

- **GEM-CL-SKILL-49 — partly.** *Section 2: AppContainer breaks standard Python/Git/compiler workloads and restricted tokens preserve full compatibility.* LIT-439 reports a mismatch for open-ended developer work. LIT-080 supports Win32 isolation. No DMW runtime-closure test proves either universal breakage or full compatibility.

- **GEM-CL-SKILL-50 — yes.** *Section 2: Codex’s stronger Windows firewall boundary uses dedicated principals and elevated setup.* LIT-439 supports why synthetic restricted SIDs were insufficient for its firewall matching; LIT-389 documents current SRT alpha setup.

- **GEM-CL-SKILL-51 — no.** *Sections 2/7: AST import blocking and HTTP_PROXY enforce offline execution on unelevated Windows.* LIT-439 calls proxy/environment suppression advisory. AST scanning is not a kernel network boundary; LIT-436 explicitly says it does not replace OS controls.

- **GEM-CL-SKILL-52 — yes.** *Section 2: FAT32/exFAT lack the local ACL mechanism required by this DACL design.* Microsoft’s Security table LIT-447 supports this limited claim. The cited Reddit attribution LIT-426 does not.

- **GEM-CL-SKILL-53 — no.** *Section 2: every non-NTFS or network drive cannot enforce split writable roots.* LIT-447 covers four local filesystems, not every network share or filesystem. LIT-426 supplies no such universal evidence.

- **GEM-CL-SKILL-54 — yes.** *Section 2: the Codex issue contains reports of LSASS handle growth over repeated commands.* LIT-427 is primary evidence of a reported issue, without an independent DMW reproduction.

- **GEM-CL-SKILL-55 — no.** *Section 2: the issue establishes forgotten primary-token handles as the cause and deterministic CloseHandle cleanup as the fix.* LIT-427 explicitly notes returned process/thread handles are closed and describes a narrower suspected logon/cleanup path. Root cause and fix were not established.

- **GEM-CL-SKILL-56 — partly.** *Section 2: domain/port proxies cannot inspect encrypted payloads without TLS termination and do not stop exfiltration to allowed services.* LIT-389 documents optional TLS termination and limits. Whether domain-fronting works depends on routing/TLS policy; it is not established for every allowlisted domain.

- **GEM-CL-SKILL-57 — no.** *Section 3: plain JSON Schema cannot express separate input/output contracts in one envelope.* JSON Schema can describe an object containing both schemas; LIT-068 does not impose that limitation. It simply supplies no process sandbox.

- **GEM-CL-SKILL-58 — yes.** *Section 3: MCP tools have schema inputs, optional output schemas and advisory annotations.* LIT-066 verifies these fields for DMW’s 2025-11-25 revision. It does not make annotations enforced OS policy.

- **GEM-CL-SKILL-59 — partly.** *Section 3: the custom typed manifest can drive MCP projection and runtime policy one-to-one.* This is feasible architectural advice. Neither MCP nor Agent Skills defines this manifest; extensions and effective-policy validation remain untested.

- **GEM-CL-SKILL-60 — yes.** *Section 3: PEP 723 is Final and supports inline script dependencies and requires-python.* LIT-431/LIT-434 confirm the format. A minor version range does not pin interpreter bytes.

- **GEM-CL-SKILL-61 — yes.** *Section 3: uv lock --script creates an adjacent lockfile and tool.uv.exclude-newer accepts a cutoff timestamp.* LIT-445 verifies the commands and extension. LIT-433 is a user example, not their normative definition.

- **GEM-CL-SKILL-62 — partly.** *Section 3: a script lockfile guarantees all platform wheels, hashes and offline execution.* LIT-445 supports locked resolution and offline controls. Required artifacts/interpreters must exist locally; a lockfile does not guarantee wheels for every platform or prevent all build/runtime effects.

- **GEM-CL-SKILL-63 — yes.** *Section 3: uv/pipx and Pex differed on metadata-like blocks inside multiline strings.* The first-hand discussion LIT-432 identifies the implementations and links examples; current LIT-434 preserves the tool-dependent qualification.

- **GEM-CL-SKILL-64 — no.** *Section 3: the spec requires regex recognition regardless of Python syntax, with metadata only on line one.* LIT-434 says prose takes precedence and embedded-string behavior is tool-dependent. Line-one placement and rejecting other textual markers are a proposed stricter DMW subset.

- **GEM-CL-SKILL-65 — no.** *Section 3: environment scrubbing, locale, UTC and hash seeds guarantee identical output across platforms and time.* They reduce ambient variation. Native numerical libraries, interpreter builds, data/order, clocks and external services remain; no cross-platform DMW experiment is supplied.

- **GEM-CL-SKILL-66 — partly.** *Section 3: callsLlm=false plus withholding keys guarantees no LLM access; a local gateway bounds all calls.* Keys can be withheld, but endpoint access needs enforced network policy. Budgets require authenticated, per-run mediation. A manifest Boolean alone supplies neither.

- **GEM-CL-SKILL-67 — no.** *Section 3: temperature zero and fixed seed guarantee deterministic fresh LLM execution.* No cited primary source makes that guarantee. Provider implementations and model versions can change; recorded response replay is a different operation.

- **GEM-CL-SKILL-68 — yes.** *Section 4: ast.parse/ast.walk can inspect imports and calls without executing the submitted body.* LIT-437 supplies the API; LIT-425 supplies a concrete narrow validation pattern. Parser CPU/stack/memory must also be bounded.

- **GEM-CL-SKILL-69 — no.** *Sections 4/7: AST bans eliminate command injection and prevent malicious or defective code entering the catalog.* LIT-436 calls them defense in depth; LIT-425 is a PowerPoint allowlist, not a general Python proof. Approved libraries and indirect behavior remain in the trust boundary.

- **GEM-CL-SKILL-70 — partly.** *Section 4: split networked dependency fetch from offline verification and reject source builds.* LIT-440 supports the pattern but describes ongoing migration. Binary-only wheels reduce install-time build execution, not malicious wheel or runtime behavior. The report gives no verified download command.

- **GEM-CL-SKILL-71 — not verifiable.** *Section 4: generated unit tests and repeated byte equality establish safe pre-review execution of arbitrary authored tools.* No independent abuse suite or stronger DMW test runtime is supplied. Running unmerged native tools also conflicts with P-5; this audit did not execute them.

- **GEM-CL-SKILL-72 — partly.** *Sections 4/5: approval bound to a full artifact digest guarantees execution integrity.* Digest verification helps bind bytes, but requires defined encoding, symlink/path rules, atomic publication and protected verification/use. A hash neither proves safety nor defines curator authority.

- **GEM-CL-SKILL-73 — partly.** *Section 5: dependency-only environment hashes permit reuse through code-only edits.* Separating identities is useful, but runtime_type, a Python minor range, lockfile and OS/arch omit exact interpreter/build/ABI and environment policy. No DMW implementation was tested.

- **GEM-CL-SKILL-74 — no.** *Section 5: uv hardlinks/reflinks make all shared packages consume zero extra disk blocks.* LIT-445 documents same-filesystem dependence and copy fallback. Metadata, changed files and new wheels still consume space; reflink availability is filesystem-dependent.

- **GEM-CL-SKILL-75 — not verifiable.** *Section 5: the three-stage hydration design gives the stated instant startup, memory and execution savings.* It is an unimplemented DMW proposal. No measured workload, machine, wheel set or concurrent implementation is supplied. Timing values are counted once in claim 35.

- **GEM-CL-SKILL-76 — partly.** *Section 5: idle mark-and-sweep plus workflow heads and a 14-day LRU safely retains everything needed.* Active-run leases, other workspaces, historical replay and in-progress hydration are not defined. A possible GC policy is not proof of race-free retention.

- **GEM-CL-SKILL-77 — no.** *Section 6: the reference artifact is a complete, reproducible and safely bounded implementation.* Static review finds placeholder/self-referential digests, mismatched input/output instructions, missing launcher limits and runtime-mount assumptions. See the example review below; no sample was executed.

- **GEM-CL-SKILL-78 — not verifiable.** *Sections 2/7: native OS profiles provide full CPython/native-extension compatibility for the intended DMW workflows.* No packaged runtime, library closure or sentence-transformers/GPU fixture was tested. Native execution support is not full workload compatibility.

- **GEM-CL-SKILL-79 — no.** *Section 2: containers invariably require privileged installation and are unavailable to unprivileged users.* LIT-084 documents rootless Docker with host prerequisites. Desktop VM/install requirements cannot be generalized to all Linux rootless deployments.

- **GEM-CL-SKILL-80 — partly.** *Section 4: a restrictiveness lattice can enforce a non-weakenable operator floor.* Policy intersection and minimum limits are sound proposed rules. LIT-384’s numeric backend ranking is not a proof of a meet operation across incomparable OS controls; required features and rejection semantics must be defined.

- **GEM-CL-SKILL-81 — no.** *Sections 1/7: injecting the local MCP endpoint ensures all agent actions use its reviewed tool path.* ACP and MCP configure a path but do not disable native shell, filesystem, other MCP servers or inherited authority. LIT-397 defines no such containment guarantee.

### Static review of the proposed example

These findings inspect the report’s text. They are not executed sandbox tests and do not add another claim denominator beyond GEM-CL-SKILL-77.

- The artifact digest is the well-known SHA-256 of empty bytes, not demonstrated as the hash of this nonempty tree. The environment digest is also a placeholder. An artifact digest stored inside a manifest included in the same digest creates an undefined self-reference unless the encoding excludes that field or uses a separate attestation.
- The skill says `input_path`, then `csv_path`, and asks for `summary_stats`; the schema/script uses `csv_path` and separate `mean`/`std_dev`. The instruction names do not consistently match the contract.
- `requires-python ==3.12.*` permits different patch builds. It is not an exact interpreter/content identity.
- The Python sample reads all stdin and every numeric value into memory and has no explicit finite-number check. `float` accepts non-finite values; default `json.dumps` can emit non-standard NaN/Infinity. The proposed external schema/output gate must actually enforce finite, bounded JSON.
- Resolving a path and opening it later leaves a possible race if another process can change path components. A read-only sandbox view or handle-based opening must provide the real boundary. This is an inference from the sample’s separate resolution and open operations.
- The manifest declares no subprocesses, one CPU, memory/output/time limits and no Unix sockets. The snippets do not show enforcement of all these declarations. Seatbelt explicitly permits fork/exec; those examples cannot be assumed to implement the manifest’s subprocess policy.
- The Linux example does not show that the seccomp helper/filter or the venv’s underlying Python interpreter and dynamic-library closure are mounted. A virtualenv may reference an interpreter outside the displayed binds. The Seatbelt invocation also omits the concrete parameter bindings. Compatibility remains untested.
- The schema URL is a private placeholder. No meta-schema, approval-store implementation, canonical Merkle encoding, dependency lockfile, Windows launcher or GC synchronization implementation accompanies the example.

### Could not verify

- **LIT-423 / cite 47:** exact HN mirror URL timed out through both retrieval paths. Agent Safehouse’s primary page is identified separately as LIT-450. It does not verify the inaccessible discussion.
- **LIT-409 / cite 33:** the supplied npm page was blocked. The scoped package identity, current registry version and repository were recovered from <https://registry.npmjs.org/@carderne%2fsandbox-runtime/latest>. The package’s implementation claims were not verified by metadata alone.
- **LIT-451:** the source repository is real, but the exact helper label `windows-sandbox-rs` was not established from the opened root. No claim is made that all internal source was read.
- **LIT-427 / cite 51:** issue reports exist; the report’s claimed root cause and handle-release fix do not follow from them. There was no independent reproduction.
- **Unmeasured claims 12, 17, 35, 45, 71, 75 and 78:** no empirical evidence establishes the universal skill-count threshold, all-host projection, numeric performance, OS-build guarantee, safe generated staging, DMW hydration gains or full native workload compatibility.
- The first line of the hypothetical PEP validator, a separate `approved_artifacts.sqlite`, a uniform capability lattice and the internal JSON meta-schema are **proposed designs**. They were not found as mandatory Agent Skills, ACP, MCP or PEP 723 features.
- Failed web fetches included cites 2/6/33/37/39/47/54, the book’s follow-up fetch, and direct Cloudflare responses for Medium/CoddyKit. Alternate successful retrievals are distinguished in the coverage table. An HTTP 200 Reddit shell was not mistaken for full-text evidence.
- A discovery attempt at <https://nodejs.org/en/blog/vulnerability/january-2026-security-releases> returned **404**. Search `site:nodejs.org "CVE-2026-21716"` did not resolve a useful vendor advisory. The original upstream patch was opened instead. A separately opened January DoS article did not establish this permission vulnerability and was not counted as supporting literature.
- Publication dates absent from inspected page metadata remain unspecified. Full names behind several handles, the HN date, an exact uv binary release, deployment-specific SRT/helper revisions and source-record date labels were not invented.

**Suspected invention flags:** no cited document identity is proven invented. The unresolved HN thread and helper name remain unresolved. The report’s “only 100% uniform sandbox”, universal third-person validator rule, offline AST guarantee, deterministic LLM guarantee and exact timing guarantees are unsupported or contradicted feature claims, not evidence of an invented publication. Homebrew 7.0 and the July 2026 PEP discussion were verified as real before the actual check date.

### Auditable counts

| Denominator | Count / exhaustive partition |
|---|---|
| Numbered citations | **61/61 covered**, IDs 1–61; 61 distinct supplied URLs |
| Exact numbered URLs with readable evidence | **59/61**; cite 33 blocked, cite 47 unavailable |
| Numbered source identities | **60 entries** after cites 9/12 share LIT-060; **59 verified**, **1 unresolved** |
| Numbered source support | **yes 9; partly 47; no 3; not verifiable 1 = 60** |
| Additional primary source entries | **37**: 15 new LIT-438–LIT-452 plus 22 reused exact sources |
| All source entries in this audit | **97**, comprising **73 new** and **24 reused** |
| Verified source identities with working evidence URL | **96/97**; only LIT-423 unresolved. This includes alternate registry evidence for LIT-409 |
| All source support verdicts | **yes 35; partly 58; no 3; not verifiable 1 = 97** |
| New-identity source verdicts | **yes 17; partly 52; no 3; not verifiable 1 = 73** |
| Report claim bundles | **81**, GEM-CL-SKILL-01–81, each counted once |
| Exhaustive claim verdicts | **yes 31; partly 21; no 22; not verifiable 7 = 81** |
| Recommendations | **30**, GEM-REC-SKILL-01–30; advice only |
| Substantive report URLs including inline extras | **64**: 61 numbered, 2 upstream repositories, 1 illustrative private schema |
| Raw captured inventory | **348 = 132 favicon + 216 other strings**; **118** non-favicon normalized destinations |

Source verdicts assess bundles and therefore do not equal the claim ledger’s distribution. For example, a partly-supported runtime source can support one documented mechanism and contradict a separate universal claim. The new-source partition and all-source totals count the HN failure once.

## Report conclusions and DMW comparison notes

The report recommends a local Node connector that drives ACP agents and exposes MCP tools. It packages instructions as Agent Skills, proposes Python manifests and locked environments, and combines platform-native confinement with review, static checks and content-addressed caches. That overall separation is useful. Its concrete guarantees and minimal sample need substantial qualification. No proposed runtime was executed or accepted in this audit.

Comparison uses [Johannes’s intent](../../../sources/johannes-intent-2026-10-20.md), [processes](../../../components/processes.md), [vector search](../../../components/vector-search.md), [capabilities](../../../components/capabilities.md), [threads](../../../components/threads.md), [connector](../../../components/connector.md), [MCP endpoint](../../../components/mcp-endpoint.md), [content](../../../components/content.md), and [ADR-0007](../../../adr/0007-thread-log-and-agent-sessions.md), [0008](../../../adr/0008-steps-and-workflows-as-pinned-definitions.md), [0015](../../../adr/0015-tools-run-on-the-hosts-connector.md), [0016](../../../adr/0016-skills-as-versioned-agent-skills.md), [0017](../../../adr/0017-capabilities-as-discovered-facts.md), [0018](../../../adr/0018-curated-artifacts-and-local-derived-data.md). Repository dates are supplied design records, not independent chronology. ADR-0007 is accepted; the cited later ADRs say proposed.

DMW already specifies reviewed one-file tools, pinned process definitions, rendered skill folders, a per-turn MCP allowance, local derived data and a canonical Thread log. Its current reviewed Node subprocess is explicitly weaker than an OS sandbox. Python and unmerged trial execution are later work. The report instead requires Python immediately, a separate multi-file manifest/CAS, pre-review native tests and a local approval ledger. Those are design changes. They do not follow automatically from the literature.

Johannes wants the existing sentence-transformers embedding path first, small skills, local-first execution, explicit folder opt-in, stable versioned artifacts and discovered capability facts. The current vector proposal’s API-centric route does not erase that newer intent. Sandbox research should preserve the working path and identify a compatible optional tier. No model names, dimensions, security rankings, paths or protocol capabilities should become permanent facts in code merely because this report lists them.

### Conflicts and differences from the original audit

- Both audits distinguish instructions, execution, integrity and trust. Both reject Node permissions as a malicious-code boundary and leave performance/compatibility predictions untested.
- The original report/audit evaluated Deno and a staged Windows AppContainer plus jobs route. This report prefers native Python and the broad Codex developer-workflow model. The OpenAI article explains a different workload fit; it does not refute a narrowly staged AppContainer tool.
- The original audit warned against making unsupported sandbox-exec a strategic foundation. This report recommends it unconditionally. Real project usage proves present use, not vendor support or a future compatibility contract.
- The exact Claude compaction budgets are newly confirmed here, with the material qualification that whole older skills can be dropped. “Early rules always survive” is not supported.
- Landlock audit/IPC controls are ABI-sensitive and richer than this report’s blanket “silent/no audit” statement. The current SRT nested helper and inherited-FD warning also narrow its copied seccomp recipe.
- Both audits favor digest-bound versions, but the new sample adds an undefined digest self-reference and a separate local trust ledger. Existing Git/main approval semantics remain the compared DMW design.
- The official optional Skills-over-MCP extension from LIT-087 keeps MCP-origin caches out of native discovery. That differs from indiscriminately projecting such cached content into .agents/.claude folders; it does not forbid DMW rendering its own reviewed local items.
- The new report supplies exact source URLs. Several are blogs, fork indexes, a forum tag, an issue report or a skill directory. Resolving their identities does not upgrade them into normative specifications.

### Actionable recommendations

Each item states its relationship to current design and gives one suggestion. These are inputs for Johannes and the synthesis writer. They authorize no specification edits.

- **GEM-REC-SKILL-01 — Reuse the working embedding flow: agrees with Johannes’s intent.** Suggestion: Keep the v1 sentence-transformers flow first; evaluate any Python/native sandbox against its actual dependencies, model/checkpoint, preprocessing and hardware needs before proposing a replacement. [Intent](../../../sources/johannes-intent-2026-10-20.md), [vector search V-4/V-5](../../../components/vector-search.md#v-4--embedding-runs-through-the-connectors-routes); claims 34, 73, 78.

- **GEM-REC-SKILL-02 — Portable skill items: agrees with the design.** Suggestion: Keep DMW’s one-item skill header and pure Agent Skills renderer, short descriptions and lazy references; validate portable rules separately from each host’s extra restrictions. [P-8](../../../components/processes.md#p-8--skills-are-versioned-items-in-the-agent-skills-format), [ADR-0016](../../../adr/0016-skills-as-versioned-agent-skills.md); claims 05–10, 16.

- **GEM-REC-SKILL-03 — Host discovery and context budgets: design differs.** Suggestion: Use configured route/profile skill locations and tested projection behavior; put concise critical instructions early, but never promise that the first 5,000 tokens survive every compaction or that 200 skills is a fixed limit. [P-10](../../../components/processes.md#p-10--how-skills-reach-the-agent-a-synced-folder-and-dmws-mcp), [capabilities](../../../components/capabilities.md); claims 11–17.

- **GEM-REC-SKILL-04 — Actual tool mediation: agrees with the design’s intended boundary.** Suggestion: Route bundled tools through reviewed run_tool with per-turn authorization, and distinguish its enforced scope from native agent shell access, retained instructions and other MCP servers. [P-9/P-10](../../../components/processes.md#p-9--how-a-step-offers-skills-and-how-much-freedom-the-agent-gets), [connector CN-8](../../../components/connector.md#cn-8--permissions-and-isolation-on-the-pc); claims 22, 81.

- **GEM-REC-SKILL-05 — ACP revision and capability paths: agrees with the design.** Suggestion: Pin ACP/adapter schemas, use loadSession versus sessionCapabilities.resume/close precisely, negotiate resource/compaction support, and retain connector process-tree cancellation after the grace period. [CN-4/CN-11](../../../components/connector.md#cn-11--cancellation), [threads T-5](../../../components/threads.md#t-5--agent-sessions-are-caches-the-log-is-the-truth); claims 18–27.

- **GEM-REC-SKILL-06 — MCP projection and schema contract: design differs.** Suggestion: Derive the MCP interface from DMW’s reviewed script header first; keep MCP 2025-11-25 request/result shapes explicit, validate bounded inputs/outputs, and treat tool.manifest.json as a separate design proposal. [P-2](../../../components/processes.md#p-2--tools-are-versioned-items-one-script-with-a-declared-interface), [MCP transport](../../../components/mcp-endpoint.md#transport); claims 57–59.

- **GEM-REC-SKILL-07 — Non-weakenable execution policy: new idea not yet covered at this detail.** Suggestion: If stronger tiers are proposed, define required controls, intersection of grants, minimum finite budgets and fail-closed unsupported controls; do not rank incomparable backends by one security number. [ADR-0015](../../../adr/0015-tools-run-on-the-hosts-connector.md), [CAP-5](../../../components/capabilities.md#cap-5--what-a-step-requires); claim 80.

- **GEM-REC-SKILL-08 — Reviewed Node baseline: agrees with the design.** Suggestion: Keep the present reviewed-code threat model explicit and record the shipped Node patch and flags; propose OS isolation as stronger separate work rather than describing Node permissions as a hostile-code sandbox. [P-4/P-6](../../../components/processes.md#p-4--where-tools-run), [ADR-0015](../../../adr/0015-tools-run-on-the-hosts-connector.md); claims 28–31.

- **GEM-REC-SKILL-09 — Windows consent and offline claims: design differs.** Suggestion: Do not run arbitrary authored native Python under a claimed AST-enforced offline mode; offer an honestly labelled reviewed-code mode, a verified narrower runtime, or separately approved elevated setup with a private-workspace fallback. [Johannes Q-81](../../../sources/johannes-intent-2026-10-20.md#answers-to-q-80-condensing-the-v1-workflow-and-q-81-same-day-verbatim), [CN-8](../../../components/connector.md#cn-8--permissions-and-isolation-on-the-pc); claims 49–53.

- **GEM-REC-SKILL-10 — Windows helper selection and lifetime: new idea not yet covered.** Suggestion: Compare a staged AppContainer/LPAC tool with dedicated-user SRT/Codex approaches for DMW’s narrow workload; test ACL restoration, job limits, breakaway, private desktop, volume support and long-run handle growth without assuming an issue’s root cause. [ADR-0015](../../../adr/0015-tools-run-on-the-hosts-connector.md), [P-6](../../../components/processes.md#p-6--the-tool-run); claims 48–55.

- **GEM-REC-SKILL-11 — Linux backend discovery: new idea not yet covered.** Suggestion: Probe user namespaces, Landlock ABI and required helper availability; preserve network/IPC controls on fallback and distinguish SRT’s socat/rg requirements from bubblewrap itself. [CAP-1/CAP-2](../../../components/capabilities.md#cap-1--facts-come-from-five-places-each-named), [CN-8](../../../components/connector.md#cn-8--permissions-and-isolation-on-the-pc); claims 36–43.

- **GEM-REC-SKILL-12 — Linux observability and nested execution: new idea not yet covered.** Suggestion: Use supported Landlock audit/trace facilities where available, record the effective ABI, and flag weaker nested isolation and inherited descriptors rather than silently treating them as the full tier. [P-6](../../../components/processes.md#p-6--the-tool-run), [canonical logs](../../../adr/0007-thread-log-and-agent-sessions.md); claims 38, 42–43.

- **GEM-REC-SKILL-13 — macOS support contract: design differs from the report’s unconditional recommendation.** Suggestion: Evaluate supported signed-helper inheritance alongside any version-pinned Seatbelt wrapper; test runtime paths, loopback, Mach services and Unix sockets, and retain a fallback when private profile APIs fail. [CN-8](../../../components/connector.md#cn-8--permissions-and-isolation-on-the-pc), [ADR-0015](../../../adr/0015-tools-run-on-the-hosts-connector.md); claims 44–47.

- **GEM-REC-SKILL-14 — Optional Wasm fast path: agrees with the later-runtime direction.** Suggestion: Keep Pyodide as a measured option for suitable pure-Python tasks, separately specify host imports and worker resources, and do not assume WASI compatibility or use it to displace the native embedding flow. [P-4](../../../components/processes.md#p-4--where-tools-run), [vector search](../../../components/vector-search.md); claims 32–35, 78.

- **GEM-REC-SKILL-15 — Runtime and dependency identity: agrees with the reproducibility goal.** Suggestion: Record exact interpreter/build/ABI, SDK and native dependency identities in addition to lockfile and OS/arch; use dependency-only cache reuse only when that complete runtime contract matches. [P-6](../../../components/processes.md#p-6--the-tool-run), [ADR-0018](../../../adr/0018-curated-artifacts-and-local-derived-data.md); claims 60–62, 73.

- **GEM-REC-SKILL-16 — Fetch and execution phases: new idea not yet covered in implementation detail.** Suggestion: For a later Python runtime, resolve/review dependencies and download approved binary artifacts before user runs, then verify offline with read-only caches; explicitly handle missing wheels instead of silently building or fetching. [P-2/P-5](../../../components/processes.md#p-5--only-reviewed-tool-versions-run); claims 61–62, 70.

- **GEM-REC-SKILL-17 — PEP 723 parsing policy: new idea not yet covered.** Suggestion: Keep the current canonical spec’s tool-dependent string caveat, pin the parser/tool version and reject ambiguous templates; a first-line-only subset needs an explicit DMW rule and tests, not attribution to PEP 723. [P-2](../../../components/processes.md#p-2--tools-are-versioned-items-one-script-with-a-declared-interface); claims 63–64.

- **GEM-REC-SKILL-18 — Static checks and pre-review tests: design differs.** Suggestion: Use bounded AST/schema linting to catch obvious mistakes, but keep unmerged native tools from running until an accepted stronger trial runtime exists; generated tests should be supplemented with independent denial fixtures. [P-5/P-12](../../../components/processes.md#p-5--only-reviewed-tool-versions-run), [testing](../../../components/processes.md#testing); claims 68–71.

- **GEM-REC-SKILL-19 — Curator review checklist: agrees with the design; details are new.** Suggestion: Show dependency provenance, exact version, changed capabilities, path handling, secrets/logging, limits, output contract and independent test evidence in the ordinary curator diff; do not equate a passing checklist with proven safety. [P-5/P-12](../../../components/processes.md#p-12--the-tool-building-step-and-self-reference), [ADR-0008](../../../adr/0008-steps-and-workflows-as-pinned-definitions.md); claims 69–72.

- **GEM-REC-SKILL-20 — Approval authority and digest format: design differs.** Suggestion: Reuse main reachability and existing VersionRefs first; if a separate ledger is proposed, define canonical tree encoding, digest exclusions, atomic verification/use and authority-at-review without invalidating historical curator approvals. [content D-2/D-5](../../../components/content.md#d-2--what-a-reference-names), [Johannes intent](../../../sources/johannes-intent-2026-10-20.md); claim 72.

- **GEM-REC-SKILL-21 — Filesystem and private workspaces: agrees with the design.** Suggestion: Stage only explicitly authorized files, check canonical paths and symlink/race behavior, protect harness metadata and approval state, and keep a useful private run-folder path when users decline folder access. [P-6](../../../components/processes.md#p-6--the-tool-run), [CN-8](../../../components/connector.md#cn-8--permissions-and-isolation-on-the-pc), [Johannes Q-81](../../../sources/johannes-intent-2026-10-20.md#answers-to-q-80-condensing-the-v1-workflow-and-q-81-same-day-verbatim); claims 38, 48, 72, 77.

- **GEM-REC-SKILL-22 — Narrow model broker: design differs.** Suggestion: Keep model_use=embedding and the credential-free per-run broker as the working path; treat general completion/HTTP gateways, callsLlm and token budgets as additional proposals, with authenticated operation and destination controls. [P-2/P-6](../../../components/processes.md#p-2--tools-are-versioned-items-one-script-with-a-declared-interface), [CN-9](../../../components/connector.md#cn-9--keys-stay-on-the-pc-by-default-fr-conn-4); claims 56, 66–67.

- **GEM-REC-SKILL-23 — Network and output validation: agrees with the design; extra controls are proposed.** Suggestion: Validate destinations and resolved addresses after redirects, bound data sent through approved services, cap stdout/stderr and schema work, and distinguish domain allowlisting from preventing exfiltration. [MCP quality](../../../components/mcp-endpoint.md#quality), [P-6](../../../components/processes.md#p-6--the-tool-run); claims 38, 56, 58.

- **GEM-REC-SKILL-24 — Environment and result semantics: agrees with the design’s recorded-result approach.** Suggestion: Scrub ambient credentials and define the runtime environment, but distinguish replay of recorded outputs from fresh deterministic execution; include provider-reported model/checkpoint and preprocessing facts where available. [P-6](../../../components/processes.md#p-6--the-tool-run), [V-4/V-6](../../../components/vector-search.md#v-6--queries-are-recorded-so-results-are-reproducible), [ADR-0018](../../../adr/0018-curated-artifacts-and-local-derived-data.md); claims 65–67.

- **GEM-REC-SKILL-25 — Artifact and environment caches: design differs.** Suggestion: Reuse Git blob, rendered-skill and derived-data caches before adding another executable CAS; if adopted, separate artifact/environment identity with immutable publication, locking, verification and copy fallbacks instead of promising zero disk cost. [content D-2](../../../components/content.md#d-2--what-a-reference-names), [P-15](../../../components/processes.md#p-15--local-first-lazy-and-memoised); claims 72–75.

- **GEM-REC-SKILL-26 — Lazy hydration and garbage collection: agrees with the design; leases are new.** Suggestion: Index metadata before hydrating environments, lock publication across processes and retain active-run/runtime leases plus historical rebuild inputs before applying any LRU or idle cleanup. [P-15](../../../components/processes.md#p-15--local-first-lazy-and-memoised), [ADR-0018](../../../adr/0018-curated-artifacts-and-local-derived-data.md); claims 75–76.

- **GEM-REC-SKILL-27 — Canonical provenance: agrees with the design.** Suggestion: Record effective controls, runtime/adapter identity, denials, hashes, tool calls, usage and replay/fresh status in the existing turn/journal path; keep a local approval DB or provider session as derived state. [ADR-0007](../../../adr/0007-thread-log-and-agent-sessions.md), [threads T-4/T-5](../../../components/threads.md#t-4--turns-and-frozen-input), [CN-12](../../../components/connector.md#cn-12--crash-reconnect-and-the-journal); claims 27, 72–76.

- **GEM-REC-SKILL-28 — Capabilities and package provenance: agrees with the design.** Suggestion: Discover and date actual protocol/runtime facts; distinguish official SRT, carderne and Python forks, record Landstrip’s package/backend/license changes, and keep unavailable capabilities unknown. [CAP-1–CAP-5](../../../components/capabilities.md), [ADR-0017](../../../adr/0017-capabilities-as-discovered-facts.md); LIT-389/LIT-409/LIT-420/LIT-452.

- **GEM-REC-SKILL-29 — Sample repair and independent checks: new idea not yet covered.** Suggestion: Treat the CSV artifact as an illustration only; before considering it, resolve digest self-reference, correct contract names, bound input/finite numbers, supply complete runtime/helper mounts and independently enforce process limits. [P-6/testing](../../../components/processes.md#testing); claim 77 and static-review notes above.

- **GEM-REC-SKILL-30 — Measurement and adoption sequence: design differs in scope.** Suggestion: Keep the working local-first path, use a shared fictional conformance corpus for candidate tiers, measure startup/memory/compatibility and denied operations, and present any runtime, manifest, CAS or approval changes to Johannes as advice. [Johannes intent](../../../sources/johannes-intent-2026-10-20.md), [ADR-0015](../../../adr/0015-tools-run-on-the-hosts-connector.md); claims 35, 71, 75, 78.

### Synthesis handoff

Material new evidence: verified 93% product telemetry; actual Homebrew migration and IPC advisory; exact Claude compaction caps; current SRT Windows alpha and helper limits; Landlock audit support; a real PEP 723 parser ambiguity with a now-explicit tool-dependent rule; and distinct current Landstrip packaging/backend/licensing.

Material corrections: AST is not offline enforcement, ACP/MCP configuration is not compulsory mediation, a lockfile/seed is not deterministic execution, and the supplied sample is not a complete launcher. Keep the approved reviewed-Node design honest while evaluating stronger optional isolation. Preserve v1 sentence-transformers first. Retain canonical logs and discovered, dated facts. All speed/security/compatibility gains for DMW remain predictions pending independent fixtures and measurements.

Only [this audit](skills-and-tool-sandboxing.md) was written. No source report, specification, existing literature file, metadata corpus, wiki or index was changed. No containers, benchmarks or runtime installations were created; no cleanup space was reclaimed.

