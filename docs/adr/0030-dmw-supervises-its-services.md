# ADR-0030: DMW supervises its own services through one small supervisor that alone drives the container engine

- Status: Proposed (nothing is built; the `ResearchSpaceRuntime` port of package fe-release
  becomes its first client)
- Date: 2026-10-26
- Decider: Johannes
- Requirements: NFR-5, NFR-6, NFR-10, NFR-12, NFR-15, C-2, UC-9
  ([requirements](../requirements.md)); decisions F5 and F9
  ([decisions-frontend](../decisions-frontend.md#f9--dmw-runs-and-supervises-its-own-services)).
- Sources: F9, 26 Oct: “i woudl like it to just keep running and DMW handle all the interims
  of restarted components, no manual console input after that unless we power down the whole
  DMW itself. DMW shoudl also seemeless udpate for anything is just frontend or easy to
  repalce backend parts” ([Intent26]). F5: one ResearchSpace, “not more than one!”
  ([Intent26]). On containers, 21 Oct, said about running tools but meant as a general bar:
  “If we need containers then do that … check waht solutiosn are the msot lightweight … give
  me a research tasks for it … industry standard enough and also swapable enough later”
  ([Intent21]).
- Would amend: [architecture §6](../architecture.md#6-deployment-view) (deployment view) and
  §4.1 (one more program, the supervisor). Works with ADR-0011 (connectors reconnect
  safely), ADR-0014 (the exporter), ADR-0024 (Hydra) and ADR-0027 (savepoints).

## Context

### How DMW starts today

| Part | Started by | Kept running by | Changed or updated by |
|---|---|---|---|
| Server, web app, MongoDB (Path A) | `just db-start`, `just server`, `just web` in three terminals (`justfile:69-80`) | nobody; Ctrl+C stops them | the developer restarts by hand |
| Server, web app, MongoDB (Path B) | `just up`: `docker compose up --build --detach --wait` (`justfile:85`, `compose.yaml`) | nobody: no service has a restart policy | `just down`, `just up` |
| ResearchSpace, QLever, rs-gateway, Hydra, Hydra's Postgres | `just rs-up` (`justfile:186-191`): generate configuration, prepare identity, start Hydra, register the OIDC client, start the rest | nobody: no restart policy; only Postgres has a health check (`compose.researchspace.yml:76`) | after an export: `generate.py`, then `just rs-restart`; 12.45 s to HTTP-ready (`docs/demo/mvp3/README.md:63-75`) |
| Connector | `just connector-run` on each user's PC | the user | the user |

- **Memory.** The ResearchSpace stack's limits add up to about 4.6 GB: ResearchSpace (Java,
  2 GB limit, `-Xmx1g`), QLever (2 GB), Hydra and Postgres (256 MB each), the gateway
  (64 MB). The supervision layer must add tens of megabytes, not gigabytes.
- **The exchange stack** (`compose.exchange.yml`) holds disposable acceptance targets for
  `just gate`, marked “never attach production data here”. It is not part of an
  installation. An installation's export target is ResearchSpace's QLever (F2, F5).
- **Supervision code exists in pieces.** The demo's `demo.ps1`
  (`.local/wt/demo-rehearsal/scripts/demo/`) has a lifecycle lock, a registry of process IDs
  with creation times, readiness checks of ports, HTTP and connectors, and hidden background
  processes. It is machine-specific and demo-only, but it shows the shape. The server already
  supervises its own children (GTA in `threads/server_keys/gta_client.py`, the Git CGI
  backend). The QLever wrapper “stops only its own QLever child process, has no Docker
  socket” (`docs/mvp3/build-plan.md:234`).
- **The server assumes it is the only instance.** At start-up it marks running exports as
  `export_interrupted` (`docs/components/knowledge-data.md:269`). Two server versions cannot
  overlap today.
- **The pending `ResearchSpaceRuntime` port** (`apply_configuration`, `status`; package
  fe-release) gets a first adapter that does what `just rs-restart` does. That means the
  server runs `docker compose` itself.

### Forces

- **F9:** after one start, no console until DMW as a whole shuts down. Crashed parts come
  back by themselves. Frontend and replaceable backend parts update without interruption.
- **Windows and Linux.** Johannes's PCs and Khaleesi run Windows with Docker Desktop; the v1
  server and the fleet run Linux. QLever, Hydra and the ResearchSpace fork ship as Linux
  container images, so Windows needs a Linux VM (WSL 2) whatever supervises them.
- **Security.** Access to the Docker socket, or membership of the `docker` group, is
  root-equivalent on the host: whoever can create a container can mount the host's disk into
  it. A process that faces the internet must not hold it.
- **NFR-12, NFR-15:** swappable parts, few components. **C-2, NFR-10:** little memory.

## Options

Each option is judged by memory it adds, Windows plus Linux, industry standing,
swappability, security, and how updates without interruption would work. Memory figures are
orders of magnitude, to be measured in slice 1; research task R7 asks for published figures.

1. **O1 · Compose, driven by a small DMW supervisor.** The Compose files stay the one
   description of the stack. A separate small program starts it in order, watches health,
   restarts parts, applies ResearchSpace's configuration and swaps versions. The server asks
   it through a narrow, typed interface.
   *Pros:* tens of MB; the same on Windows and Linux; Compose is the common standard for a
   single host, and Podman runs the same files; only the supervisor holds engine access.
   *Cons:* one more program to write and test; blue/green has to be built, Compose has none.
2. **O2 · OS services: systemd on Linux, Windows services.** One unit per service, or one
   unit for the whole stack.
   *Pros:* adds nothing on Linux; the standard way to start things at boot.
   *Cons:* two different systems to maintain. Windows services need a wrapper (WinSW,
   shawl), and Docker Desktop is a per-user application that starts at sign-in, so a Windows
   service cannot rely on it before anyone signs in. No health-gated order, no blue/green,
   no ResearchSpace configuration step. Good as the outer “start DMW at boot” layer on Linux,
   not as the supervisor.
3. **O3 · A process supervisor: s6, supervisord, process-compose, or one in Rust.**
   s6 is tiny and Unix-only. supervisord is Python and Unix-only. process-compose (Go) runs
   on Windows and Linux with a Compose-like file, health probes and a REST API. A Rust one
   would match the fleet's tools.
   *Pros:* small; restart policies and probes come built in.
   *Cons:* they supervise processes, not containers. The ResearchSpace stack is containers
   on both platforms, so the supervisor would only see `docker compose` as one process and
   none of the services in it. Updates and the configuration step still need DMW code.
4. **O4 · Kubernetes on one node (k3s, k0s, MicroK8s).**
   *Pros:* the strongest standard for restarts, health, rolling updates with rollback, and
   access control (RBAC) instead of a raw socket.
   *Cons:* the k3s documentation asks for about 2 GB of memory for a server node; on
   Windows it runs only inside a VM (for example Rancher Desktop); manifests, an ingress and
   a registry replace two short Compose files. Out of proportion for one ResearchSpace (F5)
   and against NFR-15.
5. **O5 · Docker Swarm on one node** (`docker stack deploy`).
   *Pros:* built into Docker Engine, so it adds nothing; restarts a service whose health
   check fails; rolling updates with `order: start-first` and automatic rollback; secrets as
   files; works on Docker Desktop.
   *Cons:* ignores `build`, `container_name` and `depends_on` conditions, so the bootstrap
   order (Hydra, client registration, then ResearchSpace) still needs a coordinator; its
   momentum is low next to Compose and Kubernetes. A serious candidate for the engine
   underneath O1; R7 asks.
6. **O6 · Podman with Quadlet and `podman auto-update`.**
   *Pros:* no daemon; rootless by default, so engine access is not root; Quadlet turns
   container files into systemd units; auto-update rolls back when the new container fails
   its check. Runs Compose files through `podman compose`.
   *Cons:* Quadlet is Linux-only; on Windows Podman runs in a WSL VM without it. A good
   Linux server engine later, not one design for both platforms now.
7. **O7 · Compose alone, with restart policies and a helper container** (autoheal,
   Watchtower).
   *Pros:* almost no code.
   *Cons:* Docker restarts crashed containers but not unhealthy ones outside Swarm; the
   helpers need the Docker socket mounted; Watchtower follows moving tags, which DMW's
   digest pins rule out. No configuration step, no ordered bootstrap, no blue/green.
8. **O8 · The DMW server drives Docker itself.** This is what the first
   `ResearchSpaceRuntime` adapter does.
   *Pros:* simplest; no new program.
   *Cons:* the internet-facing server gets root-equivalent access, and in Path B the socket
   would be mounted into its container. Any server flaw becomes a host takeover. Rejected for
   installations.

| | Memory added | Windows + Linux | Standing | Swappable | Engine access | Updates without interruption |
|---|---|---|---|---|---|---|
| O1 Compose + supervisor | tens of MB | same design | Compose: standard for one host | engine behind an adapter | supervisor only | built by DMW |
| O2 OS services | none (Linux) | two systems | standard for boot | low | the service manager | none |
| O3 process supervisor | 1–50 MB | process-compose only | niche | medium | supervisor | built by DMW |
| O4 k3s | about 2 GB | VM on Windows | standard for clusters | high | RBAC | built in |
| O5 Swarm | none | yes | declining | medium | deployer | built in, partly |
| O6 Podman Quadlet | none | Linux only | rising on Linux | high | rootless | built in, Linux |
| O7 Compose alone | none | yes | standard | high | helper containers | none |
| O8 server drives Docker | none | yes | anti-pattern | low | the server | built by DMW |

## Decision (proposed)

**O1.** Compose stays the description, the engine keeps containers alive, and one small
supervisor does the rest. The engine sits behind an adapter inside the supervisor, so Swarm
(O5), Podman (O6) or Kubernetes (O4) can replace Compose later without touching the server.

```mermaid
flowchart LR
  START["start DMW: systemd unit (Linux)<br/>or just dmw-up (Windows)"] --> SUP[dmw-supervisor]
  SUP -- "compose CLI, fixed arguments" --> ENG[(container engine)]
  ENG --> WEB[web, the edge] & SRV[server] & DB[MongoDB]
  ENG --> RSG[rs-gateway] & RS[ResearchSpace] & QL[QLever] & HY[Hydra + Postgres]
  SRV -- "typed commands + token<br/>(ResearchSpaceRuntime, status)" --> SUP
  ADM[administrator in the browser] --> WEB --> SRV
```

### 1. What each layer does

- **The engine** restarts any crashed container: every long-running service gets
  `restart: unless-stopped` and a health check. This needs no DMW code.
- **The supervisor** is the only program with engine access. It:
  - starts the installation in order, each step gated on health, and runs `rs-up`'s steps
    (configuration, identity, client registration) idempotently;
  - restarts a service whose health check stays failing, with back-off, and stops retrying
    after a crash loop, reporting it instead of looping;
  - applies ResearchSpace configuration on the server's request;
  - stages, switches and rolls back versions (section 3);
  - reports the state of every service;
  - shuts the whole installation down in order.
- **The server** never holds engine access. Its `ResearchSpaceRuntime` adapter, and a status
  read for the administrator's page, call the supervisor.

### 2. Each service's state is an explicit state machine

```mermaid
stateDiagram-v2
  [*] --> stopped
  stopped --> starting: start
  starting --> healthy: check passes
  starting --> failed: check times out
  healthy --> unhealthy: check fails
  unhealthy --> healthy: check passes again
  unhealthy --> restarting: still failing after grace period
  restarting --> starting
  restarting --> failed: crash loop (N restarts in window)
  healthy --> switching: new version staged and healthy
  switching --> healthy: traffic moved, old drained
  switching --> rolling_back: new version fails
  rolling_back --> healthy: back on n−1
  failed --> starting: administrator retries
  healthy --> stopped: stop
```

### 3. Updates without interruption, by kind of part

The fleet's rule applies (Johannes, 25 Oct, “Live updates” in the fleet notes
`lords-command-private/project/owl-rs/memory/claude-harness/machines-and-agents.md`): stage the new version, switch at a
safe point, keep the previous one for rollback, n/n−1 compatibility, and a full restart only
for a change that truly cannot avoid one, announced as a coordinated restart.

| Kind | Parts | How it updates | Interruption |
|---|---|---|---|
| Frontend | the web app's files | Versioned, content-hashed bundles side by side; the supervisor stages n, checks it, switches an atomic pointer and reloads nginx gracefully. n−1 stays, so open tabs still load their chunks. The app learns of n and offers a reload at a safe moment, never in the middle of an edit. | none |
| Replaceable, behind an edge | Hydra once it sits behind the web edge; later NRESE or another store behind a stable address | Blue/green: start n beside n−1, wait for health, move the upstream, drain, stop n−1, keep its image. | none |
| Edges | web (nginx), rs-gateway, Hydra while its public port is published directly | Graceful reload where the program has one (nginx); otherwise a restart of about a second. Browsers retry. | about a second |
| ResearchSpace | configuration after an export; a new fork image | Restart behind the gateway, which shows “ResearchSpace is reloading” for about 15 s; or blue/green with a second JVM (Q-SV-2). | about 15 s, or none |
| DMW server | the server image | MVP: coordinated restart with drain. The server stops taking new turns, reaches its safe boundary, restarts; connectors reconnect (ADR-0011) and browsers show “reconnecting”. Overlap of n and n−1 needs a single-writer handover first (slice 7). | seconds, announced |
| Stores | MongoDB, Postgres, QLever data | Never automatic. Coordinated restart with a savepoint first (ADR-0027). | announced |

**n/n−1 rules.** Every release works with the previous release of its neighbours: API
changes are additive for one release; stored data changes expand first and contract one
release later; configuration readers accept n−1 files. Rollback is the switch back to n−1.

**Where versions come from.** A DMW release names every image by digest (the Compose files
already pin digests; `scripts/refresh_image_digests.py` refreshes them). The supervisor
accepts only the manifest of the installed release; a signature check follows later. The
server may ask to apply a staged update but can never name an image, a mount or a command.

### 4. Security

- The server gets no socket, no `docker` group, no engine TCP port, in any path.
- The supervisor's interface is a short list of typed commands: `status`,
  `apply_researchspace_configuration` (a bundle the supervisor checks by digest),
  `restart` (only services in its allowlist), `stage_update`, `switch`, `roll_back`,
  `shutdown`. No free-form arguments reach the engine; the compose CLI is called with fixed
  argument lists, never through a shell.
- The channel listens only where the server can reach it (loopback in Path A, the Docker
  host gateway in Path B) and needs a token the supervisor writes at start, mounted read-only
  into the server, as the gateway's `service-token` already is.
- On Linux servers, rootless Docker or rootless Podman is the recommended engine, so even the
  supervisor's access is not root.
- No helper container (autoheal, Watchtower, Traefik's Docker provider) gets the socket.
- **Stepping stone.** The first `ResearchSpaceRuntime` adapter (the server runs
  `docker compose restart`) is allowed only on a developer PC, named so in configuration, and
  refused in an installation's configuration. Slice 3 replaces it.

### 5. Starting and stopping DMW

- **Linux server:** one systemd unit runs the supervisor, enabled at boot. `systemctl stop
  dmw` is “power down the whole DMW”.
- **Windows PC:** `just dmw-up` starts the supervisor in the background, with a lock and a
  registry of process ID and creation time, as `demo.ps1` does; `just dmw-down` shuts down.
  Autostart at sign-in is Q-SV-5.
- **Path A** stays the developer path: the supervisor runs the containers, and developers
  run the server and web dev server themselves (Q-SV-6).

## Consequences

- **Easier:** no console after start; crashed parts come back; exports switch ResearchSpace
  without a person; the demo's lifecycle script and `rs-up` become one tested program;
  engine access is held in one small place.
- **Harder:** one more program (NFR-15), with its own tests and release; every release must
  keep n−1 compatibility, which needs a check in the gate; blue/green is DMW's code, not the
  engine's.
- **Follow-ups:** architecture §4.1 and §6 gain the supervisor; F5's settings page shows
  ResearchSpace's state from `status`; the README's Path B gains `just dmw-up`.

## Build slices

Estimates are days of agent work including tests and review.

| Slice | Content | Depends on | Days |
|---|---|---|---|
| 0 | `ResearchSpaceRuntime` port with the developer-only direct adapter (package fe-release, in flight) | — | — |
| 1 | One installation Compose project (core plus a `researchspace` profile); `restart: unless-stopped` and a health check on every long-running service; measure idle memory of each layer | — | 1.5–2 |
| 2 | Supervisor core: ordered start with health gates, `rs-up`'s steps made idempotent, health watch, restart with back-off and crash-loop stop, status, ordered shutdown; lock and registry; `just dmw-up`, `just dmw-down`; systemd unit | 1, Q-SV-4 | 3–4 |
| 3 | Typed command channel with token; the server's supervisor adapter for `ResearchSpaceRuntime` and status; the direct adapter refused in installations | 2 | 2–3 |
| 4 | Frontend without interruption: versioned bundles, n−1 kept, atomic switch, graceful reload, the app's reload offer | 2 | 2–3 |
| 5 | Blue/green for parts behind an edge; ResearchSpace reload page or blue/green | 3, Q-SV-2 | 3–4 |
| 6 | Server coordinated restart with drain; n/n−1 check in the gate (the n−1 web app against the n API, expand-and-contract rule for stored data); release manifest of digests | 3, Q-SV-3 | 3–5 |
| 7 | Later: server overlap through a single-writer handover; signed manifests; rootless install guide | 6 | not estimated |

Slices 1 to 6: about 15 to 21 days. Slice 1 holds under every option and can start now.

## Open questions for Johannes

IDs are local to this ADR until filed in [open-questions](../open-questions.md).

- **Q-SV-1 · Who starts an update?** The administrator presses “update” on DMW's
  administration page (recommended), or DMW updates by itself when a release appears.
- **Q-SV-2 · ResearchSpace after an export.** A reload page for about 15 s, no extra memory
  (recommended); or blue/green with a second ResearchSpace for a moment, about 1–2 GB more
  memory during the switch, no interruption.
- **Q-SV-3 · Server updates in the MVP.** A short, announced restart in which no work is lost
  (recommended); full overlap later as slice 7.
- **Q-SV-4 · The supervisor's language.** Python, the server's toolchain, tens of MB
  (recommended for now, behind its interface); or Rust, a few MB like the fleet's tools, with
  a new toolchain in the gate.
- **Q-SV-5 · Windows.** Docker Desktop as the engine on Windows PCs (its licence terms for
  HisQu's use need his check), and whether DMW starts by one command or at sign-in.
- **Q-SV-6 · Scope.** The promise covers installations (Path B and a server); Path A stays a
  developer path (recommended).
- **Q-SV-7 · Research first?** Run R7 and R8 before slice 2 (recommended), while slice 1 and
  the port go ahead; or accept O1 without them.

## Appendix: research tasks

Two tasks, where the state of the art is not settled: whether Compose plus a custom
supervisor, Swarm, or Podman Quadlet is today's practice for small single-host stacks, and
how to let an application control its own containers safely. Numbers R7 and R8 are
provisional; when he runs them they are filed under `docs/research/tasks/` as the
research-task skill describes. Results feed this ADR's decision and slices 2, 3 and 5.

### R7 · Supervising and updating a small self-hosted multi-container application

```text
Research task: How do current self-hosted applications that run as a handful of containers on a single machine keep their services running, restart failed parts, and update parts without interrupting users, on both Linux servers and Windows desktops?

Background (neutral): A web application is installed by small organisations on one Linux server or on one Windows PC. It consists of about eight containers: a web front end, an application server, two databases, a Java web application, an identity provider and two small proxies. After one start, an operator should not need a console until the whole application is shut down. Memory is limited, and the operator wants tools that are widely used and replaceable later.

Questions:
1. Which approaches are in current use for this scale: Docker Compose with restart policies, Compose plus a custom supervisor or orchestrator process, Docker Swarm on one node, Podman with Quadlet and auto-update, single-node Kubernetes (k3s, k0s, MicroK8s), process supervisors (systemd, s6, supervisord, process-compose), and others of comparable weight? Name representative open-source products that use each.
2. For each, what are the idle memory and CPU overheads of the supervision layer itself, with the measurement conditions and sources?
3. Which of them work the same on Windows desktops and Linux servers? How do they behave on Windows where containers need a Linux VM (WSL 2), including starting before a user signs in?
4. How does each handle unhealthy (not crashed) containers, start order with health gates, one-shot initialisation jobs, and crash loops?
5. How do they update parts without interruption: blue/green, rolling updates with start-first, graceful proxy reloads, keeping the previous version for rollback, and keeping version n and n−1 compatible? Which reverse proxies or tools (for example kamal-proxy, Traefik, Caddy, nginx) are used for switching on one host, and what do they need access to?
6. How do single-page web applications deploy new front-end versions without breaking open browser tabs (asset retention, version detection, reload prompts)?
7. What is the maintenance outlook of each option (activity, governance, licence terms for organisational use, including Docker Desktop's subscription terms)?

Method and output:
- Write the whole report in English.
- Use primary sources (official documentation, specifications, repositories, release notes, peer-reviewed papers). Mark secondary sources as such.
- For every source give: authors or organisation, title, venue or site, date, DOI or URL, access date. Number sources [S1]/[P1], ….
- Attach a source number to every factual claim and say what kind of evidence it is.
- Report contradicting evidence, null results and unknowns explicitly. Do not fill gaps with assumptions.
- Deliver: a comparison table (rows: options; columns: memory overhead, Windows, Linux, unhealthy-restart, ordered start, update without interruption, rollback, standing, licence), a short narrative per question, open problems, and the full bibliography, also as BibTeX.
```

### R8 · Letting an application control its own containers safely

```text
Research task: What are the risks and the established mitigations when an application, or a component of it, needs to start, restart and update the containers it consists of on a single host?

Background (neutral): Some self-hosted applications include a component that manages their own containers, for example to restart a service or to switch to a new version. Access to a container engine's control interface is often described as equivalent to administrator access on the host. The application's server faces the internet; the managing component does not have to.

Questions:
1. What exactly can a client with access to the Docker Engine API, the Podman API or the containerd API do on the host, and which documented incidents or vulnerabilities involved exposed or mounted engine sockets?
2. Which mitigations are in use, and what does each actually prevent: API filtering proxies (for example docker-socket-proxy), authorisation plugins, rootless engines, user-namespace remapping, a separate privileged helper with a narrow command interface, Kubernetes RBAC and service accounts, Podman with systemd? What bypasses are known for each?
3. How do established products that manage their own containers (for example Portainer, Watchtower, Traefik, Coolify, CapRover, Dokku, Kamal, Home Assistant Supervisor, GitLab Runner) obtain and limit this access?
4. What do official hardening guides (CIS Docker Benchmark, OWASP Docker Security Cheat Sheet, NIST SP 800-190, engine vendors' documentation) recommend for this case?
5. How should the channel between an internet-facing server and a privileged local helper be secured on Linux and on Windows (Unix sockets with file permissions, named pipes with ACLs, loopback HTTP with tokens), and what are the known pitfalls?
6. How should such a helper verify what it deploys (image digests, signatures, manifests), and how do the products above do it?

Method and output:
- Write the whole report in English.
- Use primary sources (official documentation, specifications, repositories, security advisories, peer-reviewed papers). Mark secondary sources as such.
- For every source give: authors or organisation, title, venue or site, date, DOI or URL, access date. Number sources [S1]/[P1], ….
- Attach a source number to every factual claim and say what kind of evidence it is.
- Report contradicting evidence, null results and unknowns explicitly. Do not fill gaps with assumptions.
- Deliver: a table of mitigations (rows) against threats prevented, bypasses known, platform support and adoption; a short narrative per question; open problems; and the full bibliography, also as BibTeX.
```

[Intent21]: ../sources/johannes-intent-2026-10-21.md
[Intent26]: ../sources/johannes-intent-2026-10-26-frontend.md#answers-on-names-researchspace-the-workspace-write-back-permissions-and-the-backup-f1-to-f10
