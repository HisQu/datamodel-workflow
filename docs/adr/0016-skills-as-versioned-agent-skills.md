# ADR-0016: Skills are versioned items in the Agent Skills format, delivered by folder sync and through DMW's MCP

- Status: accepted 2026-10-20 by Johannes ([verbatim](../sources/johannes-intent-2026-10-20.md#decisions-on-the-audit-and-the-docket-same-day-verbatim))
- Date: 2026-10-20
- Deciders: Johannes
- Requirements: FR-WF-1, FR-THREAD-9, FR-VERSION-1, NFR-4, NFR-16; Q-44 (decided 2026-10-20).
  Detail: [processes.md P-8 to P-11](../components/processes.md#p-8--skills-are-versioned-items-in-the-agent-skills-format).

## Context

Johannes (Q-44): "A skill is a small markdown file to give instructions witha short one
sentence max long description just like in the MCP. We then have additional scripts/tools
for those skills to call and use for tool calls, just like modern llm harnesses do"
Claude Code, Codex and other harnesses load skills in the Agent Skills format
(`SKILL.md` with `name` and `description` frontmatter, plus `scripts/`, `references/`,
`assets/`), but in folders whose location changes between versions. The API-key route has
no skill loader at all. Stored skills outlive the code that reads them.

## Options

1. **Agent-local skills by name**, installed by each host. No versions; a Workflow depends
   on what each PC has.
2. **Skills as DMW items, delivered only through MCP** (tools, prompts or resources).
   Works everywhere; loses the harness's native progressive disclosure.
3. **Skills as DMW items, rendered into the agent's skill folder** where the agent supports
   it, **and always available through DMW's MCP**.

## Decision

Option 3.

- A skill is one Markdown item with a line-based header (name, one-sentence description,
  bundled files) and a free body. Bundled tools are pinned; bundled artifacts are bound
  like data and recorded.
- A pure rendering produces a valid Agent Skills folder; its digest is recorded per turn.
- The connector syncs rendered skills into the folder configured per agent before a session
  starts. DMW's MCP offers `list_skills`, `read_skill` and `read_skill_file` on every route.
- Bundled tools run only through DMW (`run_tool`), never through the agent's shell.

## Consequences

- Skills are reviewed, versioned and shareable like prompts, and a Workflow version names
  exactly which instructions its agent had.
- Native skill loading keeps provider-side progressive disclosure where it exists; the MCP
  path works for every agent and the API-key route.
- The skill set is fixed per agent session so sessions can continue; native delivery
  exposes the session's union of skills, while MCP checks the per-turn allowance.
- Folder locations are configuration, so a harness that moves its folder needs no release.
