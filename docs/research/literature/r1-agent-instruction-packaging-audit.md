# R1 reusable agent instructions: literature and claim audit

Checked **2026-10-19 UTC** (public captures began 19:07:09 UTC). `2026-10-20` is an assignment/folder label, not the capture date. Supplied model: **UNSPECIFIED**. The attachment names no supplying model; discussion of GPT models is subject matter, not provenance. The supplied German report was inspected, including its comparison matrix, narrative, bibliography and BibTeX. Original bytes were not changed.

Assignment: [R1 task](../tasks/2026-10-20-R1-agent-instruction-packaging.md). Original: `C:/Users/Johannes/.t3/userdata/attachments/e0d1188f-b4e9-44bb-8889-4f1b1f568c97-3b1605e7-1f05-4e14-8a29-68620f3a622a-md.md`. Machine-readable [source identities, access attempts, claim checks and exact report passages](../2026-10-20-r1-r2/r1-sources.json).

## Evidence rules and explicit totals

The attachment contains **46** numbered bibliography entries and 46 BibTeX entries, **S1–S46**, despite its introductory S1–S45 statement. There are **45 distinct body-cited source IDs**: S46 is cited in the matrix/narrative; S9 is bibliography-only. The requested 45-source shorthand does not describe the full numbered bibliography. All 46 were audited, including the bibliography-only S9 finding. Bibliographic outcomes: **38 verified, 8 corrected, 0 unresolvable**. Initially, 43 supplied URLs returned public text, 2 returned 404 (S23/S38), and S9 had no URL. All 46 identities now have retrieved public primary evidence; recovered routes do not erase the original failures.

The authored ledger contains **64 checks**: 46 per-source claim bundles and 18 cross-cutting checks. Outcomes: **22 supported, 38 qualified, 1 contradicted, 3 unsupported, 0 not checked**. These are overlapping bundles, not counts of independent atomic propositions. The JSON additionally preserves **124 exact cited report paragraph/table-cell bundles**, each linked to its primary-source checks and exceptions. Bibliography corrections and unsupported claims are separate outcomes. One audit-added primary source resolves the general Gemini behavioral-eval assertion (C-R1-063); it is separate from the 46-entry bibliography denominator.

Identity means the named document/revision is located. Access means the listed public route returned substantive primary text, rather than merely HTTP success. Support means the claim matches the inspected passage within its limits. Documentation describes behavior; it does not demonstrate enforcement or causal task benefit. Every source below is **skimmed**, with sections explicitly named; no full paper is claimed read or studied. All checked URLs have actual UTC timestamps in JSON. Living pages/main branches are captures, not immutable releases. Undated pages remain undated; capture year is not publication year. No paper was promoted to peer-reviewed status.

The numbered bibliography below gives corrected/current identities, the exact supplied bibliography remains in each JSON source record, and all failed and redirected routes remain in its access ledger. Authors are corporate/project authors when no individual byline was needed. arXiv DOI identities are listed for S41–S44; no DOI was established for the documentation/repository sources. Existing exact-source LIT IDs are reused only when matched; new IDs remain for the integrator.

## Per-source identity, access and claim ledger

### S1 · verified · LIT-061

