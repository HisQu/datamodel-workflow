# Connector installer and tray (F47, F50)

Status: **decided and built** (2026-10-27). Johannes accepted ADR-0036 and O-1 to O-5 on 27 Oct, late
afternoon, and refined O-3, O-4 and O-5 the same day ([his words](../sources/johannes-intent-2026-10-26.md#his-answers-to-the-eight-decisions-27-oct-late-afternoon)).
What was built, and where it departs from the sections below, is [CI-13](#ci-13--as-built-27-oct).
Answers OB-Q1 ([onboarding.md OB-3](../components/onboarding.md#ob-3--getting-the-connector-without-the-repository-decision-for-johannes)).
Contract: [F47](../decisions-frontend.md#f47--getting-the-connector-as-simple-as-possible) and
[F50](../decisions-frontend.md#f50--the-connector-in-the-tray-always-visible-in-the-users-control),
his words in [johannes-intent-2026-10-27-frontend.md](../sources/johannes-intent-2026-10-27-frontend.md#following-the-guide-fails-a-downloadable-installer-instead-f47).
Code: `connector/src/packaged/` and `connector/scripts/package-sea.mjs` (one executable),
`connector/src/agentPrograms/`, `connector/packaging/tray/` (tray and installer),
`server/src/dmw/api/routes/connectors/releases.py` (release channel). Releasing:
[connector-release.md](../connector-release.md).

## CI-1 · What is asked

A historian downloads one installer, double-clicks it, and never opens a console. The installer
needs no administrator rights. It starts the connector in the background and at sign-in, and
registers a `dmw-connector://` link. Then "Connect this PC" in the browser plus one "Approve"
pairs the PC. The setup installs Claude Code or Codex if missing and guides the sign-in. Updates
come from the DMW server. A tray icon shows the state by colour. Builds are unsigned for now;
signing later goes through the university's DFN/GÉANT certificate.

**Owner and level.** The connector program (`connector/`, TypeScript on Node 24,
[ADR-0005](../adr/0005-connector-in-typescript-with-acp.md)) stays the one owner of connector
behaviour: pairing, agents, tools, keys, status. Packaging and the tray are a thin launcher
around it. The tray shows what the connector reports and starts what the connector offers. It
never decides or works out connector facts. The evidence below confirms this owner. Every gap
the PoC found is a connector feature (CI-4), not tray code.

```mermaid
flowchart LR
  Browser["Browser: DMW web app"] -- "dmw-connector://pair?server=…" --> Tray
  Browser <-- "approve, status" --> Server["DMW server"]
  subgraph PC["Historian's PC (installed per user)"]
    Tray["Tray app (Tauri 2, Rust)"] -- "starts, stops, reads status" --> Connector["dmw-connector (one executable, Node 24 inside)"]
    Connector -- "same executable, internal subcommand" --> Adapters["ACP adapters, MCP bridge, Node tools"]
    Adapters --> Agents["Claude Code / Codex / OpenCode program (fetched on demand)"]
    Connector --> Uv["uv (fetched on demand) for GTA and Python tools"]
  end
  Connector <-- "WebSocket (ADR-0011)" --> Server
  Tray -- "updates (signed manifest)" --> Server
```

## CI-2 · The spike: one executable without a Node install

Built from HEAD `479b89e0` in a scratch copy, with the spike entry `connector/packaging/spike/entry.mjs`.
That entry dispatches the internal subcommands of CI-2.2 and changes no connector code. One scratch
patch: the version is read through a JSON import instead of `createRequire` (CI-4.2).

### CI-2.1 · Measurements (Windows 11, x64)

`help` is the start time (best of five, loads the whole CLI). `status` runs ACP `initialize`
on both agents, each through the same executable. Idle memory comes from the whole program,
loaded and waiting.

| | Node 24.19 SEA | Bun 1.4.4 `--compile` | Deno 2.9.7 `compile` | `@yao-pkg/pkg` 6.24 | plain Node (today) |
|---|---|---|---|---|---|
| Build | works: esbuild to one CommonJS file; keyring add-on and adapters as embedded assets | works directly | works only from a pre-bundled file (the raw build embeds all of `node_modules`: 951 MB) | builds, fails at run time: `ERR_VM_DYNAMIC_IMPORT_CALLBACK_MISSING` | – |
| Keyring round trip (service `dmw-packaging-spike`) | ok | ok | ok | – | – |
| Claude and Codex adapters ready via self-dispatch | both | both | both | no | both |
| Node item tool under Node's permission model | **yes** (flags through `NODE_OPTIONS`; read outside denied) | **no**: flags ignored, read outside allowed | **no**: same | – | yes |
| Size | 94 MB | 115 MB | 82 MB | 102 MB | Node install + 860 MB `node_modules` |
| Start (`help`) | 419 ms | 388 ms | 399 ms | – | 629 ms |
| `status` | 1085 ms | 1119 ms | 913 ms | – | 1334 ms |
| `status` peak working set | 100 MB | 119 MB | 108 MB | – | 131 MB |
| Idle working set / private | 99 / **76** MB | 92 / 202 MB | 106 / 81 MB | – | 133 / 118 MB |

Linux x64, cross-built on Windows, run in a disposable `ubuntu:24.04` container (2 CPUs, 2 GB):

| | Node SEA | Bun | Deno |
|---|---|---|---|
| Size | 133 MB | 116 MB | 111 MB |
| Start (`help`) | 800 ms | 621 ms | 853 ms |
| Idle RSS | 120 MB | 82 MB | 111 MB |
| Claude adapter via self-dispatch | ready | ready | ready |
| Keyring without a Secret Service | fails: "Couldn't access platform storage: PermissionDenied" | same | same |
| Keyring with D-Bus and gnome-keyring | ok | ok | ok |

**Linux keyring.** `@napi-rs/keyring` needs a Secret Service on the session D-Bus: GNOME
Keyring, KWallet or KeePassXC. Desktop sessions have one. Headless servers, containers and WSL
usually don't; there the connector fails closed with `SecretStoreUnavailableError` (Q-48).

**macOS (unverified, nothing can run here).**
- **Bun:** cross-compiles to `darwin-arm64` (93 MB). The macOS keyring add-on is not embedded yet.
- **Node SEA:** the docs require `codesign --remove-signature`, `postject … --macho-segment-name NODE_SEA`
  and an ad-hoc `codesign --sign -` ([Node 24 SEA docs](https://nodejs.org/docs/latest-v24.x/api/single-executable-applications.html)).
- **Apple Silicon:** it runs no unsigned code at all, so at least an ad-hoc signature is required.
- **CI coverage:** Node tests SEA on macOS arm64 only; x64 is "not supported".

### CI-2.2 · Every `process.execPath` child, in one executable

In one executable `process.execPath` is the executable itself. The connector therefore
dispatches internal subcommands, as the spike entry does:

| Child today | In one executable | Verified |
|---|---|---|
| ACP adapters: `[execPath, <adapter bin.js>]` (`routes/acp/adapterLaunch.ts:71`) | `[exe, "__adapter", <agent>]`; the adapter is a lazily imported bundle (Claude's uses top-level await, so in the Node SEA it is its own ESM asset, imported from a hash-named cache file) | Windows, Linux |
| MCP bridge: `[execPath, main.js, "mcp-bridge"]` (`runtime/connectorRuntime.ts:62`) | `[exe, "mcp-bridge"]` (the subcommand exists; only the script path goes) | spike entry drops the path |
| Node item tools: `[execPath, --permission, --allow-fs-read=…, tool.mjs]` (`tools/node/nodeToolRuntime.ts:44`) | `[exe, "__node-tool", tool.mjs]` with the flags in `NODE_OPTIONS`; a SEA honours `NODE_OPTIONS` by default (`execArgvExtension: "env"`) | Windows: permission on, read outside denied, inside allowed |
| Codex catalogue: `[execPath, <codex.js>, "debug", "models"]` (`capabilities/catalogues/modelCatalogue.ts:51`) | `[CODEX_PATH, "debug", "models"]`, already supported once `CODEX_PATH` is set | – |
| codex-acp starts `execPath + @openai/codex/bin/codex.js` unless `CODEX_PATH` is set | the connector always sets `CODEX_PATH` to the fetched program | Windows, with the agent's `env` |
| claude-agent-acp looks up `claude.exe` in a platform package unless `CLAUDE_CODE_EXECUTABLE` is set | the connector sets `CLAUDE_CODE_EXECUTABLE` | adapter code read; `initialize` needs no program |
| Files beside the code via `import.meta.url`: `package.json` (`config/connectorVersion.ts`), `tool-sdk/node/`, `tool-sdk/python/` | the version through a JSON import (inlined); the tool SDK files as embedded assets written to the data folder when a tool runs | version only |
| `@napi-rs/keyring`'s `.node` add-on | embedded asset, written to a hash-named cache file, loaded with `process.dlopen` (Node SEA) | Windows, Linux |

Bun and Deno keep `import.meta.url` and Node APIs working enough for all of the above except
the Node item tools: neither honours Node's permission model, so P-6's boundary
([processes.md](../components/processes.md#p-4--where-tools-run), ADR-0015) would fall away.

## CI-3 · Answer to OB-Q1

**Yes. The connector with its native parts builds into one self-contained executable with no
Node install: Node 24's single executable application (SEA).** Verified on Windows (all checks)
and Linux (container); macOS is unverified (CI-2.1). It is the recommended form because:
- it keeps the runtime ADR-0005 chose and the tests run on;
- it keeps Node's permission model for Node item tools, which Bun and Deno drop;
- it has the lowest private memory of the candidates.

Bun and Deno would mean a runtime change, which needs its own ADR, and they break P-6.
`@yao-pkg/pkg` fails on dynamic `import()`, and its `--sea` mode is Node SEA.

Caveats:
- **Stability:** SEA is "Stability 1.1, Active development" in Node 24 and 26.
- **Node 24 limits:** only a CommonJS main, so the spike needs an esbuild bundle plus assets.
- **Node 26:** becomes LTS in October 2026. It adds an ESM main (`mainFormat: "module"`) and
  `node --build-sea`, and from 26.9 a virtual file system for assets
  ([Node 26 SEA docs](https://nodejs.org/docs/latest-v26.x/api/single-executable-applications.html)).
  Moving the connector to Node 26 removes most of the build script; only the native add-on still
  needs a real file.

F47 settled the way users get the connector: the downloadable installer (CI-6) carries this
executable. The copied command stays as the backup. It fetches the same executable and checks its SHA-256.

## CI-4 · What the connector itself must add (owner: connector)

The PoC stubs all of these. They belong to the connector, not to the tray or the installer.

1. **Packaged dispatch.** Internal subcommands for the adapters (`__adapter <agent>`) and Node
   tools (`__node-tool`, permission flags through `NODE_OPTIONS`). An `mcp-bridge` launch with no
   script path, chosen by `node:sea`'s `isSea()`. This replaces `packaging/spike/entry.mjs`.
2. **Bundle-friendly file access.** The version through a JSON import. The tool SDK files and the
   keyring add-on through one "bundled files" module, which reads from disk in development and
   from SEA assets when packaged.
3. **Pairing from a link.** `dmw-connector://pair?server=<origin>` carries no secret. The tray asks
   "Connect this PC to <origin>?", then runs the connector's existing device flow (CN-2), which
   opens the approval page in the signed-in browser. That gives one click plus one Approve, and
   needs no new pairing mechanism. Any web page can open such a link, so the confirmation and the
   origin check stay. `pair` already records its own `[[servers]]` (F57, being built).
   **Superseded for connector 0.1.2 (F122, 29 Oct; built provisionally, awaiting acceptance):**
   the link also carries a one-time pairing ticket of the signed-in account, the tray's
   confirmation names that account, and the browser's Approve drops out; see
   [connector-protocol.md](../components/connector-protocol.md#pairing-ticket-f122-built-provisionally-awaiting-acceptance).
   A link without a ticket still pairs as above.
4. **A local status interface for the tray**, read-only, on the loopback interface or a named
   pipe, guarded by a per-installation token. It reports:
   - the state as a short label plus a detail, for example "Needs attention" and "This PC is not
     paired with …" (the PoC's one-line message is far too long for a menu);
   - server and account;
   - each agent: installed, signed in, ready;
   - whether a turn is running ("working");
   - tool approvals waiting, with the approval page's address;
   - the log folder.

   Plus commands: graceful stop (which also ends agent processes; the PoC can only kill the
   process), pause, resume.
5. **Agent programs on demand** (CI-5): `agents install <agent>`, setting `CLAUDE_CODE_EXECUTABLE`,
   `CODEX_PATH` or OpenCode's path; and `agents login`, which exists.
6. **uv on demand** (CI-5). Built for Python tools (28 Oct, "As built" below) and GTA (BA12-04);
   since 17 Nov the pinned uv is the only one, never the PC's own.
7. **Start in the background.** `run` without a terminal: logs to its file only, and no
   `NoTerminalError` when started from the tray.
8. **Open the PC's own page from a link, signed in.** *Superseded (28 Oct, F85): the web app
   asks the connector through the server (connector.md TA-5); the tray handles only `pair`.* `dmw-connector://agents` (and
   `…://approvals`) make the tray open the connector's own page ("DMW on this PC", already
   built for F49: Sign in, Turn on/off per agent) with a fresh one-time sign-in link, which only
   the connector can make. The web app's provider cards and **Approve on this PC** then use this
   link instead of the PC's `http://127.0.0.1:<port>/` address. Whichever PC's browser opens it,
   that PC's own connector answers, so a card no longer has to guess which PC the browser is on
   (a limit of today's loopback links), and the person skips the page's "Sign in from this PC"
   step. The page and its session rules (TA-1) stay as they are.

## CI-5 · Agents and uv without a console

> Superseded for agent programs by O-3 (CI-13): DMW downloads no agent program; it finds the
> person's own install. Brought back as one of two choices on 27 Oct (Johannes: "We should give
> the option for choice"): the pinned download below is the "bundled" program, offered at the
> connector's setup to download with it, as an opt-out (Johannes, 27 Oct, late evening); their
> own install is the other (CI-13, "Agent program choice"). The rest stays as the record of the
> options.

- **Pinned agent programs, fetched when the person turns the agent on.** The adapters were tested
  with exact program versions: `claude-agent-acp` 0.93.0 with Claude's agent SDK 0.3.300, and
  `codex-acp` 2.2.2 with `@openai/codex` 0.160.x. The connector's lockfile already pins each
  platform package by `sha512` integrity, so the connector fetches exactly that tarball from the
  npm registry, where the providers publish it, and checks the hash. It unpacks it into its data
  folder, outside the person's PATH, and points the adapter at it. Codex on Windows needs the whole
  `vendor/` folder (`codex.exe`, `codex-command-runner.exe`, `codex-windows-sandbox-setup.exe`,
  `rg.exe`). Sizes: Claude 259 MB, Codex 430 MB. The person sees "Downloading Claude Code (260 MB)…",
  never a console.
- **The providers' own installers instead** (`irm https://claude.ai/install.ps1 | iex`, Codex's
  `install.ps1`) run without administrator rights and update themselves
  ([Claude Code setup](https://code.claude.com/docs/en/setup), [Codex README](https://github.com/openai/codex/blob/main/README.md)).
  But they install the newest version, which can drift from what the pinned adapter expects.
  Kept as the fallback; see O-3.
- **Sign-in.** Built for F49 (connector.md "As built: agents connected from the PC's own page"):
  the connector starts the agent's own browser login through ACP, without a window, from the
  PC's own page (**Sign in** per agent) or `dmw-connector agents login <agent>`. The tray's
  "Set up an agent…" opens that page (CI-4.8). Before that, the setup asks
  whether the person has an account:
  - Claude Code needs Pro, Max, Team, Enterprise or Console; the free plan has no Claude Code.
  - Codex needs a ChatGPT Plus, Pro, Business, Edu or Enterprise plan, or an API key.

  If not, the setup links to sign-up. Git for Windows is optional for Claude Code (without it,
  it uses PowerShell).
- **OpenCode** (`opencode acp`, added by the builder) ships the same way: a program fetched on
  demand.
- **uv**: fetched when the first API route or Python tool needs it, from uv's GitHub release
  (`uv-<target>.zip` with its `.sha256`), with the hash pinned in the connector build. GTA
  itself still comes from private Git ([OB-Q2](../components/onboarding.md#ob-9--risks-and-open-questions)).

## CI-6 · Toolkit for installer and tray: Tauri 2 recommended

| Need | Tauri 2 | Go tray (`fyne-io/systray`) + NSIS/Inno, pkgbuild, AppImage | Electron (contrast) |
|---|---|---|---|
| Tray with menu | core `tray-icon` | yes; cgo; Linux through D-Bus StatusNotifier; macOS needs an app bundle ([README](https://github.com/fyne-io/systray)) | yes |
| Per-user install, no admin | NSIS `currentUser` is the default, into `%LOCALAPPDATA%` ([docs](https://v2.tauri.app/distribute/windows-installer/)) | Inno `PrivilegesRequired=lowest`, written by us | yes |
| Start at sign-in | autostart plugin (Windows `Run` entry, macOS LaunchAgent) | written by us, per OS | yes |
| `dmw-connector://` link | deep-link plugin, registered by the installer; single-instance passes it to the running app ([docs](https://v2.tauri.app/plugin/deep-linking/)) | written by us, per OS | yes |
| Updates from our server | updater plugin: a static JSON manifest; the signature is mandatory ([docs](https://v2.tauri.app/plugin/updater/)) | written by us, signature check included | electron-updater |
| Notifications | notification plugin | per OS, written by us | yes |
| Size and memory | PoC tray: 5.3 MB exe, **23 MB working set, 4.6 MB private** idle; installer 25 MB including the 94 MB connector | small (not measured) | ships Chromium; not measured here |
| New language in v2 | Rust (HisQu precedent: `HisQu/paredros-app` is Tauri 2) | Go | none (TypeScript) |

**Recommendation: Tauri 2.** Every need above is a maintained official plugin. The Go route
makes us write and keep the installer, updater, link and autostart code for three systems.
Electron would put a browser engine next to a tray. A Rust tray without Tauri (the `tray-icon`
and `muda` crates Tauri uses) would be smaller still, but rebuilds the same plugins.

**Hard to reverse: Rust in v2 needs an ADR (proposed ADR-0036) and Johannes's acceptance.** The
PoC is **built provisionally, awaiting acceptance**. The tray stays thin: about 480 lines of Rust including its tests,
with no connector logic in them.

## CI-7 · The proof of concept (Windows, built and tried 2026-10-27)

`connector/packaging/tray/`:
- **Sidecar:** a Tauri 2 tray app with the Node SEA connector as its sidecar.
- **Installer:** a per-user NSIS installer, plus a `dmw-connector://` handler, a Start menu
  entry and an uninstall entry.
- **Start at sign-in:** turned on at the first run; afterwards only the menu changes it.
- **Menu:** the F50 skeleton — status; server and account; Agents ›; tool approvals waiting;
  Open DMW; Pause or Resume; Start at sign-in; Show logs; Quit.

| Checked | Result |
|---|---|
| Silent per-user install | 3.1 s, exit 0, no administrator rights |
| Link registered | `HKCU\Software\Classes\dmw-connector` → the tray with `"%1"` |
| A pairing link reaches the running tray | yes (single instance); a foreign link (`…://run`) is refused |
| Sidecar against a test configuration | started, ended with exit 2 "This PC is not paired with https://dmw.example.invalid", shown as needs attention with a notification |
| Without a test configuration | no sidecar started (CI-7.1) |
| Uninstall | removes files, link handler, `Run` entry, Start menu and uninstall entry; leaves the tray's own app-data folders unless "delete app data" is ticked |
| Unit tests | 4 pass: the state machine (`connector.rs`) and the link check (`links.rs`) |

**States the PoC detects today**, from the process alone:
- starting (just spawned);
- ready ("Connecting to …" on stdout);
- needs attention (exit code 2: not paired, already running, a setting);
- offline (any other exit, or start failure);
- paused (stopped from the menu).

**States that need the connector's status interface (CI-4.4):**
- working (a turn running);
- needs attention for a waiting tool approval;
- the difference between connecting and connected, and a dropped hub connection while the
  process lives;
- per-agent readiness, server and account.

### CI-7.1 · Test installs never share the real one's identity

On 27 Oct the first PoC build was installed into the same per-user path as a real install, and
its tray started the connector with the person's default `connector.toml`. Since then:
- the PoC starts the connector only with a configuration a test names in
  `DMW_TRAY_CONNECTOR_CONFIG`;
- test builds use their own identity (`tauri build --config` with productName "DMW Connector
  PoC Test", identifier `de.hisqu.dmw.connector.poctest`, scheme `dmw-connector-poctest`);
- test builds install silently into a scratch folder (`/S /D=<folder>`).

The product drops the guard once CI-4.3 writes the connector's own configuration.

## CI-8 · The tray icon (F50, Johannes's feedback 27 Oct)

> Superseded by CI-13: Johannes asked for DMW's logo, "not just a circle". The design below kept
> the logo's white disc, which at 16 px read as a circle with an M.

The icon is DMW's own symbol from `frontend/public/icons/dmw-icon-256.ico`. The M carries the
state colour; the D and W stay DMW navy. `connector/packaging/tray/icons/generate_tray_icons.py`
derives all icons from that file:
- it splits each pixel into white, navy and gold, so anti-aliased edges survive the recolouring;
- it thickens strokes per size and sharpens edges for the 16 and 32 px designs;
- it draws the badges pixel by pixel.

| State | M | Second cue |
|---|---|---|
| starting | DMW gold | none |
| ready | green | none |
| working | blue | badge with three dots |
| needs attention | red-orange | badge with "!" |
| offline | grey, D and W dimmed | badge with a bar |
| paused | grey, D and W dimmed | badge with a pause sign |

The white disc has a faint outline so it holds on light taskbars. The tray picks the 32 px
design from 150 % display scaling up. The installer and the executable use DMW's multi-size
`.ico` unchanged.

## CI-9 · Server side and updates (owners: server, web app)

1. **CI release job per system** (Windows, macOS, Linux runners): builds the SEA, the tray and
   the installer. It writes `SHA256SUMS` and the Tauri updater signature.
2. **Server routes:**
   - `GET /connectors/downloads` lists each installer with version, size, SHA-256 and URL
     (OB-3 (a)'s route).
   - `GET /connectors/updates/latest.json` is in Tauri's static format: `version`, `notes`,
     `pub_date`, and `platforms.<os>-<arch>.{url, signature}`.

   The server names the connector version it expects, so the connector always matches its protocol.
3. **Trust:**
   - **Updates:** the updater's signature key is held by the release job, not by the DMW
     server. So updates have an anchor the server cannot forge, which closes OB-3 (a)'s gap.
   - **First download:** trust on first use from the server, with the SHA-256 shown on the page.
4. **Web app ("Set up my PC", F46):**
   - one download button for the detected system;
   - a "Connect this PC" button that opens `dmw-connector://pair?server=<origin>`; if nothing
     answers within a few seconds, it says to install first;
   - the page then shows the connector online and continues with the agents;
   - a picture of the SmartScreen steps (CI-10).

```mermaid
sequenceDiagram
  actor H as Historian
  participant W as Web app
  participant T as Tray
  participant C as Connector
  participant S as DMW server
  H->>W: Connect this PC
  W->>T: dmw-connector://pair?server=origin
  T->>H: Connect this PC to origin?
  H->>T: Connect
  T->>C: pair origin (device flow, CN-2)
  C->>S: device authorization request
  C->>W: opens the approval page (same browser)
  H->>W: Approve
  S-->>C: paired; C writes its [[servers]]
  T->>C: run
  C->>S: hub connection
  W->>H: "This PC is connected"
```

## CI-10 · Unsigned for now, signed later

- **Windows.** An unsigned download shows "Windows protected your PC". The person clicks
  "More info", then "Run anyway". The setup page shows this with a picture, before the download
  starts. Each new version starts without SmartScreen reputation.
- **macOS.** Since macOS 15 the Control-click override is gone. The person opens System
  Settings › Privacy & Security › "Open Anyway" and authenticates as an administrator
  ([Apple developer news](https://developer.apple.com/news/?id=saqachfa)). That clashes with
  "no administrator rights", so Mac users need Apple's Developer ID and notarisation first.
- **Linux.** An AppImage needs no signature. But a browser download is not executable: the
  person must allow "run as program", which historians will stumble over.
- **Signing later.** An OV code-signing certificate through DFN/GÉANT, via the university's IT
  department (kept on record, F47). Code-signing keys must live on hardware (a token or a cloud
  HSM), so the release job signs through that. Alternatives: Microsoft's cloud signing, or
  SignPath Foundation for open source.

## CI-11 · Build plan

1. ADR-0036 (Rust tray with Tauri 2), for Johannes's acceptance.
2. Connector: CI-4.1, CI-4.2 and CI-4.7 (packaged dispatch, bundle-friendly files, quiet
   background run). Then `npm run package` builds the SEA (from `packaging/spike/build-node-sea.mjs`).
3. Connector: CI-4.4 (status interface), CI-4.3 (pairing from a link) and CI-4.8 (the PC's own
   page from a link); the web app's cards and Approve on this PC switch to that link.
4. Tray: read the status interface; confirmation dialog for links; real Open DMW, Show logs,
   Set up an agent; remove the PoC guard.
5. Connector: CI-4.5 and CI-4.6 (agents and uv on demand, hash-checked).
6. Release job and server routes (CI-9); the updater wired in the tray.
7. Web app: download button, Connect this PC, SmartScreen picture.
8. macOS and Linux packages; Developer ID before Mac users; signing before real users.

## CI-12 · Open points for Johannes

> Answered on 27 Oct: O-1 yes (ADR-0036 accepted); O-2 green ready; O-3 no downloads, the person
> installs the agent, DMW checks; O-4 Mac stays unsigned; O-5 HisQu's release job holds the key,
> and updates must be at least as good as T3 Code's. See CI-13.

- **O-1** Accept Rust (Tauri 2) for the tray and installer? (ADR-0036; the PoC waits on this.)
- **O-2** Ready colour: a green M (proposed), or DMW's gold M for ready and grey for starting?
- **O-3** Agent programs: DMW's own pinned copy per agent, fetched and hash-checked (proposed),
  or the person's own installed Claude Code or Codex? Pinned can't drift from the adapter; their
  own copy saves 260 to 430 MB and updates itself.
- **O-4** macOS needs Developer ID before Mac users (admin password otherwise); Linux AppImage
  needs "run as program". Accept the Linux friction, or offer a `.deb` (which needs admin)?
- **O-5** Who holds the updater signing key: the HisQu release job (proposed)?

**To check before building:**
- Linux tray on vanilla GNOME: Tauri's tray uses AppIndicator, which GNOME shows only with its
  extension; not verified here.
- Tauri's Linux runtime needs WebKitGTK even with no window.
- macOS: the SEA signing steps.

## CI-13 · As built (27 Oct)

| Item | Built | Departs from |
|---|---|---|
| One executable (CI-4.1, 4.2, 4.7) | `src/packaged/`: `selfCommand` starts the connector again for the MCP bridge, the carried adapters (`__adapter`) and Node tools (`__node-tool`, permission flags in `NODE_OPTIONS`); `bundledFiles.ts` for the tool SDKs and the keyring add-on. `npm run package` builds it (99 MB). `run --tray` writes nothing for a terminal. | The version is fixed by the packaging script, not read through a JSON import (the build's `rootDir`). |
| Status interface (CI-4.4) | `run --tray`: status as JSON lines on stdout, requests on stdin (stop, open_page, check_agents); stdin's end stops the connector. `runtime/runtimeStatus.ts` decides the summary. | Not loopback or a named pipe with a token: the tray is the parent and the only one on the pipe, so no port and no token are needed. Pause is a graceful stop. |
| Pairing from a link (CI-4.3) | The tray confirms "Connect this PC to <origin>?", runs the connector's `pair`, starts it again. With the link's pairing ticket (F122, 0.1.2): the tray asks `pair --ticket-stdin --look-up` for the account, confirms "Connect this PC to <origin> as <email>?", and `pair --ticket-stdin` pairs without the browser's approval page. | The link carries a secret since F122 (built provisionally, awaiting acceptance). |
| The PC's page from a link (CI-4.8) | Superseded (F85): the web app's "on ‹PC›" buttons send `page.open` through the server, and the connector opens its page signed in (`#unlock=…&section=…`); the tray's menu opens it too. The tray's `agents` and `approvals` links are gone; only `pair` stays. | – |
| Agent programs (O-3) | `src/agentPrograms/`: Claude Code, Codex, OpenCode found on PATH or where the owner named them, with version, executable identity (real path, size, time) and owner (`user`; `managed` under `agent-programs/`, none yet). A missing one: one line with the official install page and Check again. Watched every 30 s; a replaced program is discovered again. Compatible, incompatible or unknown from what the agent negotiates, never from a version table. | CI-5's pinned downloads. Newer versions are never flagged (Johannes, 27 Oct). Identity and compatibility reach the page and tray, not yet the server's report. |
| Agent program choice (27 Oct) | `[agents.<id>] program = "bundled" \| "own"` for Claude Code and Codex, bundled by default; the PC's page shows both side by side, with the own install's path and version, and writes the choice (`ConfigurationWriter.setAgentProgram`). Bundled: the platform package the lockfile pins below the adapter's dependency (`@anthropic-ai/claude-agent-sdk`, `@openai/codex`), matched by the lockfile's `os` and `cpu`; from source the installed `node_modules` copy, packaged a copy in `agent-programs/` (size from the registry), checked against the lockfile's sha512 before unpacking with the system's tar, one state machine per agent (idle, downloading, failed). The packaged connector carries `package-lock.json` for this. | O-3's "DMW downloads no agent program", now one of two choices. musl Linux has no bundled program. |
| Agent download at setup (27 Oct, late evening) | Johannes: the bundled programs "should come at the same place as the connector and be an opt out", the default set by an existing install where feasible. Offered where the tray connects the PC (CI-4.3), after the person confirms the server: the tray runs `dmw-connector agents offer` (`agentPrograms/programSetup.ts`) and asks per bundled program nobody chose yet, in the connector's words, what it is and its size, **Download** first; an agent whose own install the connector finds (`installedProgramPath`, the same lookup as the page) gets `own` and no question. `pair --program <agent>=bundled\|own` writes the answers once paired. A chosen bundled program then downloads by itself when the connector runs (`downloadsByItself`), also after a switch on the PC's page; **Download** stays for an agent nobody chose (a PC paired from a terminal) and after a failed download. | Native dialogs have no tick boxes: one question per agent stands for a ticked box. An agent already installed is not asked; switching to bundled is on the PC's page. The web page and the installer can't see what is installed on the PC; the Windows installer would need its own NSIS template. |
| Tray (F50) | Tauri 2, one state machine; DMW's D-M-W monogram without the disc, M in green, amber, red or grey; menu from the connector's report. Test identities need a test configuration. | CI-8's disc icon and its six states. |
| Updates (O-5, provider-updates report) | The paired server's `/api/connectors/releases/latest.json`; checks 15 s after start, then every 4 min while online, jitter, backoff to 1 h, 204 when nothing is newer. Downloads in the background; installs on the person's Install, between turns; install-at-idle is a setting, off until Johannes approves it. Recovery to the last version that ran, that version only. Signed with DMW's updater key; `requireSignedVersion` on. Since F159 (3 Nov): the public key is in `tauri.conf.json`, so every build is keyed; the Connectors page's **Update** reaches the tray through the connector (`update.install`, feature `updates/1`) and installs in one click. | CI-9's `/connectors/updates/latest.json`: versioned release folders on the server instead, so the recovery route has the old release. |
| Release job (CI-9.1) | Builds without any secret: fleet jobs (`just connector-release`) or `.github/workflows/connector-release.yml`; the PC that holds the updater key signs and writes `latest.json` (`just connector-release-sign`), checking each signature first (connector-release.md RE-1, RE-2). | The key left GitHub (F159): a private repository's environment can't require a reviewer, and GitHub Actions refused the run for billing (29 Oct). |
| macOS (O-4) | Built in CI, ad-hoc signed, not by Apple; users allow it in Privacy & Security. | CI-10's "Developer ID before Mac users": Johannes keeps Mac unsigned until it becomes necessary. |
| Web (CI-9.4) | Download button for this browser's system with SHA-256 and the SmartScreen or Gatekeeper note; Connect this PC. | No picture of the SmartScreen steps yet. |
| uv on demand (CI-4.6, 28 Oct; design pass D-13) | A PC whose configured `uv` doesn't start still offers Python tools: the connector downloads the uv release `versions.toml` pins for its system (`[[connector_tool]]`, the `[[tool]]` uv version, sha256 from the release's checksum file; the connector carries versions.toml) when the first Python tool needs it, before the tool's time starts, or on **Set up now** on the PC's page ("Tools on this PC": Ready, Not set up yet, Setting up…, Not working with Try again). Checked against the pin before it is unpacked into `tool-programs/`, through the agent programs' download path, now `packaged/pinnedDownloads.ts`. A mismatch fails the tool's environment and shows on the page. | Pinned for Windows x64 and macOS Apple Silicon, the released systems; elsewhere the person's own uv. GTA's environment still uses the configured uv. Superseded on 17 Nov: the pinned uv is the only one, for GTA too, and the PC's own is never used (connector.md, "Environments"). |
| First-party wheels in the release (28 Oct; design pass D-14) | The packaged connector carries the reviewed wheels of this repository's tool packages (`dmw-text-corpus`, `dmw-annual-reports`): `scripts/tool_wheels.py --release`, run by `package-sea.mjs`, builds each from the checkout and refuses one whose sha256 isn't the reviewed digest in `scripts/tool_wheels.toml` (uv's builds are reproducible for the pinned uv). At run time each is pinned to the digest of the carried bytes (`bundledFiles.carriedWheels`), so a wheel changed on disk fails uv's hash check; the first-party names still never resolve from an index. | `embedding` comes from a private Git repository and stays a `just tool-wheels` wheel in `find_links`. |

Not built yet: a Linux package; the server report carrying executable
identity and compatibility (a protocol change); the hourly candidate check and fleet canary
(a later package, provider-updates report §5 items 2, 3, 5); signing for Windows (DFN/GÉANT).
