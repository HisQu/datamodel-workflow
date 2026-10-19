# R1 · How agent platforms package, scope, share, version and retire reusable agent instructions

Status: handed to Johannes to run (2026-10-20). Results go to `docs/research/` with their sources added to `papers.toml`.

```text
Research task: How do current AI agent platforms package, scope, distribute, version, evaluate and retire reusable instructions for coding and knowledge-work agents?

Background (neutral): Several platforms let users give language-model agents reusable procedural instructions. They call these "skills", "rules", "custom instructions", "memories", "prompts" or "plugins". The aim is to describe the current practice and its documented evidence as of late 2026, not to recommend one platform.

Questions:
1. Mechanisms: Which mechanisms exist? Cover at least Anthropic (Agent Skills, Claude Code skills and plugins, plugin marketplaces, skill-creator), OpenAI (Codex skills, AGENTS.md), Cursor (rules, team/remote rules, Memories, plugins), GitHub Copilot (custom instructions, agent skills), Google (Gemini CLI extensions/context files) and JetBrains. Also cover the open Agent Skills specification (agentskills.io), the Model Context Protocol (prompts, resources, the Skills extension), and widely used community collections (e.g. pstack, obra/superpowers). Add others you find with comparable adoption.
2. Scope: How is scope expressed (personal, project, team or organisation, public), and how does an instruction move between scopes?
3. Activation: How are instructions selected or loaded (always on, file globs, model-requested, progressive disclosure, explicit invocation)? Can they be conditioned on the model or model version?
4. Sharing and versioning: How are they shared and versioned (repositories, marketplaces, pinning, signatures, review or approval steps)? What happens to running sessions when an instruction changes?
5. Creation from experience: How are they created or updated from experience? Examples are "memories" generated from chats, reflection over transcripts, and generator skills. What user approval or review steps exist?
6. Evaluation: How are they evaluated, both for triggering accuracy and for task effect? What evaluation tooling do the vendors document, and what evidence of effectiveness is published?
7. Retirement: How are instructions written for one model generation identified and retired when newer models no longer need them? Is there documented practice or evidence on instruction decay across model versions?
8. Disagreement: Where do the platforms disagree, and what trade-offs do practitioners or researchers report, including security issues such as instruction injection through shared skills?

Method and output:
- Write the whole report in English.
- Use primary sources: official documentation, specifications, changelogs, repositories, papers. Mark secondary sources such as blogs or forums as such and use them only where no primary source exists.
- For every source give: authors or organisation, title, venue or site, publication or last-updated date, URL or DOI, and the date you accessed it. Number sources [S1], [S2], …
- Attach a source number to every factual claim. Mark each claim as documentation, specification, peer-reviewed, preprint, or practitioner report.
- Report contradicting evidence and unknowns explicitly. Do not fill gaps with assumptions.
- Deliver: a comparison table (platform × questions 1–7), a short narrative per question, a list of open problems, and the full numbered bibliography. Also give the bibliography as BibTeX.
```