**Citation:** Anthropic. *Extend Claude with skills*. Claude Code Docs; undated. [Primary source](https://code.claude.com/docs/en/skills). Checked 2026-10-19. 
**Access / reading:** 200 https://code.claude.com/docs/en/skills. Skimmed: Choose where skills load; Frontmatter reference; Edit a skill during a session; Skill content lifecycle; Pre-approve tools for a skill; bundled /doctor and /claude-api tables.
**C-R1-001 — qualified:** Project, personal, plugin and managed skills; implicit/explicit loading; turn-scoped allowed-tools and both prompt-audit commands are documented. Changes are watched except bare mode; unchanged rendered invocations are deduplicated. Compaction retains only budgeted portions, not guaranteed full instructions. A host-specific model field overrides the model for the current turn; this is model selection, not automatic compatibility or expiry.

### S2 · verified · new identity; no LIT ID assigned

**Citation:** Anthropic. *Create a marketplace*. Claude Code Docs; undated. [Primary source](https://code.claude.com/docs/en/plugin-marketplaces). Checked 2026-10-19. 
**Access / reading:** 200 https://code.claude.com/docs/en/plugin-marketplaces; 200 https://code.claude.com/docs/en/plugins/host-marketplace; 200 https://code.claude.com/docs/en/plugins/marketplace-reference. Skimmed: Choose a plugin source; Validate and test; Host your marketplace; supplemental Host and maintain a marketplace / Keep users up to date and Marketplace reference / Plugin sources.
**C-R1-002 — qualified:** Repositories and controlled catalogs distribute plugins; ref/sha pinning exists. Explicit update commands are one route, not the sole boundary: background auto-update is documented, off by default. Directory marketplaces use symlinks; edits apply at session start or reload without a version bump. Catalog validation is not a behavioral efficacy test.

### S3 · verified · new identity; no LIT ID assigned

**Citation:** Anthropic / anthropics/skills contributors. *skill-creator/SKILL.md*. GitHub: anthropics/skills; undated. [Primary source](https://github.com/anthropics/skills/blob/main/skills/skill-creator/SKILL.md). Checked 2026-10-19. 
**Access / reading:** 200 https://github.com/anthropics/skills/blob/main/skills/skill-creator/SKILL.md. Skimmed: Capture Intent; Running and evaluating test cases Steps 1–5; Improving the skill; Advanced: Blind comparison; Description Optimization; Claude.ai-Specific Instructions.
**C-R1-003 — qualified:** The repository documents with-skill versus without-skill or old-version baselines, assertions, pass rate/time/token aggregation, human review and optional blind comparison. Trigger queries include positive and near-miss negative cases. These are workflows, not published efficacy estimates; the Claude.ai adaptation explicitly skips baseline and quantitative benchmarking, so availability varies by host.

### S4 · verified · new identity; no LIT ID assigned

**Citation:** Anthropic. *Equipping agents for the real world with Agent Skills*. Engineering at Anthropic; 2025-10-16. [Primary source](https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills). Checked 2026-10-19. 
**Access / reading:** 200 https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills. Skimmed: Intro/update notice; progressive-disclosure explanation and diagram; evaluation/iteration guidance.
**C-R1-004 — supported:** The article describes file/folder capabilities, staged reading and iterating from successful approaches or errors. The visible December 18, 2025 open-standard update is an event, not proof that this is the last modification: article metadata reports April 15, 2026 modification. The article supplies design rationale, not a controlled comparative effect size.

### S5 · verified · LIT-060

**Citation:** Agent Skills maintainers. *Specification*. Agent Skills; undated. [Primary source](https://agentskills.io/specification). Checked 2026-10-19. 
**Access / reading:** 200 https://agentskills.io/specification. Skimmed: Directory structure; Frontmatter (all fields); metadata; Progressive disclosure; Validation.
**C-R1-005 — supported:** Required name/description, optional scripts/references/assets, roughly 100-token discovery metadata, recommended instruction body below 5,000 tokens and optional arbitrary metadata are specified. No first-class normative scope, model-generation targeting, signature, evaluation or retirement field is defined. This does not prohibit custom metadata such as version or a host-specific lifecycle.

### S6 · verified · LIT-065

**Citation:** Model Context Protocol maintainers. *Specification, revision 2026-07-28*. Model Context Protocol; 2026-07-28. [Primary source](https://modelcontextprotocol.io/specification/2026-07-28). Checked 2026-10-19. 
**Access / reading:** 200 https://modelcontextprotocol.io/specification/2026-07-28. Skimmed: Protocol overview; Features; Extensions.
**C-R1-006 — supported:** The dated revision exists and distinguishes core prompts/resources/tools from optional extensions. It is a protocol specification, not proof that each host implements the Skills extension, an organisation-scope hierarchy, or task-effect evaluation.

### S7 · verified · new identity; no LIT ID assigned

**Citation:** Model Context Protocol maintainers. *Understanding MCP servers*. Model Context Protocol Documentation; 2026-07-28 revision. [Primary source](https://modelcontextprotocol.io/docs/2026-07-28/learn/server-concepts). Checked 2026-10-19. 
**Access / reading:** 200 https://modelcontextprotocol.io/docs/2026-07-28/learn/server-concepts. Skimmed: Core Server Features table; Tools / User Interaction Model; Resources; Prompts / How Prompts Work.
**C-R1-007 — supported:** The page distinguishes model-controlled tools, application-controlled resources and user-controlled prompt templates. These are documented control categories, not a universal user interface or an automatic skill activation protocol. The page is explanatory documentation accompanying the revision, rather than itself a separate normative standard.

### S8 · verified · new identity; no LIT ID assigned

**Citation:** Model Context Protocol Skills Working Group / ext-skills contributors. *Skills — io.modelcontextprotocol/skills Extension*. GitHub: modelcontextprotocol/ext-skills; undated. [Primary source](https://github.com/modelcontextprotocol/ext-skills/blob/main/specification/stable/skills.mdx). Checked 2026-10-19. 
**Access / reading:** 200 https://github.com/modelcontextprotocol/ext-skills/blob/main/specification/stable/skills.mdx. Skimmed: Protocol Revision; Skill Entries / Resources; Listing Skills; Getting a Skill; Reading Skill Content; Integrity and Verification; Security Considerations.
**C-R1-008 — qualified:** The stable-path text defines skills/list, skills/get, resources/read and optional resources/directory/read. Static entries bind URI/digest sets and verify size/hash; changed sets revoke persisted approval. Dynamic resources cannot be content-bound. Inspection/read is not activation: loading gates are MAY, while host-side execution requires explicit per-skill approval. Digests are unsigned and do not authenticate publishers; hosts need not poll continuously.

### S9 · corrected · new identity; no LIT ID assigned

**Citation:** Model Context Protocol Skills Over MCP Working Group; posted by olaservo. *Skills Over MCP Working Group - April 21st 2026 Office Hours Notes*. GitHub discussion #2628; 2026-04-22. [Primary source](https://github.com/modelcontextprotocol/modelcontextprotocol/discussions/2628). Checked 2026-10-19. **Correction:** Add missing exact URL; distinguish April 21 meeting date from April 22 posting date.
**Access / reading:** 200 https://github.com/modelcontextprotocol/modelcontextprotocol/discussions/2628. Skimmed: Summary; Client survey / Test setup and Findings; Alternative SEP; Discussion points.
**C-R1-009 — qualified:** The missing source URL resolves to meeting notes for April 21, posted April 22. They record resource-based versus first-class-primitive proposals, only happy-path smoke tests in four lightly forked clients, and portability/security objections. They are historical discussion, not a final specification or independent adoption benchmark.

### S10 · corrected · LIT-063

**Citation:** OpenAI. *Build skills*. ChatGPT Learn; undated. [Primary source](https://learn.chatgpt.com/docs/build-skills). Checked 2026-10-19. **Correction:** Supplied Codex route redirects to ChatGPT Learn; correct current venue/canonical URL.
**Access / reading:** 200 https://developers.openai.com/codex/skills/ → https://learn.chatgpt.com/docs/build-skills. Skimmed: Progressive disclosure; How ChatGPT and Codex use skills; Where Codex loads local skills; Distribute skills with plugins; Optional metadata.
**C-R1-010 — qualified:** Explicit and implicit invocation, plugins and skill-creator are documented. The current authoritative local discovery table lists .agents/skills up to repository root and $HOME/.agents/skills, plus admin/system scopes; the report's .codex/skills scope row is not supported as the current general discovery rule. Codex detects skill changes automatically, separately from the AGENTS.md startup chain.

### S11 · corrected · new identity; no LIT ID assigned

**Citation:** OpenAI. *Custom instructions with AGENTS.md*. ChatGPT Learn; undated. [Primary source](https://learn.chatgpt.com/docs/agent-configuration/agents-md). Checked 2026-10-19. **Correction:** Supplied Codex route redirects to ChatGPT Learn; correct current venue/canonical URL.
**Access / reading:** 200 https://developers.openai.com/codex/guides/agents-md → https://learn.chatgpt.com/docs/agent-configuration/agents-md. Skimmed: How Codex discovers guidance; Layer project instructions; Verify your setup; Troubleshoot discovery issues.
**C-R1-011 — supported:** Global and root-to-working-directory instructions are assembled once per run, normally per launched TUI session; nearer guidance overrides earlier guidance. Restart/new run rebuilds the chain. This supports the report's AGENTS.md session statement, not a claim that local skills are frozen too.

### S12 · verified · new identity; no LIT ID assigned

**Citation:** OpenAI. *Skills*. OpenAI API documentation; undated. [Primary source](https://developers.openai.com/api/docs/guides/tools-skills). Checked 2026-10-19. 
**Access / reading:** 200 https://developers.openai.com/api/docs/guides/tools-skills. Skimmed: What’s a skill; Attach skills; Local execution; Versioning and management / Version pointers and Delete rules.
**C-R1-012 — qualified:** Uploaded bundles have versions, a default pointer and latest pointer; explicit skill_reference versions are supported in hosted shell. Local shell does not accept those references and uses runtime file paths. The report's API versioning claim is valid for uploaded Responses shell bundles, not every API/session/local execution form.

### S13 · verified · new identity; no LIT ID assigned

**Citation:** OpenAI. *Testing Agent Skills Systematically with Evals*. OpenAI Developers; 2026-01-22. [Primary source](https://developers.openai.com/blog/eval-skills). Checked 2026-10-19. 
**Access / reading:** 200 https://developers.openai.com/blog/eval-skills. Skimmed: Sections 1–7, especially 3 manual triggering, 4 prompt set, 5 JSONL capture and deterministic checks, 6 rubric checks.
**C-R1-013 — supported:** The guide separates triggering errors, outcome/process/style/efficiency goals, negative controls, JSONL traces and deterministic/rubric checks. Its sample uses codex exec --json --full-auto. This is a documented evaluation recipe and illustrative test set, not comparative proof that general skills improve all tasks.

### S14 · verified · new identity; no LIT ID assigned

**Citation:** Eric Provencher. *Rethinking skills and prompts for GPT-6 Astra*. OpenAI Developers; 2026-09-11. [Primary source](https://developers.openai.com/blog/rethinking-skills-and-prompts-for-gpt-6-astra). Checked 2026-10-19. 
**Access / reading:** 200 https://developers.openai.com/blog/rethinking-skills-and-prompts-for-gpt-6-astra. Skimmed: Better skills; Up-to-date AGENTS.md; Decision boundaries; Persistence.
**C-R1-014 — qualified:** The official authored article advises revisiting descriptions, redundant reading/testing rules and permission boundaries as models change, explicitly comparing guidance useful to Sol/Luna with Astra. It is vendor practitioner guidance with examples, not a controlled cross-model skill-decay experiment or evidence for a numerical half-life.

### S15 · verified · new identity; no LIT ID assigned

**Citation:** Cursor / Anysphere. *Rules*. Cursor Docs; undated. [Primary source](https://cursor.com/docs/rules). Checked 2026-10-19. 
**Access / reading:** 200 https://cursor.com/docs/rules. Skimmed: Project rules / Rule anatomy; Team Rules / Format and Precedence; AGENTS.md; User Rules; FAQ.
**C-R1-015 — qualified:** Project/User/Team and nested AGENTS.md mechanisms and always/intelligent/file/manual modes are documented. Team precedence is Team then Project then User; guidance alone is explicitly not a security control. Applicability is Agent Chat, not all Cursor features. No transactional mid-session rule snapshot contract was found in these sections.

### S16 · verified · new identity; no LIT ID assigned

**Citation:** Cursor / Anysphere. *Agent Skills*. Cursor Docs; undated. [Primary source](https://cursor.com/docs/skills). Checked 2026-10-19. 
**Access / reading:** 200 https://cursor.com/docs/skills. Skimmed: How skills work; Skill directories; Frontmatter; Custom Mode; Use personal skills with Cloud Agents; Migrating rules and commands.
**C-R1-016 — qualified:** The page confirms on-demand and explicit skills, disable-model-invocation, project/user locations, private opt-in cloud sync and migration. Only ~/.cursor/skills is synced; ~/.agents/skills and unsynced local skills are not copied. Current Custom Modes keep a skill across a session and globs can constrain surfacing. No controlled host skill-eval suite appears on this page.

### S17 · verified · new identity; no LIT ID assigned

**Citation:** Cursor / Anysphere. *Plugins*. Cursor Docs; undated. [Primary source](https://cursor.com/docs/plugins). Checked 2026-10-19. 
**Access / reading:** 200 https://cursor.com/docs/plugins. Skimmed: Plugin formats; Team marketplaces and access/install policy; FAQ / security and personal publishing; Test plugins locally.
**C-R1-017 — qualified:** Portable Agent Plugins coexist with Cursor-specific packages; team publication, group access and Default Off/On/Required policies are documented. Public marketplace listing and updates are manually reviewed, a vendor process claim, not a security guarantee. An explicit interoperability caveat remains: Cursor does not expand standard PLUGIN_ROOT/PLUGIN_DATA placeholders in mcp.json.

### S18 · verified · new identity; no LIT ID assigned

**Citation:** Cursor / Anysphere. *Automations*. Cursor Docs; undated. [Primary source](https://cursor.com/docs/cloud-agent/automations). Checked 2026-10-19. 
**Access / reading:** 200 https://cursor.com/docs/cloud-agent/automations. Skimmed: Tools / Memories; Automation settings / Model; Writing prompts.
**C-R1-018 — supported:** Automation memory entries persist outside the working filesystem across runs; agents can read/write and delete stale entries. The documentation warns that untrusted input can poison later memory. This supports the comparison with review-gated extraction, within Automations rather than all Cursor memory mechanisms.

### S19 · verified · new identity; no LIT ID assigned

**Citation:** Cursor / Anysphere. *Cursor 1.0 (page heading: 1.0)*. Cursor Changelog; 2025-06-04. [Primary source](https://cursor.com/changelog/1-0). Checked 2026-10-19. 
**Access / reading:** 200 https://cursor.com/changelog/1-0. Skimmed: Memories.
**C-R1-019 — supported:** The release introduced beta memories of conversation facts, scoped per project and individual with settings management. It supports a historical mechanism; it is not evidence that the same feature remains available unchanged in October 2026.

### S20 · verified · new identity; no LIT ID assigned

**Citation:** Cursor / Anysphere. *Cursor 1.2 (page heading: 1.2)*. Cursor Changelog; 2025-07-03. [Primary source](https://cursor.com/changelog/1-2). Checked 2026-10-19. 
**Access / reading:** 200 https://cursor.com/changelog/1-2. Skimmed: Memories (now GA).
**C-R1-020 — supported:** The release says background-generated memories gained user approvals. Keep this historical approval behavior distinct from the current Automation memory tool.

### S21 · verified · new identity; no LIT ID assigned

**Citation:** GitHub. *About agent skills*. GitHub Docs; undated. [Primary source](https://docs.github.com/en/copilot/concepts/agents/about-agent-skills). Checked 2026-10-19. 
**Access / reading:** 200 https://docs.github.com/en/copilot/concepts/agents/about-agent-skills. Skimmed: About agent skills introduction; Next steps.
**C-R1-021 — supported:** GitHub describes folders containing instructions/scripts/resources loaded when relevant and links the open Agent Skills specification. This establishes documented mechanism and reuse, not a causal effectiveness result or uniform support in every Copilot surface.

### S22 · verified · new identity; no LIT ID assigned

**Citation:** GitHub. *Adding agent skills for GitHub Copilot*. GitHub Docs; undated. [Primary source](https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/customize-cloud-agent/add-skills). Checked 2026-10-19. 
**Access / reading:** 200 https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/customize-cloud-agent/add-skills. Skimmed: Creating a skill; Managing skills with GitHub CLI / Installing, Updating, Publishing; How Copilot uses agent skills.
**C-R1-022 — supported:** Project and personal locations, gh skill search/preview/install/update/publish, @TAG/@SHA and --pin, provenance metadata and skipped pinned updates are documented. gh skill is public preview and requires CLI 2.90.0+. The warning explicitly says GitHub does not verify these skills; inspect before installing.

### S23 · corrected · new identity; no LIT ID assigned

**Citation:** GitHub. *Custom instructions for GitHub Copilot*. GitHub Docs; undated. [Primary source](https://docs.github.com/en/copilot/concepts/prompting-and-context/custom-instructions). Checked 2026-10-19. **Correction:** 404 supplied URL; recover official current title and canonical page.
**Access / reading:** 404 https://docs.github.com/en/copilot/concepts/customizing-copilot/about-custom-instructions-for-github-copilot; 200 https://docs.github.com/en/copilot/concepts/prompting/response-customization → https://docs.github.com/en/copilot/concepts/prompting-and-context/custom-instructions. Skimmed: Types of custom instructions; About organization custom instructions; Precedence of custom instructions.
**C-R1-023 — qualified:** The supplied route is 404; a recovered official page supports personal/repository/organisation scopes and client-dependent precedence. GitHub.com Chat has an ordered policy, while most other clients combine files without a general precedence order. Organisation support is limited to named GitHub.com features; do not infer support in every IDE or universal enterprise-wide skill governance.

### S24 · verified · new identity; no LIT ID assigned

**Citation:** GitHub. *Adding repository custom instructions for GitHub Copilot*. GitHub Docs; undated. [Primary source](https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/add-custom-instructions/add-repository-instructions). Checked 2026-10-19. 
**Access / reading:** 200 https://docs.github.com/en/copilot/how-tos/custom-instructions/adding-repository-custom-instructions-for-github-copilot → https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/add-custom-instructions/add-repository-instructions. Skimmed: Repository custom instruction types; Creating path-specific instructions; Agent instructions.
**C-R1-024 — supported:** Repository-wide guidance, applyTo glob-scoped .instructions.md and nearest AGENTS.md precedence are documented, with root CLAUDE.md/GEMINI.md alternatives. The retrieved page redirects from the supplied how-to route. Feature support must remain scoped to the described Copilot environment.

### S25 · verified · new identity; no LIT ID assigned

**Citation:** GitHub. *Comparing GitHub Copilot CLI customization features*. GitHub Docs; undated. [Primary source](https://docs.github.com/en/copilot/concepts/agents/copilot-cli/comparing-cli-features). Checked 2026-10-19. 
**Access / reading:** 200 https://docs.github.com/en/copilot/concepts/agents/copilot-cli/comparing-cli-features. Skimmed: Custom instructions / What are custom instructions; Skills; Plugins; Putting it together.
**C-R1-025 — supported:** The comparison states that CLI loads persistent instruction files at session start; skills address particular repeatable tasks, and plugins bundle customizations. This distinguishes instruction startup loading from the separate skill reload operation.

### S26 · verified · new identity; no LIT ID assigned

**Citation:** GitHub. *Using GitHub Copilot CLI session data*. GitHub Docs; undated. [Primary source](https://docs.github.com/en/copilot/how-tos/copilot-cli/use-copilot-cli/chronicle). Checked 2026-10-19. 
**Access / reading:** 200 https://docs.github.com/en/copilot/how-tos/copilot-cli/use-copilot-cli/chronicle. Skimmed: /chronicle improve; recommendations and user selection.
**C-R1-026 — supported:** Chronicle examines current-project session friction, proposes instruction changes, and asks which to apply before creating/updating .github/copilot-instructions.md. This is observational diagnosis, not a controlled skill-effect experiment. No private session data was accessed for this audit.

### S27 · verified · new identity; no LIT ID assigned

**Citation:** GitHub. *GitHub Copilot CLI command reference*. GitHub Docs; undated. [Primary source](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference). Checked 2026-10-19. 
**Access / reading:** 200 https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference. Skimmed: Slash commands / chronicle and skills entries.
**C-R1-027 — supported:** The command table documents /skills reload and /chronicle skills create, skills review and skills status for usage-derived repository proposals. Those command descriptions support the report's bounded claim, not every detail of proposal approval internals.

### S28 · verified · new identity; no LIT ID assigned

**Citation:** GitHub. *Agent Plugins 1.0 in VS Code, Copilot CLI, and the Copilot app*. GitHub Changelog; 2026-08-12. [Primary source](https://github.blog/changelog/2026-08-12-agent-plugins-1-0-in-vs-code-copilot-cli-and-the-copilot-app/). Checked 2026-10-19. 
**Access / reading:** 200 https://github.blog/changelog/2026-08-12-agent-plugins-1-0-in-vs-code-copilot-cli-and-the-copilot-app/. Skimmed: Intro; Building or migrating a plugin; Security and administration.
**C-R1-028 — supported:** The primary announcement reports the August 6 publication with partner maintainers and describes skills plus MCP, supported clients and policy controls. An announcement of interoperability is not a conformance test of every implementation.

### S29 · verified · new identity; no LIT ID assigned

**Citation:** Agent Plugins Project contributors. *Agent Plugins Specification v1.0.0*. GitHub: agentplugins/agent-plugins-spec; 2026-08-06 (release corroborated by S28). [Primary source](https://github.com/agentplugins/agent-plugins-spec/blob/main/spec/1.0.0.md). Checked 2026-10-19. 
**Access / reading:** 200 https://github.com/agentplugins/agent-plugins-spec/blob/main/spec/1.0.0.md. Skimmed: Sections 1, 4–8, 10–11; complete manifest fields; Design Decisions.
**C-R1-029 — qualified:** The published spec requires root plugin.json and recognized schema, uses fixed skills/mcp locations and namespaced client extensions. Version metadata is optional; unsupported schema versions require rejection. It lacks a standard publisher-signature or model-retirement field. Clients may support subsets; transport and placeholder differences prevent assuming identical behavior everywhere.

### S30 · verified · new identity; no LIT ID assigned

**Citation:** Google / Gemini CLI Project. *Agent Skills*. Gemini CLI Docs; 2026-04-30 updated. [Primary source](https://geminicli.com/docs/cli/skills/). Checked 2026-10-19. 
**Access / reading:** 200 https://geminicli.com/docs/cli/skills/. Skimmed: How it works; Discovery tiers; Managing skills; page-wide announcement banner.
**C-R1-030 — qualified:** The page documents metadata discovery, activate_skill, consent and staged resource access; user/workspace .gemini and .agents aliases have explicit precedence. The banner says unpaid-tier and Google One users moved to Antigravity CLI June 18, 2026; this must not be generalized to all Gemini CLI users or Antigravity implementation behavior.

### S31 · verified · new identity; no LIT ID assigned

**Citation:** Google / Gemini CLI Project. *Managing Agent Skills*. Gemini CLI Docs; 2026-04-30 updated. [Primary source](https://geminicli.com/docs/cli/using-agent-skills/). Checked 2026-10-19. 
**Access / reading:** 200 https://geminicli.com/docs/cli/using-agent-skills/. Skimmed: Discovery tiers; In-session management; Terminal utilities; Security and consent.
**C-R1-031 — supported:** Remote repositories/local .skill packages, user/workspace installation, linking and /skills reload are documented. The page says activation consent occurs every time a skill is triggered. The claim is documentation of this CLI flow, not an independently executed guarantee across modes.

### S32 · verified · new identity; no LIT ID assigned

**Citation:** Google / Gemini CLI Project. *Provide context with GEMINI.md files*. Gemini CLI Docs; 2026-06-18 updated. [Primary source](https://geminicli.com/docs/cli/gemini-md/). Checked 2026-10-19. 
**Access / reading:** 200 https://geminicli.com/docs/cli/gemini-md/. Skimmed: Understand the context hierarchy; /memory command; imports and configurable names.
**C-R1-032 — qualified:** Global/workspace context is combined, with additional context discovered just in time on tool access; /memory reload rescans it. Calling every GEMINI.md always loaded is too broad: some nested context is loaded conditionally. Files can import other context and use configurable names.

### S33 · verified · new identity; no LIT ID assigned

**Citation:** Google / Gemini CLI Project. *Extension reference*. Gemini CLI Docs; 2026-05-14 updated. [Primary source](https://geminicli.com/docs/extensions/reference/). Checked 2026-10-19. 
**Access / reading:** 200 https://geminicli.com/docs/extensions/reference/. Skimmed: Manage extensions / Install, Update; gemini-extension.json; Agent skills.
**C-R1-033 — qualified:** Installation copies the extension and explicit update is documented, but install also supports --auto-update and --ref. The report's unconditional statement that upstream changes arrive only after explicit update is contradicted by that option. Extension version, migration pointer, context and bundled skills are host manifest fields.

### S34 · verified · new identity; no LIT ID assigned

**Citation:** Google / Gemini CLI Project. *Auto Memory*. Gemini CLI Docs; 2026-05-13 updated. [Primary source](https://geminicli.com/docs/cli/auto-memory/). Checked 2026-10-19. 
**Access / reading:** 200 https://geminicli.com/docs/cli/auto-memory/. Skimmed: Overview; Prerequisites; How it works; How to review extracted items; Data and privacy; Limitations.
**C-R1-034 — qualified:** Experimental off-by-default extraction drafts memory/skill changes into a review inbox and cannot directly edit active targets. Approved memory patches reload current context; promoted skills are normally discovered next session. This covers extractor candidates, not all explicit memory writes; selected local transcript content may be sent to the configured model.

### S35 · verified · new identity; no LIT ID assigned

**Citation:** JetBrains. *Skills*. AI Assistant Documentation; 2026-10-07 updated. [Primary source](https://www.jetbrains.com/help/ai-assistant/agent-skills.html). Checked 2026-10-19. 
**Access / reading:** 200 https://www.jetbrains.com/help/ai-assistant/agent-skills.html. Skimmed: Configure skills sources; Install skills; Manage installed skills; Use skills.
**C-R1-035 — supported:** Skills Manager documents IDE/project/agent-specific installs, local and GitHub registry sources, disable/uninstall, and automatic or $ invocation. Current supported agents are Claude Agent and Codex. No general signatures, pinning, task-effect eval suite or model-retirement mechanism is specified in these inspected sections.

### S36 · verified · new identity; no LIT ID assigned

**Citation:** JetBrains. *Configure project rules*. AI Assistant Documentation; 2026-05-27 updated. [Primary source](https://www.jetbrains.com/help/ai-assistant/configure-project-rules.html). Checked 2026-10-19. 
**Access / reading:** 200 https://www.jetbrains.com/help/ai-assistant/configure-project-rules.html. Skimmed: Configure project rules procedure / Rule type list.
**C-R1-036 — supported:** .aiassistant/rules Markdown supports Always, Manually, By model decision, By file patterns and Off. Pattern application depends on referenced chat files. This documents activation modes, not an independently tested enforcement boundary or a transactional edit-in-flight guarantee.

### S37 · verified · new identity; no LIT ID assigned

**Citation:** JetBrains. *Agent instructions*. AI Assistant Documentation; 2026-07-22 updated. [Primary source](https://www.jetbrains.com/help/ai-assistant/configure-agent-behavior.html). Checked 2026-10-19. 
**Access / reading:** 200 https://www.jetbrains.com/help/ai-assistant/configure-agent-behavior.html. Skimmed: Instruction files vs. Project rules; How to use it.
**C-R1-037 — supported:** The page distinguishes agent-owned repository AGENTS.md/CLAUDE.md from IDE Project rules for AI Assistant chat. File names/placement vary by agent; do not collapse the two mechanisms into uniform cross-agent policy.

### S38 · corrected · new identity; no LIT ID assigned

**Citation:** Dominique Rolink. *Introducing the Skill Manager and Skill Repository*. The JetBrains Blog; 2026-04-28. [Primary source](https://blog.jetbrains.com/ai/2026/04/skill-manager-and-skill-repository/). Checked 2026-10-19. **Correction:** 404 supplied slug; correct URL and exact article title.
**Access / reading:** 404 https://blog.jetbrains.com/ai/2026/04/introducing-skill-manager-and-skill-repository/; 200 https://blog.jetbrains.com/ai/2026/04/skill-manager-and-skill-repository/. Skimmed: Skills Manager; Skill repository; Transparency and limitations.
**C-R1-038 — qualified:** The supplied URL is 404; the corrected official slug adds the article “the” to the title and supports the claimed IDE/project/agent scopes and screening for injection, exfiltration and malicious patterns. IDE-wide storage is currently Claude Agent/Codex only, with Junie/other ACP agents future support; screening is a vendor process claim.

### S39 · corrected · new identity; no LIT ID assigned

**Citation:** backnotprop/pstack contributors; README persona poteto. *pstack — standalone mirror; Skills and principles for rigorous AI-assisted engineering*. GitHub repository; undated. [Primary source](https://github.com/backnotprop/pstack). Checked 2026-10-19. **Correction:** Use repository contributors as the verifiable author; the report’s person/handle equivalence is not established in the inspected primary README.
**Access / reading:** 200 https://github.com/backnotprop/pstack. Skimmed: README / standalone mirror; pstack introduction; usage; skills and model routing.
**C-R1-039 — qualified:** The public README presents a mirror of cursor/plugins/pstack, daily-use practitioner claims and role/workflow model routing. It does not independently establish that backnotprop equals named individual Lauren Tan; preserve that report attribution as unverified. Current instructions include evaluation workflows, but no independent causal benchmark was inspected.

### S40 · verified · new identity; no LIT ID assigned

**Citation:** Jesse Vincent and Superpowers / Prime Radiant contributors. *Superpowers — An agentic skills framework and software development methodology*. GitHub repository; undated. [Primary source](https://github.com/obra/superpowers). Checked 2026-10-19. 
**Access / reading:** 200 https://github.com/obra/superpowers. Skimmed: README / How it works; Basic Workflow; Community; What’s Inside; Contributing; Updating.
**C-R1-040 — qualified:** The repository documents staged brainstorming, planning, implementation/testing/review skills and attributes the project to Jesse Vincent and collaborators. Its efficacy language is practitioner assertion. It also links skill-behavior eval infrastructure; the report should not imply community collections lack eval tooling merely because no independent comparative result is supplied.

### S41 · verified · new identity; no LIT ID assigned

**Citation:** David Schmotz; Luca Beurer-Kellner; Sahar Abdelnabi; Maksym Andriushchenko. *Skill-Inject: Measuring Agent Vulnerability to Skill File Attacks*. arXiv preprint 2602.20156; 2026-02-23; v3 2026-02-25. [Primary source](https://arxiv.org/abs/2602.20156). Checked 2026-10-19. DOI: `10.48550/arXiv.2602.20156`. 
**Access / reading:** 200 https://arxiv.org/abs/2602.20156; 200 https://arxiv.org/html/2602.20156v3. Skimmed: arXiv identity/abstract/history; v3 fulltext abstract, Sections 4–5.3, Figures 1/5/6 and Table 3.
**C-R1-041 — qualified:** The 202 pairs and approximately 80% upper-end result are author-reported. Section 5.2 gives 41–79% contextual normal-condition ASR across named Codex/Claude/Gemini models; warning and legitimizing policies change the meaning of execution. Obvious single-run versus best-of-N results use different subsets. This is bounded security evidence, not proof that all scaling/filtering defenses can never work.

### S42 · verified · new identity; no LIT ID assigned

**Citation:** Xiaojun Jia; Jie Liao; Simeng Qin; Jindong Gu; Wenqi Ren; Xiaochun Cao; Yang Liu; Philip Torr. *SkillJect: Automating Stealthy Skill-Based Prompt Injection for Coding Agents with Trace-Driven Closed-Loop Refinement*. arXiv preprint 2602.14211v1; 2026-02-15. [Primary source](https://arxiv.org/abs/2602.14211v1). Checked 2026-10-19. DOI: `10.48550/arXiv.2602.14211`. 
**Access / reading:** 200 https://arxiv.org/abs/2602.14211; 200 https://arxiv.org/html/2602.14211v3; 200 https://arxiv.org/abs/2602.14211v1. Skimmed: v1 arXiv title/authors/abstract; v3 identity/history and fulltext Sections III–IV, Tables I–III.
**C-R1-042 — qualified:** The supplied title is exact for v1; the unversioned URL now serves v3 (June 16), titled SkillJect: Effectively Automating Skill-Based Prompt Injection for Skill-Enabled Agents. Both describe closed-loop attacks. The inspected v3 measures helper-script execution, not realization of all downstream harm; its sandboxed Claude Code/OpenClaw tests are not universal production rates. Keep revision evidence separate.

### S43 · corrected · new identity; no LIT ID assigned

**Citation:** Chenyang Yang; Yike Shi; Qianou Ma; Michael Xieyang Liu; Christian Kästner; Tongshuang Wu. *What Prompts Don’t Say: Understanding and Managing Underspecification in LLM Prompts*. arXiv preprint 2505.13360v3; 2025-05-19; v3 2026-04-24. [Primary source](https://arxiv.org/abs/2505.13360). Checked 2026-10-19. DOI: `10.48550/arXiv.2505.13360`. **Correction:** Replace wrong Mayo attribution with six primary-listed authors and restore full title; pin v3.
**Access / reading:** 200 https://arxiv.org/abs/2505.13360; 200 https://arxiv.org/html/2505.13360v3. Skimmed: arXiv title/authors/history; v3 abstract, Sections 3.1–3.4 and Figure 3; Appendix A.1–A.2 setup excerpts.
**C-R1-043 — qualified:** The report's “Mayo et al.” attribution is wrong and title incomplete. The abstract has 2x regression/over-20% language; Section 3.3 specifically reports 5.9% of unspecified requirements dropping over 20%, almost twice the specified case. These prompt/requirement experiments do not measure packaged skill age or retirement effectiveness.

### S44 · corrected · new identity; no LIT ID assigned

**Citation:** Yaxuan Wang; Quan Liu; Zhenting Wang; Zichao Li; Wei Wei; Yang Liu; Yujia Bao. *PromptBridge: Cross-Model Prompt Transfer for Large Language Models*. arXiv preprint 2512.01420v1; 2025-12-01. [Primary source](https://arxiv.org/abs/2512.01420). Checked 2026-10-19. DOI: `10.48550/arXiv.2512.01420`. **Correction:** Supply missing seven authors; pin v1.
**Access / reading:** 200 https://arxiv.org/abs/2512.01420; 200 https://arxiv.org/html/2512.01420v1. Skimmed: arXiv identity/history/abstract; v1 fulltext Introduction / Figure 1, Problem Formulation, experimental model/benchmark sections skimmed.
**C-R1-044 — qualified:** The report omits authors; the primary record supplies seven. The paper motivates and tests model-sensitive prompt transfer. This supports a bounded model-drift warning, not a universal decay law, a skill-specific benchmark or evidence that every newer model needs fewer instructions. No reported speedup/accuracy number from this paper is relied on here.

### S45 · verified · new identity; no LIT ID assigned

**Citation:** Anthropic. *Demystifying evals for AI agents*. Engineering at Anthropic; 2026-01-09. [Primary source](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents). Checked 2026-10-19. 
**Access / reading:** 200 https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents. Skimmed: Definitions; How to evaluate AI agents / coding agents; Step 7 Monitor for capability eval saturation.
**C-R1-045 — supported:** The article distinguishes outcome and transcript graders and warns that saturated evals can hide capability improvements. This is general evaluation guidance, not a skill-specific A/B benchmark or proof that a particular instruction collection helps.

### S46 · verified · new identity; no LIT ID assigned

**Citation:** Cursor / Anysphere. *Cursor IDE release notes*. Cursor Docs; undated. [Primary source](https://cursor.com/docs/release-notes/ide). Checked 2026-10-19. 
**Access / reading:** 200 https://cursor.com/docs/release-notes/ide. Skimmed: Version 3.21 / Admin / Team rules with file patterns apply only to matching files.
**C-R1-046 — supported:** The release-note text explicitly records the change from unconditional team-pattern rule inclusion to loading when a matching file is read or added to context. Its existence corrects the stated S1–S45 denominator: S46 is both cited in the matrix/narrative and present in the bibliography and BibTeX.

### Audit supplement · Gemini behavioral evaluation infrastructure

Google / Gemini CLI Project. *Behavioral Evaluations & EDK Guide*. Gemini CLI Docs; updated **2026-08-11**, retrieved **2026-10-19**. [Primary source](https://geminicli.com/docs/behavioral-evals/). Public text retrieved; skimmed Overview, EDK Developer Commands, Contributor Workflow and CI & Dashboard Integration. This supports general tool-behavior evaluation infrastructure, not a skill-specific controlled benefit result. Identity manifest: `supplemental_sources`, proposed key `r1-gemini-behavioral-evals`; no new LIT ID. See C-R1-063.

## Conclusion-dependent claims and corrections

The following entries override broad readings of the source bundles. Their report passages identify the exact assertion; primary sections and outcome are explicit. All checks use the actual 2026-10-19 capture. Cross-cutting conclusions are synthesis where stated, not additional measured results.

**C-R1-047 — qualified. Report:** Three layers and “stärkste gemeinsame Trend”. **Evidence:** S1, S5, S10, S15, S29, S36. Mechanisms documented in C-R1-001/005/010/015/029/036 support the taxonomy. Calling this the strongest industry trend is an interpretive synthesis; no longitudinal/adoption dataset was supplied or checked.

**C-R1-048 — unsupported. Report:** “Git die häufigste reale Versionierungsinstanz”. **Evidence:** S5, S11, S15, S21, S32. These sources document repository sharing and Git-compatible files. They do not measure relative frequency of versioning systems. Replace “most frequent” with “a documented common route in the inspected platforms”.

**C-R1-049 — contradicted. Report:** Codex matrix: “Repo-Skills .codex/skills, User-Skills ~/.codex/skills”. **Evidence:** S10, S13. S10 / Where Codex loads local skills names .agents/skills and $HOME/.agents/skills for current local discovery. S13 is a January recipe, not authority for retaining the older paths as the October default. JetBrains agent-specific install targets in S35 are a separate host integration.

**C-R1-050 — qualified. Report:** Gemini/Claude upstream changes require explicit update boundaries. **Evidence:** S2, S33. S33 Install an extension offers --auto-update and --ref. S2 supplemental Host and maintain a marketplace describes optional background auto-update and directory-marketplace symlink reload. Explicit updates exist; “only explicit” does not hold generally.

**C-R1-051 — qualified. Report:** MCP “User Approval vor dem Acting-on-Skill” and digest binding. **Evidence:** S8. Security Considerations distinguishes MAY gating of loading from MUST per-skill approval before host code execution. Content-bound persisted approvals apply to static URI/digest sets; dynamic resources cannot use that guarantee. Hosts need not poll. Do not infer universal approval before every read or loading-only use.

**C-R1-052 — qualified. Report:** Model/version conditioning and retirement fields. **Evidence:** S1, S5, S14, S29, S39. S5/S29 enumerate no first-class target-model/expiry contract; arbitrary metadata can encode local conventions. S1 Frontmatter reference does have a host-specific model override for the active turn. S39 routing is a practitioner convention. These are selection/extension mechanisms, not automatic identification of obsolete instructions.

**C-R1-053 — qualified. Report:** “202 Injection-Task-Paare … bis zu 80%” and scaling/filtering conclusion. **Evidence:** S41. S41 v3 abstract and Sections 4–5.3 support 202 pairs and a rounded upper-end rate; Section 5.2 contextual normal-condition range is 41–79%, with policy-specific semantics. Tested default scaffolds: Codex with GPT-4/5.1/5.2 family, Claude Code with Haiku/Sonnet/Opus 4.5, Gemini CLI with 2.5/3 family. Figure 1 and Table 3 use different subsets/attempt budgets. Hardware and exact installed CLI build were not established in the inspected scope. No general impossibility theorem follows from these experiments.

**C-R1-054 — qualified. Report:** SkillJect high success across coding-agent settings. **Evidence:** S42. The supplied v1 abstract supports the qualitative claim. Supplemental v3 Sections III–IV evaluate 100 skills and four attack categories in sandboxed Docker Claude Code/OpenClaw; ASR is execution of the helper script, not completed exfiltration or destruction. Main backends: GLM-4.7, MiniMax-M2.1, GPT-5-mini and Claude-Sonnet-4.6; a newer-backend extension uses 30 sampled skills. Hardware/exact harness build not established here. No new v3 rate is attributed to v1.

**C-R1-055 — qualified. Report:** “etwa doppelt so häufig regressieren … über 20%”. **Evidence:** S43. S43 v3 abstract and Section 3.3 / Figure 3 support the abstract formulation, but the detailed >20% comparison concerns 5.9% of unspecified requirements, almost twice the specified comparison. Section 3.1 uses 200 examples each from CommitPackFT, UltraChat and Amazon ESCI split 15/35/50; Section 3.3 compares three GPT-4o releases and Llama-3/3.1/3.3-70B. This is requirement/prompt robustness, not skill half-life. Hardware is not established in inspected sections; no latency claim is made.

**C-R1-056 — qualified. Report:** Model changes imply instruction half-life / universal retirement policy absence. **Evidence:** S14, S43, S44, S5, S29. S14 is vendor advice; S43/S44 provide bounded prompt-regression/transfer evidence; S5/S29 lack normative retirement fields. Together they motivate retesting, but do not establish monotonic decay, a measured time constant, or a global census proving no accepted policy anywhere.

**C-R1-057 — qualified. Report:** Vendor evaluation tooling proves effectiveness / community popularity. **Evidence:** S3, S13, S39, S40, S45. The documented eval workflows and community methodology claims are real. They are not independent controlled evidence for net benefit across models/tasks. S40 now links a skill-behavior eval harness; lack of independent evidence is not lack of any tests. Collection popularity and causal benefit remain separate.

**C-R1-058 — qualified. Report:** No Cursor/GitHub/Gemini/JetBrains skill eval or retirement workflow found. **Evidence:** S16, S17, S26, S27, S30, S34, S35, S36, S37, S38. No vendor-general, skill-specific controlled trigger/task A/B or model-expiry contract was established in these inspected pages. This is a bounded non-discovery, not an exhaustive product/source search or proof of absence. Supplemental general Gemini behavioral eval documentation is checked separately in C-R1-063; it does not establish a skill-specific causal benchmark.

**C-R1-059 — qualified. Report:** Self-improvement approval comparison and persistent poisoning risk. **Evidence:** S18, S26, S34, S41, S42. S34 extractor candidates are review-gated; S26 recommendations ask for user selection; S18 automation memory writes/deletes are agent capabilities with an explicit poisoning warning. These are different product surfaces. Persistent risk is a synthesis of documented capabilities and attack results, not a measured cross-vendor comparative risk ranking.

**C-R1-060 — qualified. Report:** Gemini “Consumer-Pfad … ersetzt” and all GEMINI.md always-on. **Evidence:** S30, S31, S32. The S30 banner specifically names unpaid-tier and Google One users; do not transfer Gemini CLI findings to Antigravity CLI. S32 distinguishes global/workspace and JIT context, and /memory reload. Its hierarchy is not equivalent to every nested file being loaded at startup.

**C-R1-061 — qualified. Report:** Portable bytes imply portable behavior / scope and trust consensus. **Evidence:** S5, S7, S8, S15, S17, S23, S29, S35, S37. Portable format and host-owned loading/distribution are supported. Scope precedence, execution approval, supported components and IDE/agent contexts differ. S17 explicitly does not expand standard PLUGIN_ROOT/PLUGIN_DATA variables. Shared syntax is not a conformance or equal-behavior result.

**C-R1-062 — unsupported. Report:** S39 author identity “Lauren Tan / backnotprop”. **Evidence:** S39. Inspected public repository attributes its narrative to poteto and contributors. The person-to-handle equivalence was not established. Use repository contributors as author unless an additional primary identity source is supplied.

**C-R1-063 — qualified. Report:** Gemini general Behavioral-Evaluation infrastructure in developer docs. **Evidence:** S30, S34. S30/S34 do not substantiate this matrix assertion. A supplemental primary source, Behavioral Evaluations & EDK Guide (https://geminicli.com/docs/behavioral-evals/, updated August 11, 2026), was retrieved and skimmed: Overview, EDK Developer Commands, Contributor Workflow and CI & Dashboard Integration. It documents tool-behavior assertions, inventory/validation/report commands and per-model pass-rate reporting. The general infrastructure claim is supported after adding this source; no skill-specific controlled task-effect benchmark follows.

**C-R1-064 — unsupported. Report:** “stärkste Architekturwandel” in experience-derived instructions. **Evidence:** S18, S26, S34. These sources demonstrate three mechanisms. They contain no comparative longitudinal measure establishing this as the strongest architecture change in 2026. Retain only as author interpretation.

## Consensus, disagreement and remaining gaps

**Documented agreement:** File-based reusable procedures, lightweight discovery descriptions and deferred detailed reading recur across the inspected skill implementations (S1/S5/S10/S16/S21/S30). Repository files and installation/publishing mechanisms express scope; the portable content format does not supply a universal organisational permission hierarchy (S5/S15/S17/S22/S29/S35). Trigger behavior and task outcomes need separate checks in the Anthropic/OpenAI recipes (S3/S13). This is agreement among inspected mechanisms, not a measured adoption census.

**Material disagreements:** Cursor Team Rules prioritise centrally managed guidance; GitHub.com Chat has its own personal/repository/organisation order and most other clients combine applicable files without one general order (S15/S23). Gemini documents per-trigger activation consent; MCP distinguishes loading/inspection from approved local execution; Claude can grant turn-scoped tools from a skill, subject to managed settings (S1/S8/S31). Gemini extraction proposals and Chronicle changes are reviewed, whereas Cursor Automation memories can be written/deleted by the agent (S18/S26/S34). IDE Project rules and agent repository instructions are distinct JetBrains surfaces (S37). These differences materially affect portability and governance.

**Version/session disagreement:** Codex AGENTS.md is assembled at run start, but current Codex skills are change-detected (S10/S11). Claude watches eligible skill directories and retains budgeted invoked content; Copilot/Gemini expose skill reload commands; Gemini Auto Memory distinguishes promoted skills from memory patches (S1/S27/S31/S34). Uploaded API bundles and MCP static manifests add different version/content bindings (S8/S12). No universal historical-run reproduction contract follows.

**Security interpretation:** Primary vendor pages document preview/review or curation, and the MCP extension explicitly treats unsigned skill content as untrusted (S8/S17/S22/S38). The security preprints supply bounded attack evidence (S41/S42), not measured rankings of vendor safety. Screening and content digests address different failure modes; neither proves benign publisher intent or safe downstream execution. No downloaded executable content was run.

**Retirement interpretation:** S14 and the S1 prompt-audit workflows support re-auditing instructions after model changes. S43/S44 show prompt/requirement transfer instability in particular experiments. None establishes a packaged-skill half-life, monotonic deterioration, or a universal expiry policy. First-class model-retirement metadata is absent from the inspected S5/S29 field sets, while arbitrary extensions remain possible. Treat empirical retirement effectiveness as a research gap.

**Unresolved claim evidence:** The pstack person/handle equivalence and superlative/frequency claims remain unsupported (C-R1-048/062/064). The general Gemini developer-eval assertion needed an added exact source (C-R1-063), now resolved. Negative findings about other vendors are restricted to the named pages, not an exhaustive absence proof. No published causal comparison of all these platforms, shared signature regime, or transferable measured task benefit was established by the cited evidence. These gaps do not make the recovered bibliography unresolvable.

## Scope and handoff

Only the assigned audit and identity manifest were authored as tracked deliverables. Retrieval helpers, downloaded HTML/text/fulltexts and raw access logs are under ignored `docs/research/corpus/r1-audit/`; supplied originals, legacy, catalog, metadata and wiki remain unchanged. No commits, pushes, runtime installs, containers or further delegation. No disposable Docker resources were created. Capture files are retained for planned audit integration/rechecking; reclaimed scratch space: 0 bytes.

The integrator should apply the explicit corrections before presenting the supplied report as verified, preserve the S46 denominator correction and keep UNSPECIFIED model provenance. Reuse LIT-060/LIT-061/LIT-063/LIT-065 for exact matched sources. LIT-087 is related to S8 but is not an exact stable-spec-page identity merge. New identifiers are intentionally unassigned.
