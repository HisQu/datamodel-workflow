# C-N2 · Agent profiles: the user's setup, extended by DMW

Status: accepted by Johannes 2026-10-21 ("extend" is the default; [verbatim](../sources/johannes-intent-2026-10-21.md#server-keys-batching-memory-profiles-source-control-same-morning-verbatim)) · Owner: the connector (`connector/src/routes/acp/`)
and module C for the records · Extends [connector.md CN-3](connector.md#cn-3--local-configuration)
and [onboarding.md OB-3a](onboarding.md#ob-3a--bring-the-users-own-login-and-tools-johannes-2026-10-20)

Johannes, 2026-10-21: "don't we want our skills to extend the users choice, just like in
T3 instead of replacing everything? Please check the implications and make a good
recommendation" ([verbatim](../sources/johannes-intent-2026-10-21.md#verbatim)).

Profiles are designed here, not in onboarding.md; onboarding keeps the setup step that
uses them (OB-3a).

## Two settings that are easy to confuse

| Setting | Where | Decides | Today |
|---|---|---|---|
| **Agent profile** (`[agents.<name>] profile`) | connector.toml, per agent | whose configuration folder the agent starts with: instructions, skills, memory, MCP servers, plugins, hooks, login | `extend` by default for Claude Code (C1-P9); Codex and OpenCode stay `dedicated` (RGC-1). See the As built record. |
| **Permission profile** (`[permission_profiles.<name>]`, default `dmw_tools_only` in [builtInProfiles.ts](../../connector/src/config/builtInProfiles.ts)) | connector.toml, picked per Thread | what the connector allows on the PC: workspace, read, write, execute, fetch, extra servers | unchanged by this proposal |

This document changes the first and leaves the second alone. Today `user` passes the
user's folder through with nothing added but DMW's MCP server
([adapterLaunch.ts](../../connector/src/routes/acp/adapterLaunch.ts), `if (agent.profile
=== "user") return environment`).

## How T3 Code does it

T3 Code starts the user's own agent with the user's own configuration folder and adds its
layer on top: its MCP server (`t3-code`) and its orchestration instructions. The user's
`CLAUDE.md`, auto memory, skills and MCP servers stay loaded. Each provider instance can
point at another folder through `CLAUDE_CONFIG_DIR` or `CODEX_HOME`
(`packages/provider-core/src/server/instanceEnvironment.ts:7-25`,
[t3code-reuse.md §4](../research/t3code-reuse.md)). This document was itself written in
such a session. T3 Code serves one person, though: whoever steers the agent owns it.

## What `extend` means in each harness

Claude Code's ACP adapter loads `settingSources: ["user", "project", "local"]`
([AUD-18](../architecture-audit-2026-10-20.md)). With the user's folder that is the
user's `CLAUDE.md`, skills, plugins, hooks, MCP servers, permission rules and auto
memory. Instruction files are concatenated, broadest first, so a project file in the
working folder comes after the user's ([Claude Code memory docs](https://code.claude.com/docs/en/memory#claude-md-files)).
Codex reads `~/.codex/AGENTS.md` then project files, nearer ones later
([industry practice S11](../research/2026-10-20-r1-r2/industry-practice.md)), plus
`config.toml` with its `[mcp_servers]` and, if turned on, memories.

## Implications of making `extend` the default

| Concern | What happens with the user's folder | Severity | Handled by |
|---|---|---|---|
| **Personal content in project Threads** | The user's `CLAUDE.md`, auto memory and Codex memories enter the LLM's context. The answer can quote them, and answers are entries every Thread reader sees and saved runs keep. | medium | Opt-in once with a plain warning; the user owns this choice (AUD-18 decision). AP-3 records digests, never text. |
| **Project content leaking out** | Claude Code's auto memory and Codex's memory generation *write* notes from the turn: other members' messages and project data land in the user's personal store, outside DMW's deletion and visibility rules. | **high** | AP-4: memory writing is always off in DMW turns. DMW's own [memory.md](memory.md) replaces it. |
| **The user's tools acting in DMW turns** | User MCP servers and plugins (mail, GitHub, browser) are available to an LLM that reads other people's text. Tools the user pre-allowed run without asking; Codex runs MCP tools without asking (RGC-1). | **high** in shared Threads | AP-5: only servers the user ticked load; the rest are switched off where the harness allows. Q-101 (b) already means a person's agent answers only that person's turns. |
| **Hooks** | The user's hooks run on DMW turns, as in their own sessions. | low | The user's own code on their own PC. Counted in AP-3. |
| **Permission prompts** | Requests still come to the connector and are answered by the permission profile (CN-8). Pre-allowed tools never ask. | medium | Unchanged; the honest limit of CN-8 stays. |
| **Reproducibility of saved runs** | A run depends on files DMW never sees: two hosts running the same step can get different results. | **high** for evaluation and batch runs | AP-3 records the personal layer by names and digests; AP-6 forces `dmw_only` for evaluation and batch steps. |
| **Conflicting instructions** | A user file can tell the agent to delegate through another MCP server, commit, or use another workflow. | medium | DMW's instructions come later as a project file (AP-2); the record shows which files were there. |
| **Name collisions** | A personal skill with a DMW skill's name: the harness picks one silently. | medium | AP-2: the connector reports personal skill names; SK-5 refuses the turn with `skill_name_collision`. |
| **Terms of service** | The user's own login on their own PC for their own turns. | none | Q-101 (b), FR-CONN-3. |
| **Support** | Failures caused by personal hooks, plugins or a large `CLAUDE.md`. | medium | AP-3's record makes them visible; **Try with DMW only** reruns a turn in `dmw_only`. |
| **Secrets** | Unchanged: the environment allow-list (M-6) still strips keys from the shell. The user's MCP servers read their own configured tokens, as in their own sessions. | low | CN-3 unchanged. |

## Recommendation

**Make `extend` the default for a person's own turns, with four guard rails.** It follows
Johannes's intent and T3's approach, and the agent is better with its owner's setup (AUD-18:
"without the connectors capabilities the models might be worse"). The guard rails close
the two high risks (memory writes, unticked tools) and keep runs explainable.

```mermaid
flowchart TB
  subgraph PC[User's PC]
    subgraph U[Personal layer: the user's own folder]
      UI[instructions<br/>CLAUDE.md / AGENTS.md]
      US[personal skills]
      UM[(auto memory)]
      UT[MCP servers, plugins, hooks]
    end
    subgraph D[DMW layer: the session folder]
      DI[DMW instructions file]
      DS[Thread's skills, synced P-10]
      DM[dmw MCP server, Thread token]
    end
    AG[Agent session]
    CN[Connector]
  end
  UI --> AG
  US --> AG
  UM -. read: user's choice .-> AG
  AG -. write: always off .-x UM
  UT -->|ticked only| AG
  DI --> AG
  DS --> AG
  DM --> AG
  CN -->|starts with, records| AG
  CN -->|agent_setup record| SRV[(DMW server: turn entry)]
```

## Decisions

### AP-1 · Two agent setups

| Setup | Config value | UI name | What loads |
|---|---|---|---|
| `extend` | `profile = "user"` | **Your setup + DMW** | the user's folder, then the DMW layer |
| `dmw_only` | `profile = "dedicated"` | **DMW only** | DMW's own folder under `agent-profiles/<agent>`, then the DMW layer |

- The config values stay, so existing `connector.toml` files keep working. `user` gains
  the DMW layer and the guard rails; it no longer means "nothing added".
- `just configure-local` and the onboarding default write `profile = "user"` for Claude
  Code. For Codex, too, once AP-5's switch-off of unticked servers is checked live;
  until then Codex stays `dedicated` by default (RGC-1).
- The host can choose **DMW only** per Thread (Thread settings), and a step can require
  it (AP-6). A connector with only `user` configured runs `dmw_only` turns with the
  dedicated folder, which it creates on demand and asks to sign in once.

### AP-2 · The DMW layer is project-level, in the session folder

- **Skills:** W2-5's sync renders the session's effective skills into the session
  folder's project skill directory (Claude Code `.claude/skills/`, Codex
  `.agents/skills/`; configured per agent as `skills_directory`, P-10). Never into the
  user's personal folder: that would change the user's own setup and leak project skills
  into unrelated sessions.
- **Instructions:** a short DMW file (`CLAUDE.md` or `AGENTS.md`) in the session folder:
  use DMW's tools for project data, do not write to memory, the turn note is the task.
  Both harnesses load it after the user's file. Its digest is recorded.
- **Tools:** DMW's MCP server with the Thread token, unchanged (CN-7).
- **Named workspaces:** when the permission profile's workspace is a user folder, the
  connector writes nothing there. Skills then reach the agent through MCP only
  (`read_skill`, P-10 route 2), and the record says `offered_by: mcp`.
- **Collisions:** the capability report lists personal skill *names* per agent; SK-5
  treats them like any other skill and refuses a turn on a name clash, naming both.

### AP-3 · What the turn records

`turn_finished` gains `agent_setup`, written by the connector, names and digests only:

```text
agent_setup {
  setup: extend | dmw_only,
  personal_layer: null | {
    instruction_files: [{scope: user, sha256, bytes}],
    skills: [{name, sha256}],
    mcp_servers: [{name, loaded: bool}],
    plugins: [{name, version}],
    hooks: {<event>: count},
    memory_read: on | off, memory_write: off
  },
  dmw_layer: {instructions_sha256, skills: [{name, version, sha256}]},
  setup_digest: sha256-jcs over both layers (content D-4)
}
```

- **Never content.** No file text, paths, arguments or MCP configuration values leave the
  PC (CN-3: profiles are reported by name only).
- **Where the facts come from:** first what the agent reports (ACP
  `available_commands_update`, MCP tool titles seen in the turn); otherwise the
  connector's per-adapter `PersonalLayerInspector` reads names and computes digests from
  the agent's own configuration files. The inspector extracts names only and discards
  every other value in memory.
- **Who sees it:** the Thread's readers see the setup, counts and `setup_digest`, and the
  names (provenance must be readable where the output is, as for J-2). The host sees the
  same plus a warning when an unticked server would have loaded.
- **Comparisons:** "same setup?" between two runs is `setup_digest` equality. A run view
  shows **Ran with your setup + DMW (3 skills, 2 MCP servers, 1 instruction file)**.

### AP-4 · What the personal layer may not do

- **Write memory:** off in every DMW turn, in both setups: DMW's own profile is one folder for
  every project on the PC, so its memories would carry one project into another. Codex: its
  `memories` feature is off in `CODEX_CONFIG`'s `features` table, and its `memories` table says
  `generate_memories = false, use_memories = false`
  ([codexSessionConfig.ts](../../connector/src/routes/acp/codexSessionConfig.ts)), so it neither reads
  nor writes them. Neither alone was enough (live checks, 7 Nov 2026, Codex 0.160.1): with only
  `generate_memories = false` it ran its memory consolidation and wrote into the folder's memories
  (`dmw-c1p9-livecheck-b77fa6d2-1`); with the feature off too it still put the memory summary into
  the turn and pointed the model at its memories folder (`dmw-c1p9-codexmem-fix-e049a141-1`). Codex
  uses memories as the folder it starts with says, whatever the turn's configuration says
  (`dmw-c1p9-codexmem-fix-9213335c-2`), so a Codex turn whose folder turns them on (`[features]
  memories = true`) is refused before the agent starts, naming that key: in the person's own
  config, or DMW only; in DMW's own profile, its `agent-profiles/codex/config.toml`. Claude Code cannot split reading from writing, so
  `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` is set and reading is off too, unless the user
  turns on **Use my Claude memory in DMW (it may also save notes)** per agent. Proposed
  default: off. While memory is off, in both setups, Claude Code's `autoMemoryDirectory`
  points at a folder of the session's own, under DMW's data folder and deleted with the
  session ([workingFolders.ts](../../connector/src/workspaces/workingFolders.ts)). Claude
  Code lets writes into its auto-memory folder through without asking, whatever its switch
  says (live check `dmw-c1p9-livecheck-d9e5a323-2`, Claude Code 2.1.300), so the person's
  own memory folder then asks like any other write outside the session.
- **Session history** (the orchestrator, 7 Nov 2026, accepted): in `extend` the agent keeps
  the turn's transcript in the person's own folder (Claude Code under `projects/`, Codex under
  `sessions/`), as T3 Code does; the extend choice says so in one line ("Your agent keeps these
  turns in its own history."). Codex `extend` turns DMW can't hold are refused (AP-5).
- **Read secrets from the shell:** unchanged allow-list (M-6).
- **Run unticked servers:** AP-5.
- **Codex apps, computer and browser use, sub-agents:** stay off (RGC-1's always-off
  list). They act outside DMW's tools and the permission profile.

### AP-5 · The user's MCP servers and plugins: a tick list

OB-3a's tick list stays and changes meaning: it no longer copies servers into the
dedicated folder; it says which of the user's servers and plugins may load in DMW turns.

- **Default: none ticked.** Instructions and skills come along by default; tools that act
  outside DMW need one tick each. This keeps "extend" safe in shared Threads without a
  second switch.
- **Switching off unticked servers:** Codex: `mcp_servers.<name>.enabled = false` in
  `CODEX_CONFIG` for each unticked name (checked live 7 Nov 2026: it does not hold, dotted or
  nested, so such a turn is refused; see As built). Claude Code: the
  adapter's strict MCP configuration, if it passes the Agent SDK's option through (to
  check); otherwise unticked tools that ask are denied by CN-8, and pre-allowed ones are
  shown to the host as "loaded, not ticked" in AP-3.
- **Shared Threads:** ticked servers follow J-2 (`use_personal_skills_in_shared_threads`,
  default allowed), as OB-3a already says.

### AP-6 · When a turn runs `dmw_only`

- **Evaluation turns** (SK-7): always, so results compare across people and PCs.
- **Steps that say so:** a step setting `agent_setup: dmw_only`. Proposed for the batch
  extraction Workflow (Johannes's second Workflow, STRICT), whose runs must be comparable
  and cacheable.
- **The Thread setting** **DMW only**, chosen by the host.
- **Try with DMW only:** a button on a failed turn that requests a new turn in `dmw_only`,
  for support.

A step that requires `dmw_only` on a connector whose agent has no dedicated login waits
with "Sign in to DMW's own profile for this step" rather than running extended.

## Code changes

| File or area | Change | Effort |
|---|---|---|
| `connector/src/routes/acp/adapterLaunch.ts` | `user` adds the DMW layer; sets `CLAUDE_CODE_DISABLE_AUTO_MEMORY` unless opted in; a turn-level override to `dmw_only` | 0.5 d |
| `connector/src/routes/acp/codexSessionConfig.ts` | `memories.generate_memories = false`; `enabled = false` for unticked servers | 0.5 d |
| new `connector/src/routes/acp/personalLayer/` (`claudePersonalLayer.ts`, `codexPersonalLayer.ts`, `personalLayerInspector.ts`) | names and digests, AP-3 | 1.5 d |
| new `connector/src/skills/sessionSkillFolder.ts` (W2-5) | render skills and the DMW instructions file into the session folder | 1.5 d (W2-5's estimate) |
| `connector/schema/connector-config.schema.json`, `scripts/templates/connector.local.toml` | per-agent `personal_servers` (tick list), `use_personal_memory`; default `profile = "user"` for Claude Code | 0.5 d |
| protocol (`schema/connector/`, `connector-protocol.md`) and module C | `turn_finished.agent_setup`; personal skill names in the capability report; Thread setting and step setting | 1 d |
| module B `effective_skill_set` (SK-5) | personal skill names in the collision check | 0.5 d |
| web: onboarding agents step, Thread settings, run view | reworded warning, tick list, setup chip, **Try with DMW only** (en, de) | 1.5 d |
| | **Total** | **about 7.5 days**, of which W2-5 was planned anyway |

[builtInProfiles.ts](../../connector/src/config/builtInProfiles.ts) does not change: it is
the permission profile.

## Testing

Pure functions first: `codexSessionConfig` with ticked and unticked servers; the AP-3
record from a fictional configuration folder (names and digests only, no value present in
the output); the environment for each setup. One live check per harness with fictional
data: an unticked server does not load; auto memory writes nothing; DMW's skill is found
in the session folder.

## Open points

- **AP-Q1:** Default for reading the user's Claude memory in DMW turns: off (proposed),
  because it cannot be separated from writing.
- **AP-Q2:** May Thread readers see the *names* of the host's personal skills and
  servers (proposed: yes, as provenance), or only counts and the digest?

## As built so far / left (2026-10-21)

Built provisionally, awaiting acceptance of what it decides runs (lane h30). Stopped early
on request; the rest is listed below.

**Built:**

- **AP-1:** `profile = "user"` now means "Your setup + DMW". The turn's `agent_setup`
  (`extend` or `dmw_only`, in `turn.start`) picks the folder: `dmw_only` always uses
  `agent-profiles/<agent>` (`effectiveAgentSetup`, `adapterLaunch.ts`).
  `dmw-connector agents login <agent> --dmw-only` signs a user-profile agent in to that
  folder. A continued session keeps its setup: the connector refuses a change, and the
  server matches sessions by setup.
- **AP-2:** the DMW instructions file (`CLAUDE.md` or `AGENTS.md`) is written into the
  temporary session folder only, never into a named workspace or the user's folder
  (`sessionInstructions.ts`). Skills still reach the agent through DMW's MCP; the record
  says `skills_offered_by: mcp`.
- **AP-3:** `turn_finished.agent_setup` holds names, counts and digests only
  (`personalLayer/`, with Claude Code and Codex inspectors). The server keeps it on the
  `turn_finished` entry. The web shows a setup chip and, under Details, the names, counts
  and `setup_digest`. Each personal server and plugin says `switched_off` (what DMW did; a
  server the person switched off themselves is not listed), and `memory_write` is `on` only
  for a turn that let the person's own Claude Code memory in (connector-protocol.md,
  Versioning). The web names what DMW switched off and says whether saving is on.
- **AP-4:** Claude Code: `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` and
  `settings.autoMemoryEnabled = false` in every DMW turn, unless the agent sets
  `use_personal_memory = true` for `extend`; while it stays off,
  `settings.autoMemoryDirectory` is the session's own folder (`WorkingFolder.memoryRedirect`).
  Codex: its `memories` feature off, in both setups.
- **AP-5:** the tick lists are per agent in connector.toml: `personal_servers` and
  `personal_plugins` (Claude Code), both empty by default. Claude Code gets
  `_meta.claudeCode.options.managedSettings.allowedMcpServers` (DMW's servers plus the
  ticked ones), `settings.deniedMcpServers` for each unticked server it can name (never one
  of DMW's own session servers) and `settings.enabledPlugins = false` for each unticked
  plugin. Codex gets no per-server switch, since none holds (below); its turns are refused
  instead.
- **AP-6:** the Thread setting `agent_setup` (default `extend`). Batch child Threads always
  run `dmw_only`. A request `agent_setup: dmw_only` on `POST /threads/{id}/turns` wins.
  The **Try with DMW only** button shows on a failed turn that ran `extend`.

**Live check and rails (C1-P9, 7 Nov 2026).** The live check is
`connector/scripts/live-checks/agent-profiles/` (connector.md, as built); first run
`dmw-c1p9-livecheck-b77fa6d2-1` (claude-agent-acp 0.93.0 with Claude Code 2.1.300, codex-acp
2.2.2 with Codex 0.160.1, fictional data on a fleet host):

- **Claude Code holds AP-5:** unticked servers don't start, an unticked plugin's hook and
  server don't run, the ticked ones do. A personal server named `dmw` doesn't start: DMW's
  own wins (A6). Not checked: a PC with an administrator's managed settings, which drops
  `managedSettings` and so the allowlist (Agent SDK 0.3.300); there only the deny-list holds,
  for the servers DMW can name. Reading memory holds off. A write into the auto-memory folder
  went through without asking (`dmw-c1p9-livecheck-d9e5a323-2`); with the session's own
  memory folder (AP-4) it asks and nothing lands (`dmw-c1p9-claudemem-fix-fec73343-1`).
- **Codex doesn't hold AP-5:** a dotted `mcp_servers.<name>.enabled = false` is ignored and a
  nested one is replaced by codex-acp, in both setups. RGC-1 holds: Codex stays `dedicated` by
  default. A Codex turn DMW can't hold is refused before the agent starts, through the turn's
  failure path (`configuration_invalid`), naming what to change: in `extend`, servers the
  person did not tick, or a personal server with the name of one of DMW's (codex-acp would
  skip DMW's own); in `dmw_only`, any server in DMW's own profile, with its file relative to
  the connector's data folder (`personalSetupRefusal`). A fix where it belongs, codex-acp
  merging `CODEX_CONFIG`'s `mcp_servers`, is prepared for the orchestrator, not opened.
- **Codex memories (AP-4):** `memories.generate_memories = false` did not stop Codex's memory
  consolidation, so its `memories` feature is off in every DMW turn, in both setups, and a
  folder that turns them on is refused (AP-4).
- **Claude Code's memory, one decision** (`claudeMemoryUse`): Claude Code starts with auto
  memory off wherever it starts; a turn lets it in only for an opted-in `extend` on a server
  that agreed `personal_memory_write/1`, which can record `memory_write: on`.
- **The default (AP-1):** Claude Code's built-in setup is `extend` (`profile = "user"` in
  `agentCatalogue.ts` and the development template); Codex and OpenCode stay `dedicated`
  (RGC-1). `run` moves an existing installation once (`agentSetupMigration.ts`, decision 1 A):
  one with a login in DMW's own profile keeps `dedicated`, every other one gets `extend`, and
  the decided profile is written so it is never decided again. `just configure-local` keeps a
  profile the file already chose (`local_setup.py`).

**Left:**

1. **Not checked live:** a PC with an administrator's managed settings, where only the
   deny-list holds; a fleet host would need root and would change.
2. The web: a tick list wherever OB-3a's onboarding agents step is built (the hosting
   form's "DMW only" choice is built, C1-P9). The connector does
   not yet report personal server, plugin or skill names in its capability report, so the
   web cannot offer the ticks; for now they live in connector.toml.
3. SK-5: personal skill names in the capability report and the `skill_name_collision`
   check (module B).
4. A step-level `agent_setup: dmw_only` field (P-9 step definition and SHACL shape), and
   `dmw_only` for evaluation turns once SK-7 exists.
5. The W2-5 skill folder sync (rendered skills in the session folder, `skills_directory`).
6. Agents with an adapter the user installed (for example Gemini CLI): no inspector and no
   memory switch. Their record has `personal_layer: null`.
7. German texts of the new keys are written but not accepted in
   `translation-sources.de.json` (`npm run i18n:stale -- --accept threads.turn.agentSetup.…`).
