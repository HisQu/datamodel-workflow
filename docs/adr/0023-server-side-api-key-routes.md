# ADR-0023: The server calls providers only with administrator-held API keys, for the groups administrators approve and projects name, within each key's budget

- Status: Accepted by Johannes, 28 Oct (night), with the NFR-6 wording: "3. accept"
  ([his words](../sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening),
  `:1307`). Built as revised for MA-C4.
- Date: 2026-10-21; revised 2026-10-28
- Deciders: Johannes
- Requirements: FR-CONN-2, FR-CONN-3 and C-3 (to be amended), FR-CONN-4, FR-CONN-6,
  FR-CONN-7, FR-CONN-8 and FR-CONN-9 (new, proposed), NFR-1, NFR-6 (amended 28 Oct, night),
  NFR-12, NFR-13, NFR-14, NFR-17, C-2. Amends
  [ADR-0020](0020-llm-api-access-through-gta.md) ("every model call goes through the
  connector's GTA sidecar"). Keeps [ADR-0010](0010-account-keychain-in-age-format.md),
  [ADR-0015](0015-tools-run-on-the-hosts-connector.md) and
  [ADR-0019](0019-agent-runtime-port.md) unchanged.
  Detail: [provider-routes.md](../components/provider-routes.md).
  Sources: [Johannes, 2026-10-21](../sources/johannes-intent-2026-10-21.md#verbatim)
  ("On D-1", "On KISSKI", "On the server calling providers itself", "On the Gemini free
  tier", "On moving the API tool loop into GTA", "On the effort for server-side keys");
  2026-10-28 ([Review of the overnight decisions](../sources/johannes-intent-2026-10-26.md#review-of-the-overnight-decisions-28-oct-morning),
  MA-C4; [Server-key monitoring](../sources/johannes-intent-2026-10-26.md#server-key-monitoring-the-v1-github-app-issue-reporting-and-the-regest-viewer-28-oct-morning));
  audit [D-1](../architecture-audit-2026-10-20.md) and
  [AR-1, §9.1](../architecture-audit-2026-10-20.md#91-ar-1-consumer-subscriptions-team-use-and-quotas).

## Context

On 2026-10-20 Johannes kept C-3: every model call leaves from a user's PC. On 2026-10-21
he revised it: "the server can only call through API keys not through a conenctor,
thats the difference, that way we have no trouble with the terms of service and the app
stays functional from the browser at demo stages or for first use." And: "the keys in the
cloud should only be useable for elegable users that were signed off for key use
permission by an admin, that way we can make sure the budgets don't get overrun
immediately." The PC keychain stays. The supplied KISSKI key "was mandated for this use".

The first version of this ADR estimated 12.5 agent-days. Johannes asked why: v1 already
routed models with API keys from the server. The answer: v1 ran one-shot completions
inside its own process. In v2 every agent turn runs on a *host* (a connector) that holds
the Thread live, gets a Thread-scoped MCP token, runs the tool loop, streams progress and
reports one result. The first plan rebuilt that path a second time for the server (a new
hosting kind, a new route kind, a runner, a ledger with three budget layers). This
revision reuses the path instead.

AR-1 found that consumer logins may not answer other people's prompts, while API keys and
organisation contracts are the documented path for multi-user use. The terms fetched on
2026-10-21 are in [provider-routes.md PR-9](../components/provider-routes.md#pr-9--provider-terms).

The server has little memory and no Java (C-2).

On 2026-10-28 Johannes settled who may use the keys: "runs on a server itself can only go
through api keys, accounts that are logged in from users run from their PCs through
connector -> only users that were added in the project settings to a group of people who are
allowed to use paid server tokens with the servers API keys can use the Server … the admins
need to be aware of the keys budget limits, would be nice if thats retrievable so that it can
be shown in the admin console". And on monitoring: "I would just want the ability to monitor
that information not needing to set that in our app, just the monitoring".

## Options

**A. Where server-side turns run**

1. **A headless connector program on the server** (the audit's D-1 proposal). Rejected by
   Johannes: "not through a conenctor". A connector program could also run subscription
   agents, which the terms rule out.
2. **A new server hosting kind** beside connector hosting (this ADR's first version): a
   `server_key` route kind, `host_kind: server`, its own runner and ledger. About 10 to
   12.5 agent-days, and a second copy of dispatch, sessions and results.
3. **The server as a host, in-process.** For each approved user the server keeps one
   *server host*: a connector record of that user, served inside the server process. It
   speaks the existing connector protocol over an in-process socket. It offers only
   `api_key` routes backed by the administrator's keys and runs no agent program. Hosting,
   route choice, dispatch, MCP tokens, results, usage records and the browser's views are
   reused unchanged.

**B. Where the API-key tool loop runs**

1. **A second loop in Python** on the server, beside the connector's TypeScript loop.
   Duplicated (NFR-17).
2. **In GTA** (Johannes: "If thats the best choice for non redundancy yes"). A new
   `completion.tool_loop` method takes the messages, the allowed tools and the Thread's
   MCP endpoint and token, calls the model, calls DMW's MCP tools and repeats. The
   connector and the server both call it.

**C. Keys at rest:** plain configuration values; the age format (ADR-0010); or
AES-256-GCM envelope encryption under a key-encryption key (KEK) held outside MongoDB, as
v1 did (`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/runtime/connection_secrets.py:28-110`).

**D. Who may use the keys:** every signed-in user (ruled out by Johannes); a key-use grant
per user, issued by an account administrator, with an installation pool (the 2026-10-21
decision); or **a group named in the project's settings** (2026-10-28).

Two shapes were compared for D3:
- **D3a, a project rule naming groups** (`server_key_groups`) and a group-ruled action in
  module A's one `can`. Chosen: it is where Johannes put it ("in the project settings"), its
  changes are recorded with a reason in the permission history like every rule, and it reuses
  the existing groups and `GroupAccess`. With Q-SK-1 (Johannes, 2026-10-28: "Just follow
  industry leading standards"), account administrators approve the groups first.
- **D3b, a flag on a group's role grant.** Rejected: a group would need a project role to get
  key use, spending would ride on role grants, and the project's settings would not show it.

## Decision

A3, B2, C3 (AES-GCM), **D3a**.

- **Server keys.** An account administrator adds a key with a route ID, a provider API kind
  (`openai`, `anthropic`, `gemini`, `openai_compatible` with a `base_url`) and, optionally, a
  budget in calls and tokens per calendar month (UTC). The server checks it through GTA's
  model listing before storing it. A server key is only ever an API key: never a
  subscription, consumer login, agent CLI or ACP.
- **Who may use them.** Spend control sits with the organisation's administrators, as at
  OpenAI (projects), GitHub (spending controls) and Azure (resource grants): account
  administrators approve installation groups for the keys (the installation setting
  `server_key_groups`, with a reason; no off switch). A project's rule `server_key_groups`
  names only approved groups; none by default; project administrators set it, with a reason.
  `use_server_keys` is granted by module A's pure `can` to a member of the project whose
  groups, with those around them, meet the named groups that are still approved; not to
  account administrators as such. Withdrawing an approval applies at once in every project.
- **Server hosts.** One per person who may use the keys in some project, paired the first time
  (label "DMW server"). Online while some project still names a group of theirs and the vault
  is unlocked; otherwise offline, not revoked. It reports every active key, with the models
  GTA listed, and one permission profile without a workspace (`server_dmw_tools`). A server
  host runs any participant's turn and admits it only if its causer may use the keys in the
  Thread's project. Item-tool steps are refused by the existing check (it does not offer
  `tool_runs/1`), so ADR-0015 stands.
- **One provider layer.** The server runs the pinned GTA as `gta serve --stdio`, started
  on the first call and stopped after an idle period. Turns call `completion.tool_loop`,
  which calls DMW's MCP endpoint with the turn's Thread-scoped token, as the connector's
  agents do. The key goes to GTA per call, never in a message or a tool call.
- **Keys at rest.** AES-256-GCM, 96-bit random nonce, associated data
  `dmw-server-key/1|<key id>` (and `dmw-server-host/1|<connector id>` for the server
  host's device key). The KEK is 32 random bytes, base64, in a file outside the database
  (a Docker secret). The configuration names only paths. Without a readable KEK, server
  keys are off and everything else runs.
- **Where a key is readable.** Only in the vault's decrypt call and in GTA's memory. Never
  in a log, a Thread entry, an API response, the browser, an agent's context, MCP traffic
  or an export. The admin page is write-only and shows a four-character hint.
- **Budgets on keys.** At `turn.start` the server host reserves the turn's calls
  (`maximum_tool_rounds + 1`) on the key with a conditional update on the key's revision, so
  two turns cannot both take the last budget. After the turn it settles the reported calls
  and tokens; unknown counts are charged at a configured estimate, never 0. A refused turn is
  rejected before any provider contact: `permission_denied` (`not_a_server_key_user`,
  `key_revoked`), or `rate_limited` (`server_budget_exhausted`).
- **Who pays** (Johannes, 2026-10-21: "we need to make sure the client sending the message
  pays or its from global pool. Because otherwise it is against the TOS and we can get
  banned"). The sender: a turn counts as its causer's use (the participant who asked, else
  the author of the message it answers, else, for an automatic Workflow step, the Thread's
  host), on the key's budget. Every usage record names the sender and the key. No pool, no
  trial grants, no host paying for others.
- **Monitoring.** The admin console shows DMW's count per key and, where an administrator put
  a provider admin key in a file, the provider's spend this month and its limit (OpenAI's
  costs and hard spend limit; Anthropic's cost report, its Console limit typed in, since
  Console organizations can't read it through the API). Monitoring only: DMW decides nothing
  by it.

```mermaid
flowchart LR
  B[Browser user] -->|attach Thread to<br/>'DMW server'| TH[Threads: hosting, dispatch,<br/>results unchanged]
  TH -->|turn.start over<br/>in-process socket| SH[Server host<br/>admission, budget]
  SH -->|refused| RJ[turn.rejected]
  SH -->|completion.tool_loop<br/>key per call| GTA[GTA sidecar]
  GTA -->|tools/list, tools/call<br/>Thread-scoped token| MCP[DMW MCP endpoint]
  GTA --> P[Provider APIs]
  V[Key vault<br/>AES-GCM, KEK file] --> SH
  A[Account administrator] -->|keys, budgets| V
  A -->|approves groups| PR[Project rule<br/>server_key_groups]
  PR -->|use_server_keys| SH
  SH -->|turn.finished, usage| TH
```

## Consequences

- DMW works from the browser for the members of the groups projects name: free chat and
  Workflow agent steps with DMW's tools. Item-tool steps, local workspaces, subscription
  agents and local derived data still need the user's own connector; everyone else needs
  their own connector.
- Account administrators decide which groups may spend the installation's keys; project
  administrators choose among them for their project; the keys' budgets bound the spend.
  A person's "DMW server" appears in their connector list once a project names a group of
  theirs.
- The server gains one optional process (GTA) while server keys are in use. Its memory is
  measured in [provider-routes.md](../components/provider-routes.md#pr-1--where-turns-run-the-server-host).
- GTA gains `completion.tool_loop` (contract 1.2.0). Until the connector moves onto it,
  its TypeScript loop stays: one follow-up removes it.
- Losing the KEK file means entering the keys again. It is backed up apart from MongoDB.
- ADR-0020's sentence "in DMW, every model call goes through the connector's GTA sidecar"
  becomes "through a GTA sidecar: the connector's or the server's".
- Revoking a key in DMW does not revoke it at the provider. The admin page says so.

## Build plan (lean slice)

| # | Step | Agent-days |
|---|---|---|
| 1 | GTA: `completion.tool_loop` with an MCP client, contract 1.2.0, tests (local branch, PR by Johannes) | 0.5 |
| 2 | Server: key vault, server keys and grants (records, state machine, pure admission, budget reserve and settle) | 0.5 |
| 3 | Server: GTA client (stdio, idle stop), server host (in-process socket, signed authentication, report, turns) | 0.75 |
| 4 | Admin API and admin page (keys, grants, usage) in their own folders | 0.5 |
| 5 | Tests: canary-key leak, refusal, budget stop, end-to-end turn with real GTA and a fake provider | 0.5 |

About 2.75 agent-days, against 12.5. The 28 Oct revision (MA-C4, the permissions package)
replaced steps 2 and 4's grants, pool, trial grants and host-pays with project groups and
budgets per key, and added the provider spend reader to the admin page.

## Resolved open points (Johannes, 2026-10-21)

- **The server host:** accepted ("connector running on server kinda, but you can set it
  up responsibly").
- **Who pays in shared Threads:** the sender or the pool; host-pays only where the
  provider allows it and the Thread opts in. Superseded on 28 Oct: the sender, on the
  key's budget (above).
- **GTA:** `completion.tool_loop` merged into GTA's `dev` and pinned by the connector and
  the server ("The dev branch of GTA is all yours").

- **Gemini:** server keys only on billed Cloud projects. People who want the free tier
  bring their own key to their connector, with guidance.
- **KISSKI:** for the research group only, never `trial_allowed` (the flag went with trial
  grants on 28 Oct; a project names the research group's group).
- **Who grants:** account administrators only, for now. Superseded on 28 Oct: groups that
  account administrators approve and projects name (D3a).
- **Trials:** yes, as trial grants. Superseded on 28 Oct: no trial grants.

## Resolved (Johannes, 2026-10-28)

- **Q-SK-1:** "Just follow industry leading standards": account administrators approve the
  groups; projects name only approved ones.
- **This ADR, with the NFR-6 wording** (night): "3. accept". NFR-6 now reads: keys the
  server holds are stored encrypted, never readable back, and never in logs, Threads or
  exports.

## Amendment (1 Nov 2026): key use is a group permission

Accepted by Johannes on 1 Nov 2026 with permissions revision 3 ("signing off the
recommendationd on perm changes", [his words](../sources/johannes-intent-2026-10-26.md);
accounts.md, "Groups as permission sets").

- **D3a becomes a permission.** "Run agents on the server's API keys" is one of a group's
  permissions, installation group or project group. The installation's approval list and the
  project's rule `server_key_groups` give way to one rule: only holders of "Manage server keys
  and budgets" give or take it, with a reason. Once they put it on a group, that group's
  managers choose who is in it, as Johannes put it on 28 Oct: "only users that were added in
  the project settings to a group of people who are allowed to use paid server tokens with the
  servers API keys can use the Server". Spending stays with administrators (Q-SK-1).
- **Use** still needs the person to view the project, and is still not an administrator's as
  such. A server host exists for each person who may use the keys in a project, as before.
- **The migration** switches it on for each group a project named and the installation
  approved, in that project only; nobody gains or loses key use (accounts.md GS-10).
- **The diagram** (Decision): "approves groups" and "Project rule server_key_groups" read,
  after the switch, "gives the permission to a group" and "the group's members".
