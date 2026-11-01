# C-A1 · Guided connector setup

Status: **proposed, awaiting Johannes's sign-off** (2026-10-20; `/architect` Phase C, no
code written) · Owners: web app (`frontend/src/features/connectorSetup/`), module A for
the guide's stored state · Builds on [connector.md](connector.md),
[accounts.md](accounts.md), [capabilities.md](capabilities.md) ·
[Roadmap row](../roadmap-inputs.md)

Johannes, 2026-10-20
([verbatim](../sources/johannes-intent-2026-10-20.md#guided-connector-setup-same-day-verbatim)):
"one thing we need for the frontend, is a guided connector setup step for when you first
create an account so you get guided through the setup process".

## Responsibility

Take a new account from its first sign-in to a PC that can run a Thread, one step at a
time. Show how far it got, and let the person leave and come back.

## Satisfies

No requirement row names onboarding yet (OB-Q8). The guide serves FR-CONN-1, 2 and 5 by
getting a user there, and hooks into FR-ACCESS-1's sign-up and approval. It also helps
close RGC-1 ([campaign.md, Findings](../demo/rg/campaign.md#findings)).

## Grounding: what exists today

| Piece | Where | What the guide uses it for |
|---|---|---|
| Pairing page (RFC 8628 user code) | `/connectors/pair`, `features/connectors/pairing/` | the pairing step, unchanged; its outcome gets a "Continue setup" link |
| `PairCommand` | `features/connectors/PairCommand.tsx` | the command with the server's address; says so when `public_origin` is not set |
| `ConnectorExplanation` | `features/connectors/` | the welcome text |
| Connectors page, `ConnectorCard`, `ConnectorRoutes` | `/profile/connectors` | each agent's and API route's status; the way back into the guide |
| `GET /connectors` | `api/connectorsApi.ts`, `api/connectorStatus.ts` | `online`, `last_seen_at`, `report_received_at`, and the report: agents (`ready`, `not_installed`, `not_logged_in`, `failed`), API routes (`key_present`, `provider_status`) |
| `GET /connectors/server-address` | same | whether `public_origin` is configured |
| Connector CLI | `connector/src/cli/main.ts` | `pair`, `run`, `status`, `keys set`, `agents login`, `capabilities probe` |
| `capabilities.refresh` (server → connector) | connector-protocol.md; `hub/hubClient.ts` handles it | a free "Check again" |
| State machines | `shared/state/stateMachine.ts`; `kernel.state_machine` | the guide's flow and its stored state |

**Gaps found.** Each one is a dependency of the guide, not part of it.

- **G-1:** a connector without `connector.toml` has no agents. The schema's default is
  `agents = {}`, and only `just configure-local` writes a file, from
  `scripts/templates/connector.local.toml`. A user without the repository would have to
  write TOML by hand.
- **G-2:** `pair` does not save the server. It prints `[[servers]] origin = "…"` for the
  user to add to the file.
- **G-3:** the capability report does not say whether an agent runs with its `dedicated`
  or its `user` profile, so the web app cannot warn about RGC-1.
- **G-4:** GTA installs from `git+ssh://git@github.com/HisQu/GTA.git`, and first-party
  tool wheels are built with the user's own SSH (`just tool-wheels`). Without access to
  HisQu's GitHub, API-key routes and tools that pin those wheels do not install.
- **G-5:** the connector runs from a checkout (`node connector/dist/cli/main.js`). Its
  package is `private: true` and `UNLICENSED`.
- **G-6:** no server route sends `capabilities.refresh`, and nothing tells the web app
  whether a user's connector has finished a turn.
- **G-7:** not every account needs a PC. Readers and curators review and comment without
  a connector.

v1 evidence: v1 Connect was also installed from a source checkout. Its README leaves
"Signed installers and guided login" to WP19, which was never built
(`legacy/dmw/datamodel-workflow-refactor/connect/README.md`).

## OB-1 · The steps and their order

| # | Step | Required | Done when (server facts) | What the user does |
|---|---|---|---|---|
| 0 | **Welcome** | — | never stored | Reads what the connector does (`ConnectorExplanation`). Picks **Set up this PC** or **Not now, I only read and review** (= dismiss, G-7). |
| 1 | **Server address** | administrators only, and only while it is missing | `GET /connectors/server-address` is not `null` | Sets `threads.connector_hub.public_origin` and restarts the server. Members see "Waiting for your administrator" instead. |
| 2 | **Get the connector** | yes | cannot be seen from the server; done together with step 3 | Installs Node 24 LTS, downloads the connector, checks its hash, installs it (OB-3). |
| 3 | **Pair** | yes | at least one `active` connector | Runs the setup or pair command; approves the code on the pairing page, which returns to the guide. |
| 4 | **Start it** | yes | an active connector has `report_received_at` | Runs `dmw-connector run` and leaves it open. |
| 5 | **Agents** | yes: at least one usable route | an agent is `ready`, or an API route is `ready` with a key and a provider status that is not `invalid_key` or `insufficient_credits` | Per agent: install it, or sign it in with `dmw-connector agents login <agent>`. Codex with the `user` profile gets a warning and the dedicated login (RGC-1, needs G-3). |
| 6 | **API keys** | optional | an API route has `key_present` | `dmw-connector keys set <name>`; or **Skip**. |
| 7 | **Try it** | optional | a turn finished on one of the user's connectors | Starts one test turn with fixed, fictional text (OB-4). The button names the cost. |
| — | **Done** | — | the required steps are done | Links to start a Thread from a document (Sources) and to Workflows. This is the end screen, not a step with state. |

**Setup complete** means steps 1 (when it applies), 3, 4 and 5 are done. Optional steps
never bring the guide back.

## OB-2 · Progress state

### Derived, not stored

The server computes progress from facts it already has. One pure function, in one place,
so the banner, the guide and the connectors page never disagree (the NFR-14 idea).

```python
# server/src/dmw/accounts/domain/connector_setup.py  (sketch)
class ConnectorSetupPhase(StrEnum):
    NEEDS_SERVER_ADDRESS = "needs_server_address"        # administrator, address missing
    WAITING_FOR_SERVER_ADDRESS = "waiting_for_server_address"  # member, address missing
    NEEDS_PAIRING = "needs_pairing"
    NEEDS_FIRST_REPORT = "needs_first_report"
    NEEDS_ROUTE = "needs_route"
    READY = "ready"                                      # required steps done
    TRIED = "tried"                                      # a turn has finished too

@dataclass(frozen=True)
class SetupConnectorFacts:
    online: bool
    report_received: bool
    has_usable_route: bool          # OB-1 step 5's rule, from the report
    has_key: bool                   # step 6

@dataclass(frozen=True)
class ConnectorSetupFacts:
    is_administrator: bool
    server_address_configured: bool
    active_connectors: tuple[SetupConnectorFacts, ...]
    has_finished_turn: bool         # module C, through the API layer (G-6)

def derive_connector_setup(facts: ConnectorSetupFacts) -> ConnectorSetupProgress: ...
```

The phase is the first required step that is not done. It is a projection, not a state
machine: it is recomputed from facts, so any phase can follow any other. Revoking the
only connector goes back to `needs_pairing`. That is right, and it is why nothing here is
stored. A takes the facts as plain values. The API layer fills them from A (connectors),
C (presence, report, finished turns) and the configuration, so A still imports only the
kernel (architecture §4.3).

```mermaid
flowchart LR
  A{address set?} -- no, administrator --> NA[needs_server_address]
  A -- no, member --> WA[waiting_for_server_address]
  A -- yes --> P{active connector?}
  P -- no --> NP[needs_pairing]
  P -- yes --> R{report received?}
  R -- no --> NR[needs_first_report]
  R -- yes --> U{usable route?}
  U -- no --> NU[needs_route]
  U -- yes --> T{finished turn?}
  T -- no --> RD[ready]
  T -- yes --> TR[tried]
```

### Stored: the guide's own state machine (module A)

Only what cannot be derived: whether the person has met the guide, and whether they put
it away. Stored on the user record as `connector_setup_guide {state, changed_at}`.
Changed through `kernel.state_machine.StateMachine`, as one conditional write.

```mermaid
stateDiagram-v2
  [*] --> not_introduced: account becomes active
  not_introduced --> active: introduce (the guide opened)
  not_introduced --> dismissed: dismiss (Not now, on the banner)
  active --> dismissed: dismiss
  dismissed --> active: resume (Profile → Connectors → Setup guide)
```

| Guide | Setup complete? | After sign-in | Banner on app pages | Profile → Connectors |
|---|---|---|---|---|
| `not_introduced` | no | open `/get-started` once (`introduce`) | — | "Setup guide" link |
| `not_introduced` | yes (paired before, by a link) | home, as today | — | link |
| `active` | no | home, as today | **yes** | link |
| `active` | yes | home | — | link |
| `dismissed` | either | home | — | link (`resume`) |

"Skip" on an optional step only moves the view on. It stores nothing, because an optional
step never nags. "Do this later" on a required step is `dismiss`.

### The guide page's flow (web app)

```ts
// frontend/src/features/connectorSetup/connectorSetupFlow.ts  (sketch)
export type SetupFlowState =
  | { readonly status: "loading" }
  | { readonly status: "loadFailed"; readonly error: UiError }
  | { readonly status: "showing"; readonly progress: ConnectorSetupProgress; readonly view: StepView }
  | { readonly status: "checking"; readonly progress: ConnectorSetupProgress; readonly view: StepView; readonly since: string }
  | { readonly status: "dismissing"; readonly progress: ConnectorSetupProgress };

/** Follows the current step until the person picks one; a done step can be looked at again. */
export type StepView = { readonly follows: "current" } | { readonly follows: "chosen"; readonly step: ConnectorSetupStepId };

export type SetupFlowEvent =
  | { readonly type: "progressLoaded"; readonly progress: ConnectorSetupProgress }
  | { readonly type: "progressFailed"; readonly error: UiError }
  | { readonly type: "stepChosen"; readonly step: ConnectorSetupStepId }
  | { readonly type: "followCurrent" }
  | { readonly type: "checkRequested"; readonly at: string }
  | { readonly type: "checkFinished"; readonly progress: ConnectorSetupProgress }
  | { readonly type: "dismissRequested" }
  | { readonly type: "retryRequested" };

export const transitionSetupFlow = defineStateMachine<SetupFlowState, SetupFlowEvent>("connector setup", TABLE);
```

The web app has no live connector events, so the page polls `GET
/accounts/connector-setup`: every 3 seconds while it waits on steps 3 or 4, every 15
seconds otherwise, and not at all while the tab is hidden. `checking` ends when a report
newer than `since` arrives, or after 30 seconds with "The connector did not answer".

### Rejected variant: derive it in the browser

The web app could compute the phase from `GET /connectors`, the server address and the
session, and keep "dismissed" in `localStorage`. That needs no new endpoint. But it cannot
see finished turns (module C), a dismissal would not follow the person to another browser,
and the rule would live in TypeScript beside a server that also needs it for the banner
and the session. Not proposed.

## OB-3 · Getting the connector without the repository (decision for Johannes)

Today the connector runs from a checkout (G-5). Signed installers come after the MVP
([connector.md, Open points](connector.md#open-points)). All four options need Node 24 LTS
on the PC. None of them solves G-4, which is a separate decision (OB-Q2).

| | (a) The server serves a built, hash-pinned bundle | (b) An npm package | (c) A GitHub release download | (d) For now: clone the repository |
|---|---|---|---|---|
| **How** | `just connector-pack` builds `dmw-connector-<version>.tgz` with an `npm-shrinkwrap.json` and a manifest (version, size, SHA-256). The server serves it at `/downloads/connector/…` and `GET /connectors/downloads` lists it. The guide shows the hash and a verify command per OS, then `npm install -g --ignore-scripts ./dmw-connector-<version>.tgz`. | `npm install -g @hisqu/dmw-connector@<version>`, published from CI with trusted publishing and provenance. | A release asset plus `SHA256SUMS`, with a build attestation (`gh attestation verify`). | `git clone`, `npm ci`, `npm run build`, `node connector/dist/cli/main.js` (what `just` does today). |
| **Integrity** | The SHA-256 is checked against the server's manifest. The dependencies are pinned by hash in the shrinkwrap and fetched from npm. | npm checks each package's integrity hash. Provenance ties the package to a commit and a CI run (`npm audit signatures`). | The hash, plus the attestation from the CI run. | The lockfile's integrity hashes. Git checks the commit. |
| **Trust anchor** | The DMW server itself. The hash comes from the same origin, so it catches a broken download, not a compromised server. | npm and GitHub's OIDC. Independent of the DMW server. | GitHub. Independent of the DMW server. | GitHub and Git. |
| **Supply-chain risk** | A compromised server could hand new users a modified connector. That weakens the connector's role as the user's own boundary (tool consent, origin checks, security review H-1). `--ignore-scripts` stops install-time code from dependencies. | Account takeover or typosquatting, mitigated by trusted publishing (no long-lived token), 2FA and provenance. Global installs ignore `package-lock.json` but respect a published shrinkwrap. | A stolen release token, mitigated by attestations built in CI. | The widest surface: every dev dependency's install scripts run. |
| **Version** | Always matches the server's protocol. | The user must pick the version that matches the server; the guide can show it. | Same as (b). | Whatever was checked out. |
| **Needs** | Nothing extra. Works for local and offline-ish installs. | Publishing the package publicly: a licence and naming decision (`UNLICENSED` today). | A repository the user can read: `HisQu/datamodel-workflow` may be private. | Git, repository access, the full toolchain. Too much for historians. |
| **Effort** | about 1 day (pack, manifest, route, page) | about 1 day of CI, plus the licence decision | about 1 day of CI | none |

**Recommendation for now: (a)**, stated as an honest limit. The installation is small and
invited, and its operator is already trusted with the data. It needs no publishing or
licence decision, and it works for local installs with no GitHub access. Keep (d) for
developers. Check first that `--ignore-scripts` works with the pinned adapters and
`@napi-rs/keyring` (prebuilt optional packages, no install script expected).

**Recommendation for later: (b), then signed installers.** npm with provenance gives an
anchor the DMW server cannot forge, and `npm update -g` gives updates. Signed per-OS
installers that run the connector as a service follow, as already planned. At that point
the server only *names* the version it expects.

## OB-3a · Bring the user's own login and tools (Johannes, 2026-10-20)

Johannes: "we should make that importable no? We want the best userexperience?"
([statement](../sources/johannes-intent-2026-10-20.md#importable-agent-profiles-same-day-verbatim)).
The dedicated profile keeps a Thread away from the user's own MCP servers, plugins and
apps (RGC-1). It must not make the user start from nothing.

- **Login.** The agents step offers "You're signed in to Codex on this PC → Use it for
  DMW". On the user's own PC this is the agent's browser login with the browser already
  signed in: one confirmation. Copying the login file into the dedicated profile is not
  done: ChatGPT and Claude rotate refresh tokens, so two copies can sign each other out.
  Whether both profiles can safely share one login file is checked first (a research task),
  not assumed. The device code is only for a PC the user isn't sitting at.
- **Tools.** The step lists the MCP servers, plugins and skills of the user's normal
  profile. The user ticks which ones DMW Threads may use; only those are copied into the
  dedicated profile and recorded in the connector configuration, with the tick time. Nothing
  is imported silently, and the list can be changed later from Profile → Connectors.
- **Who they serve.** Each person's turns run on their own agent (Q-101), so imported tools
  only ever answer their owner's turns. In shared Threads they follow the J-2 permission
  `use_personal_skills_in_shared_threads` (default: allowed), extended to imported MCP
  servers and plugins.
- **The connector reports** which profile each agent uses and which imported tools it holds,
  so the web app can show it and warn when an agent still runs on the user's own profile.
- **The agent keeps its own capabilities** (Johannes, 2026-10-20: "we want claude to be able
  to manage things itself on its end, same for codex",
  [statement](../sources/johannes-intent-2026-10-20.md#the-agents-own-capabilities-stay-on-same-day-verbatim)). Using one's own agent
  is an opt-in, so DMW does not switch off its settings, skills or project configuration
  (AUD-18 decided this way); the dedicated profile only keeps tools the user did not tick
  out of DMW Threads.
- **Skill libraries come along with suggestions.** A user can port an existing skill
  library. The step suggests which skills fit the user's projects and Workflows, and why;
  the user picks. The import itself is skills.md S-6 (export and import, collision checks).

## OB-4 · What can be checked live

| Check | How | Cost | When |
|---|---|---|---|
| Paired | `GET /connectors`: an active connector | free | polling |
| Running | `online`, `report_received_at` | free | polling |
| Agent installed and signed in | report status from ACP `initialize` (CN-4) | free | at connector start, and on **Check again** |
| Codex profile | report `profile` per agent (G-3) | free | same |
| API key accepted | GTA's LLM listing and `routes.status` (as `keys set` does) | free | same |
| **Check again** | new `POST /connectors/{id}/capability-refresh` sends `capabilities.refresh`. The connector runs `initialize` again and opens one probe session **without a prompt** (CN-4). | no LLM call. It starts the agent's process once. | only on click |
| **Try it** | one test turn with fixed, fictional text (below) | one short LLM request, on the route the user picks. For an agent it counts against their plan; for a key it costs a few tokens. | only on click; the button says which route it uses |

**The test turn's text** is fixed and contains nothing personal:

> This is a connection test from DMW's setup guide. Do not call any tool. Reply with one
> line: the names of the DMW tools you can see, then "Connection works."

Listing the tools proves that DMW's MCP endpoint reached the agent, which is where setups
usually fail. The turn runs in a Thread, so it needs a project (OB-Q5). The guide calls
the existing endpoints: create a Thread in the person's project, go live on the chosen
connector and route, and send the message. It never uses a project's documents.

## OB-5 · Where it hooks in

- **Approved account, first sign-in:** the waiting page, the approval mail, then sign-in.
  `LoginForm` goes to its return path. When that is the default home and the session says
  `connector_setup_guide: not_introduced`, it goes to `/get-started` instead. A return path
  the person came with wins: a pairing link (`/connectors/pair?user_code=…`) is itself
  setup. The pairing outcome then offers **Continue setup**.
- **Invited accounts** and installations with `approval = "none"`: the same, at the first
  sign-in.
- **The first administrator,** after first-run setup (`/setup`) and the first sign-in: the
  same, plus step 1 while `public_origin` is not set.
- **Later sign-ins while setup is incomplete:** no redirect. A one-line banner under the
  top bar, on app pages except `/get-started` and `/connectors/pair`, says "This PC can't
  run agents yet." with **Continue setup** and **Not now**.
- **The way back:** **Setup guide** on Profile → Connectors, always shown. From a
  dismissed guide it is `resume`.
- **A dead end turned into a link:** **Go live…** with no usable connector links to the
  guide.

## OB-6 · Two candidate shapes

Both use OB-2's progress and the same step bodies (`steps/*.tsx`). They differ in where
the steps are shown.

### Shape A: a full-page guide at `/get-started`

```
┌ DMW ─────────────────────────────────────────────── [EN] [Light] Profile ┐
│ Set up this PC                                         [Do this later]   │
│ ┌──────────────────────┐ ┌──────────────────────────────────────────────┐│
│ │ ✓ Welcome            │ │ 3 · Pair                                     ││
│ │ ✓ Get the connector  │ │ Run this in a terminal on this PC:           ││
│ │ ● Pair               │ │ [Windows] [macOS] [Linux]                    ││
│ │ ○ Start it           │ │ ┌──────────────────────────────────────────┐ ││
│ │ ○ Agents             │ │ │ dmw-connector setup https://dmw.example… │⧉││
│ │ ○ API keys  optional │ │ └──────────────────────────────────────────┘ ││
│ │ ○ Try it    optional │ │ It opens the pairing page with a code.       ││
│ └──────────────────────┘ │ Approve it there, then come back here.       ││
│                          │ ◌ Waiting for your connector…                ││
│                          │                         [Back] [I have a code]│
│                          └──────────────────────────────────────────────┘│
└──────────────────────────────────────────────────────────────────────────┘
```

Step 5 in the same frame:

```
│ 5 · Agents                                                               │
│ Claude Code   ✓ Ready                                                    │
│ Codex         ! Signed in with your own profile. Your MCP servers would  │
│                 join shared Threads. Sign in to DMW's own profile:       │
│                 [ dmw-connector agents login codex                  ⧉ ]  │
│ Gemini CLI    – Not installed. Optional.                                 │
│                                         [Check again]  [Next]            │
```

**Modules**

```
frontend/src/api/connectorSetupApi.ts            types and decoders; the five calls below
frontend/src/features/connectorSetup/
  ConnectorSetupPage.tsx                         route, layout, footer           ~120
  SetupStepList.tsx                              the stepper, one status mark each ~60
  connectorSetupFlow.ts (+ .test.ts)             the page's machine (OB-2)      ~150
  useConnectorSetup.ts                           load, poll, check, dismiss     ~110
  SetupBanner.tsx                                the banner in AppShell          ~50
  afterSignIn.ts (+ .test.ts)                    where sign-in goes (OB-5)       ~30
  steps/WelcomeStep.tsx · ServerAddressStep.tsx · GetConnectorStep.tsx
       · PairStep.tsx · StartStep.tsx · AgentsStep.tsx · ApiKeysStep.tsx
       · TryItStep.tsx · DoneStep.tsx            one job each              ~50–120 each
  commands/connectorCommands.ts (+ .test.ts)     every command line, per OS; PairCommand uses it too
  commands/CommandLine.tsx                       a command with a copy button
  commands/operatingSystem.ts                    guess the visitor's OS; the person can switch
server/src/dmw/accounts/domain/connector_setup.py         phases, facts, derive (pure), guide machine
server/src/dmw/accounts/services/connector_setup_guide.py  read and change the stored state
server/src/dmw/api/routes/accounts/connector_setup.py     the routes below; builds the facts
server/src/dmw/api/routes/connectors/refresh.py           POST …/capability-refresh
```

**Types (web app)**

```ts
export type ConnectorSetupStepId =
  "welcome" | "server_address" | "get_connector" | "pair" | "start" | "agents" | "api_keys" | "try_it";
export type ConnectorSetupStepStatus = "done" | "current" | "to_do" | "waiting_for_administrator" | "not_applicable";
export type ConnectorSetupPhase = ApiSchema<"ConnectorSetupPhase">;   // generated from the server's enum
export type ConnectorSetupGuideState = ApiSchema<"ConnectorSetupGuideState">;

export interface ConnectorSetupStep {
  readonly id: ConnectorSetupStepId;
  readonly required: boolean;
  readonly status: ConnectorSetupStepStatus;
}
export interface ConnectorSetupProgress {
  readonly guide: ConnectorSetupGuideState;
  readonly phase: ConnectorSetupPhase;
  readonly complete: boolean;
  readonly steps: readonly ConnectorSetupStep[];
  /** ISO 8601: the newest report of any active connector, to end a check. */
  readonly latestReportAt: string | null;
}
```

The agents step reads per-agent detail from the existing `GET /connectors`
(`ListedConnector`), so no report is decoded twice.

**API**

| Endpoint | New or existing | Purpose |
|---|---|---|
| `GET /accounts/connector-setup` | new | `ConnectorSetupProgress` |
| `POST /accounts/connector-setup/introduce` · `/dismiss` · `/resume` | new | the stored machine; `illegal_state_transition` otherwise |
| `GET /accounts/sessions/current`, login response | changed | gains `connector_setup_guide` |
| `POST /connectors/{id}/capability-refresh` | new | free re-check; `connector_offline` (409) when not connected |
| `GET /connectors/downloads` and the file | new, only with OB-3 (a) | version, size, SHA-256, URL |
| `GET /connectors`, `…/server-address`, pairing routes | existing | as today |
| Thread create, go live, message | existing | the test turn |
| module C: `has_finished_turn(connector_ids)` | new query, behind the API layer | step 7 and `tried` |

**Effort:** server about 2 days (derivation, guide state, routes, refresh, the C query,
tests). Web app about 3 days. Connector dependencies (OB-Q3: a `setup` command, `profile`
in the report) about 1.5 days. OB-3 (a) about 1 day.

### Shape B: a checklist on the home page and in a drawer

```
┌ DMW ──────────────────── Threads Workflows Sources … [Setup 2/4 ▾] Profile ┐
│ Sources                                       ┌ Set up this PC ─── 2 of 4 ┐│
│ ┌ Set up this PC to run agents · 2 of 4 ────┐ │ ✓ Get the connector       ││
│ │ ✓ Get the connector                        │ │ ✓ Pair                    ││
│ │ ✓ Pair                                     │ │ ▾ Start it                ││
│ │ ▾ Start it                                 │ │   [dmw-connector run   ⧉] ││
│ │   [ dmw-connector run                ⧉ ]   │ │   ◌ Waiting…              ││
│ │   ◌ Waiting for your connector…            │ │ ○ Agents                  ││
│ │ ○ Agents                                   │ │ ○ API keys      optional  ││
│ │ ○ Try it                         optional  │ │ [Not now]                 ││
│ │                               [Not now]    │ └───────────────────────────┘│
│ └────────────────────────────────────────────┘                             │
│ V12/0001 …                                                                 │
```

**Modules:** `features/connectorSetup/SetupChecklist.tsx`, `ChecklistItem.tsx`,
`SetupDrawer.tsx`, `SetupChip.tsx` (in `layout/TopBar.tsx`), and the same `steps/`,
`commands/`, flow, hook and API as Shape A. There is no new route. On the first sign-in
the drawer opens once instead of a redirect.

**Effort:** server the same. Web app about 2.5 days.

### Comparison

| | A: full page | B: checklist and drawer |
|---|---|---|
| Focus for a first-time, non-technical user | one step at a time, room for commands and per-OS tabs | competes with the Sources list; the drawer is narrow for hashes and commands |
| Working beside a terminal | the page waits and moves on by itself | the same, and the rest of the app stays in view |
| Later visibility | the banner and the link | a chip on every page |
| Crowding | adds one banner line, only while incomplete | adds a chip to a top bar the design review already calls crowded (#2) |
| Public surface | one route, one banner | a chip, a drawer and a home card: three entry points to keep in step |
| Reuse | `steps/` can also show inside Profile → Connectors | the same |

### Recommendation: Shape A, with two things from B

Base: **Shape A.** From B, take (1) step bodies as standalone components, so Profile →
Connectors can show the agents step's body as "what to do next", and (2) the one gentle
banner. Rejected: B's top-bar chip and drawer (crowding, narrow), and a redirect on every
sign-in (a blocker in all but name).

## OB-7 · Words (namespace `connectorSetup`, `connectorSetup.json`)

German uses "Sie", as the design review settled. Commands and product names are not
translated.

| Key | en | de |
|---|---|---|
| `title` | Set up this PC | Diesen PC einrichten |
| `later` | Do this later | Später erledigen |
| `welcome.body` | DMW runs agents on your own PC, with your own plans and keys. These steps set that up. | DMW lässt Agenten auf Ihrem eigenen PC laufen, mit Ihren eigenen Abos und Schlüsseln. Diese Schritte richten das ein. |
| `welcome.start` | Set up this PC | Diesen PC einrichten |
| `welcome.notNow` | Not now, I only read and review | Jetzt nicht, ich lese und prüfe nur |
| `serverAddress.title` | Server address | Serveradresse |
| `serverAddress.administrator` | Set `threads.connector_hub.public_origin` to this server's public address, then restart the server. | Setzen Sie `threads.connector_hub.public_origin` auf die öffentliche Adresse dieses Servers und starten Sie den Server neu. |
| `serverAddress.member` | Waiting for your administrator to set the server address. | Ihre Administration muss erst die Serveradresse festlegen. |
| `get.title` | Get the connector | Connector holen |
| `get.node` | Install Node.js 24 LTS first. | Installieren Sie zuerst Node.js 24 LTS. |
| `get.verify` | Check that the file's SHA-256 matches: | Prüfen Sie, ob die SHA-256 der Datei übereinstimmt: |
| `pair.title` | Pair | Koppeln |
| `pair.body` | Run this in a terminal on this PC. It opens the pairing page with a code. Approve it there, then come back here. | Führen Sie das in einem Terminal auf diesem PC aus. Es öffnet die Kopplungsseite mit einem Code. Bestätigen Sie ihn dort und kommen Sie dann hierher zurück. |
| `pair.waiting` | Waiting for your connector… | Warte auf Ihren Connector … |
| `start.title` | Start it | Starten |
| `start.body` | Keep this running while you work in Threads. | Lassen Sie das laufen, solange Sie in Threads arbeiten. |
| `agents.title` | Agents | Agenten |
| `agents.ready` | Ready | Bereit |
| `agents.notInstalled` | Not installed. | Nicht installiert. |
| `agents.notLoggedIn` | Not signed in. Run: | Nicht angemeldet. Führen Sie aus: |
| `agents.userProfile` | Signed in with your own profile. Your MCP servers would join shared Threads. Sign in to DMW's own profile: | Mit Ihrem eigenen Profil angemeldet. Ihre MCP-Server kämen mit in geteilte Threads. Melden Sie sich im eigenen Profil für DMW an: |
| `agents.needOne` | You need at least one agent or API key that is ready. | Sie brauchen mindestens einen Agenten oder API-Schlüssel, der bereit ist. |
| `check` | Check again | Erneut prüfen |
| `checkTimedOut` | The connector did not answer. Is it running? | Der Connector hat nicht geantwortet. Läuft er? |
| `keys.title` | API keys | API-Schlüssel |
| `keys.body` | Optional. A key is checked with its provider for free, then kept in this PC's keychain. | Optional. Ein Schlüssel wird kostenlos beim Anbieter geprüft und dann im Schlüsselbund dieses PCs gespeichert. |
| `skip` | Skip | Überspringen |
| `try.title` | Try it | Ausprobieren |
| `try.body` | Sends one short test message. It uses {{route}}. | Sendet eine kurze Testnachricht. Sie läuft über {{route}}. |
| `try.send` | Send test message | Testnachricht senden |
| `done.title` | This PC is ready | Dieser PC ist bereit |
| `done.startThread` | Start a Thread on a document | Thread zu einem Dokument starten |
| `banner.text` | This PC can't run agents yet. | Dieser PC kann noch keine Agenten ausführen. |
| `banner.continue` | Continue setup | Einrichtung fortsetzen |
| `banner.notNow` | Not now | Jetzt nicht |
| `profileLink` | Setup guide | Einrichtungshilfe |

## OB-8 · Tests

Only the parts that can break quietly:

- **Server:** `derive_connector_setup` as a table: every phase, administrator versus
  member for the address, an API route with `invalid_key` not counting, a revoked
  connector not counting. The guide machine: allowed and illegal transitions, and two
  concurrent `dismiss` calls with one winner. The routes: authentication, CSRF, refreshing
  another user's connector (`resource_not_found`), and refreshing an offline one
  (`connector_offline`). The session carries the guide state.
- **Web app:** `connectorSetupFlow.test.ts` (as `pairingFlow.test.ts`: follow current, pick
  a step, a check ends on a newer report or a time-out). `afterSignIn.test.ts`: redirect
  only when `not_introduced` and the return path is home; a pairing link wins.
  `connectorCommands.test.ts`: quoting per OS, and the same pair command that
  `PairCommand` shows. The banner's visibility table. The existing `locales.test.ts`
  checks that en and de have the same keys.
- **Not tested:** wording, layout snapshots.

## OB-9 · Risks and open questions

Proposed entries for [open-questions.md](../open-questions.md). The numbers are
placeholders: file them under the next free numbers.

- **OB-Q1 (proposed Q-103) · How users get the connector.** Options: OB-3 (a) to (d).
  **Proposal:** (a) now, (b) and then signed installers later. *Decision for Johannes.*
- **OB-Q2 (Q-104) · GTA and first-party wheels from private Git (G-4).** Outside HisQu's
  GitHub, API-key routes and tools that pin first-party wheels do not install. Options:
  (a) ship GTA's wheel and the first-party wheels with the connector bundle, hash-pinned,
  into `find_links`; (b) make GTA public; (c) API-key routes only for people with access.
  **Proposal:** (a). It keeps GTA a separate repository, reused as it is. *Decision for
  Johannes.*
- **OB-Q3 (Q-105) · A `dmw-connector setup <server>` command (G-1, G-2, G-3).** It would
  write a default `connector.toml` with the server, Claude Code and Codex with `profile =
  "dedicated"`, and the default profile `dmw_tools_only`; then pair; and report each
  agent's profile. **Proposal:** yes, with `dedicated` as the default for both agents
  (RGC-1). It changes connector.md CN-3, so it goes through the connector spec first.
- **OB-Q4 (Q-106) · Who sees the guide.** Not everyone needs a PC (G-7). Options: (a)
  everyone meets it once, with **Not now, I only read and review**; (b) only people who
  have the `propose_change` role somewhere; (c) only when they first try to go live.
  **Proposal:** (a). It is simple, and a reviewer leaves with one click.
- **OB-Q5 (Q-107) · The test turn needs a project.** A new member may have none. Options:
  (a) a Thread in a project the person can propose changes in; if there is none, offer
  **New project** when permitted (J-1), else skip the step; (b) a new turn kind without a
  project or Thread, which module C does not have, and whose MCP token is scoped to a
  Thread. **Proposal:** (a). Step 7 is optional anyway.
- **OB-Q6 (Q-108) · Where the guide's state lives.** Options: (a) on the user record in
  module A; (b) the browser's `localStorage`. **Proposal:** (a). It follows the person
  across browsers and is one field.
- **OB-Q7 (Q-109) · Redirect once, or never.** Options: (a) open `/get-started` once,
  after the first sign-in; (b) never redirect, banner only. **Proposal:** (a). The brief
  asks to be guided, and a reviewer leaves with one click.
- **OB-Q8 (Q-110) · A requirement row.** The guide is not in the requirements' MVP rows
  (AGENTS.md: build only what they ask for). **Proposal:** add an FR-UI row ("A new account
  is guided from its first sign-in to a PC that can run a Thread; skippable, resumable"),
  as must or should, for Johannes to accept.

**Risks.**

- Option (a) makes the DMW server the trust anchor for the connector it serves. That is
  stated in the guide's text for administrators and in connector.md when built.
- Commands in the guide can drift from the CLI. `connectorCommands.ts` is the one place
  for them, and its test pins the pair command against `PairCommand`.
- Polling every 3 seconds is cheap but not free. It runs only on the waiting steps and
  only while the tab is visible.
- **Check again** starts the agent's process and opens a session without a prompt.
  For some agents that may show a sign-in page; that is the agent's own login, and it
  happens only on the person's click.
- The browser cannot see what is installed on the PC. Step 2 is done only when pairing
  succeeds, so a failed install shows as "still on Pair". The pair step therefore links
  to "The command was not found" help: Node not on `PATH`, or a new terminal needed.

## Not in this sketch

The account keychain (after the MVP), workspaces and permission profiles beyond the default (Q-46
is decided: DMW tools only until the PC owner allows more), tool consent, and running the
connector as a background service.

## Carry-over

None. v1 Connect is evidence that source installs were the stopgap there too.

## As built (F32, provisional)

**Built provisionally, awaiting acceptance** (2026-10-27, package P9). F32 decided that the
guide is offered at the first sign-in, that the connector's entry points glow while it is being
installed, and that cloud LLMs without a connector need an administrator's permission
([decisions-frontend.md F32](../decisions-frontend.md#f32--the-connector-onboarding-a-visible-state-and-cloud-models-only-with-permission)).
The rest of C-A1 is still a proposal; only what F32 needs is built.

**Built**

- **Stored state (OB-2, OB-Q6 (a)).** `connector_setup_guide {state, changed_at}` on the user
  record (`accounts/domain/connector_setup_guide.py`, `persistence/users.py`), moved by
  `kernel.state_machine` in one conditional write; a lost race is checked again, so the second
  of two `dismiss` calls is `illegal_state_transition`. Records without it read as
  `not_introduced`. Routes: `GET /accounts/connector-setup`, `POST …/introduce`, `…/dismiss`,
  `…/resume`.
- **The page (Shape A, OB-1).** `/get-started`, `frontend/src/features/connectors/setup/`:
  welcome with **Not now, I only read and review** (OB-Q4 (a)); the server address for
  administrators only, members wait; get the connector and pair (today's instructions, with
  `PairCommand`); start it; agents and API keys (step 6 as a hint, with each PC's
  `ConnectorRoutes` and **Check again**, the existing free refresh); then Done. It polls every 3 s
  while it waits on pairing or the first report, every 15 s otherwise, never in a hidden tab.
- **Once-only redirect (OB-5, OB-Q7 (a)).** `LoginForm` goes to `/get-started` when the return
  path is home, the guide is `not_introduced` and the setup is not complete; any other return
  path wins. Opening the page introduces the guide.
- **Entry points.** **Setup guide** on Profile › Connectors (always), **Continue setup** on a
  pairing's approved outcome, and `ConnectorSetupButton` ("Connect your PC") in the go-live
  form while no connector of the person's own PC is connected.
- **Glow.** `useConnectorSetupGlow()` (exported from `features/connectors/setup/`): true while the
  guide is `active` and no PC connector is online. Class `app-connector-glow`
  (`theme/base/components.css`), still under reduced motion.
- **Not your PC.** `GET /connectors` marks a person's "DMW server" host, paired once a
  project's settings let them use the server's keys (`hosted_by_server`, ADR-0023 PR-1). It
  never counts as this PC.

**Deviations from this sketch**

- **Path:** `features/connectors/setup/`, not `features/connectorSetup/`: the package owns
  `features/connectors/**`.
- **Progress is derived in the web app,** by one pure function (`setupProgress.ts`), not by a
  server endpoint. The reasons for the rejected variant no longer hold for what is built: the
  dismissal is stored on the server and follows the person; the finished-turn fact belongs to
  step 7, which is left out; the banner is not built. A route counts as usable by the route
  picker's own rule (`routeChoicesOf`), so the guide and the picker cannot disagree. If the
  banner or the session needs the phase on the server later, the function moves there whole.
- **No session field.** The sign-in reads `GET /accounts/connector-setup` once, instead of
  adding `connector_setup_guide` to every session response.
- **Steps 2 and 3 share one view:** the server cannot see an installation, only a pairing.

**Left out:** the test turn (step 7, OB-Q5), the connector `setup` command (OB-Q3), the
downloads route and OB-3 (OB-Q1), G-3's profile warning, and the banner (shell, proposed to P1).

**Cloud LLMs without a connector (F32's third bullet), verified on the server.** Without a PC
connector, only the server routes a project's group rule allows can run:

- A non-PC host exists only for a person a project's rule `server_key_groups` lets use the
  keys (after the switch to groups as permission sets: a person one of whose groups has "Run
  agents on the server's API keys" there; accounts.md GS-2) (`accounts/services/server_key_users.py`, `everyone`; `threads/server_keys/hosts.py`,
  `sync_hosts` pairs it); the keys themselves only through `Action.MANAGE_SERVER_KEYS`
  (`api/routes/server_keys/__init__.py`, `_administrator`).
- It is online only while some project still lets the person use the keys
  (`threads/server_keys/hosts.py`, `sync_hosts`).
- Every turn on a server key needs a causer whom the Thread's project lets use the keys
  (`Action.USE_SERVER_KEYS`); otherwise `not_a_server_key_user`
  (`threads/server_keys/turns.py`, `_admit`).
- No other server code calls an LLM provider: GTA is used only in `threads/server_keys/`.

Where nothing of the person's is connected, the button says that cloud LLMs run on the
server's keys only for the groups a project names, and points to asking a project
administrator.
