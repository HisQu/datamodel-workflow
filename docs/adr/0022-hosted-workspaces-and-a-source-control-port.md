# ADR-0022: Sources and workspaces live on DMW's own Git host, behind a source-control port DMW owns

- Status: proposed, awaiting Johannes
- Date: 2026-10-20
- Deciders: Johannes
- Requirements: FR-VERSION-2, FR-VERSION-8, FR-CORPUS-1, C-1, C-2, C-3, NFR-4, NFR-15;
  [Q-114](../open-questions.md#q-114--how-a-new-upstream-source-version-is-detected-and-pulled)
  (decided 2026-10-20), Q-5 (open). Builds on [ADR-0003](0003-built-in-versioning-and-collaboration.md)
  and [ADR-0015](0015-tools-run-on-the-hosts-connector.md). Plan:
  [MVP 3 M3-10, M3-11, M3-1](../mvp3/build-plan.md#lane-s--sources-and-workspaces).

## Context

Johannes on Q-114 ([verbatim](../sources/johannes-intent-2026-10-20.md#mvp-3-decisions-q-113-to-q-121-same-day-verbatim)):
"we can't rely on manual pulling. People need to be connected through the app to their
workspace and have it set up to be able to update on demand or by default automatically on
update, that's why we host our own git instance instead of using github that will rate
limit us. But we might later switch to a new source control built on nrese … That's why we
need to make this also a component that can be swapped out later and define clear
ownership boundaries -> users that connect from new PCs will then have their work saved in
their workspace in our cloud".

What exists:

- ADR-0003: one bare Git repository per project's content and per corpus on the server,
  written by DMW through pygit2 behind the `VersionStore` port; reviews, issues and
  comments in DMW; an external Git host only as an optional mirror. Embedding Forgejo or
  Gitea was rejected then, for its second user and permission system and its second UI.
- ADR-0015: item tools run on the host's connector, never on the server; the server never
  calls a PC, the connector holds one outward WebSocket (ADR-0011).
- The connector's workspaces are local folders configured by path; the server knows their
  names only. Losing the PC loses them.
- FR-VERSION-8 (must): repositories locally and on the server, mirrored to an external
  host, pushes there returning as proposals.
- Today an upstream source (RG_data on GitHub) reaches DMW only when a person updates a
  clone and runs the converter.

So three things are new: DMW serves repositories over the network; a user's workspace has a
home on the server; and a source's movement is an event DMW sees. Johannes wants the
component swappable, so its boundary is the decision, not only the product.

## The boundary (same in every option)

| Owner | Owns | Interface |
|---|---|---|
| Module B (content) | Every repository: project content, corpus, **source**, **workspace** (new kinds of collection, D-1 layout). B is the only writer of refs | `VersionStore` (as built); **`RepositoryHost`** (new) |
| Module A (accounts) | Who may read or push which repository; device and personal tokens | `can(user, read_repository \| push_repository, collection)` |
| Module C (threads, processes) | What happens when a ref moves: starting "Update the source", telling connectors | subscribes to `ref_updated` |
| Connector | Working copies on the PC: clone, mount sources read-only, autosave, fast-forward | **`WorkspaceSync`** port with one Git adapter; nothing else in the connector touches Git |

`RepositoryHost` operations, which any replacement must provide:

1. **Lifecycle:** create, archive and list repositories by kind and owner.
2. **Serving:** authenticated fetch and push for connectors and Git clients, with
   authorization asked of module A per request, and push policy per kind: a workspace owner
   pushes any branch; a source's maintainers push `main` (when DMW is primary); project
   content and corpora never take a push to `main`, and a pushed branch becomes a proposal
   (ADR-0003).
3. **Events:** `ref_updated(repository, ref, old, new, actor, at)`, delivered at least once
   and in order per ref.
4. **Mirrors:** `mirror_in(remote, refs, interval | webhook)` for sources;
   `mirror_out(remote, refs)` for FR-VERSION-8 (defined now, built later).
5. **Stable identity:** every `VersionRef` and `CollectionVersionRef` DMW ever recorded
   resolves to the same bytes forever (content invariants 1 and 4). DMW's references
   contain Git object IDs, so a replacement either imports history with those IDs as
   aliases or keeps the Git repositories readable as an archive.

What lives where:

| | Server | PC |
|---|---|---|
| Source repository | yes, the copy every PC fetches from | read-only checkout at the pinned commit |
| Workspace repository (per user and project, Q-123) | yes: "your work in our cloud" | working copy, autosaved |
| Workspace record: mounted sources, update policy (`automatic` default, `on_demand`) | yes | `[workspaces]` entries written from it |
| Caches, derived data, tool environments, keys | manifests only (ADR-0018) | as today, never synced |

A new PC pairs (ADR-0009), lists the user's workspaces and clones them. A source update
arrives as a mirror fetch or a push; the host emits `ref_updated`; the server sends
`workspace.source_moved` over the WebSocket; an `automatic` connector fetches from DMW and
moves the checkout between turns. Tools still run on the PC (ADR-0015).

## Options

1. **Forgejo (or Gitea) embedded as DMW's Git host, behind the port.**
   - Brings smart HTTP and SSH, pull and push mirrors on a schedule, webhooks, LFS and a
     web UI, maintained by others. Go, no Java. Gitea's documentation gives 1 GB of RAM and
     two cores as typically enough for small teams; third-party measurements put an idle
     Forgejo at about 180 to 320 MB (secondary sources, not measured by DMW). SQLite
     suffices at this size.
   - Costs: a second service to upgrade, back up and secure. A second user and permission
     model: every DMW user, project role and token must be provisioned into Forgejo, or
     Forgejo trusts DMW by reverse-proxy header or OIDC, which DMW does not provide yet
     (R4). Two writers for one repository: either DMW keeps its own repositories and
     Forgejo holds copies (synchronised both ways, with lag), or DMW writes Forgejo's
     repositories behind its back (bypassing its hooks and caches), or every DMW write goes
     through Forgejo's API (slow, and DMW's atomic multi-ref compare-and-swap is gone). Its
     UI, issues and pull requests duplicate DMW's and must be hidden. This is ADR-0003's
     rejected option 2 returning.
   - NRESE future: swapping means removing a whole service with its users and data; the
     port has to have been kept narrow by discipline, since Forgejo's API invites use beyond
     it.
2. **DMW serves its own pygit2 repositories over smart HTTP, behind the port; an external
   host only as a mirror** (recommended).
   - The protocol is Git's own `git http-backend` (C, part of Git, protocol v2), run per
     request behind a DMW route that authenticates and authorizes first. Pushes land in a
     quarantine namespace and module B moves refs itself, so B stays the only writer and
     its reference transactions and checks apply. Pull mirrors use pygit2's fetch on a
     schedule or webhook. Forgejo, GitHub or GitLab stay optional mirrors (ADR-0003).
   - Costs: no new long-running service; each fetch or push runs one short `git` process
     (a few MB, not measured yet), and the server's image needs the Git binary. DMW takes
     on what a Git host does for free: request and pack size limits, rate limits per token,
     repacking and garbage collection as scheduled jobs, backups of the repository folder,
     and no SSH (HTTPS only). No web UI for repositories: DMW's own views are the UI.
   - NRESE future: DMW owns the whole surface (port, protocol route, events), so a
     NRESE-based source control implements `VersionStore` and `RepositoryHost` on the
     server. The connector keeps working if NRESE serves a Git-compatible fetch and push;
     otherwise the connector gets a second `WorkspaceSync` adapter, and nothing else in the
     connector changes.
3. **A DMW sync protocol without Git on the wire** (content-addressed manifests and blobs,
   like the source-input cache the engine lane is building).
   - Swaps most easily, and the connector needs no Git client. But Johannes asked for "our
     own git instance"; users' own Git tools (editors, `git log`) could not clone a
     workspace, and DMW would reinvent fetch, push and conflict handling. Kept for tool
     inputs (source scopes), not for workspaces.

Rejected outright: GitHub as the host for sources and workspaces (rate limits, Johannes;
and ADR-0003's reasons).

## Decision (proposed)

Option 2. It keeps ADR-0003's accepted shape (DMW is the only place reviews happen, one
user system, one writer), adds no long-running service or memory to the server (C-2,
"no Java, low RAM"), and puts the whole replaceable surface behind ports DMW defines. Forgejo
remains the mirror ADR-0003 already allows, for publication and for people who want a Git
web UI.

## Consequences

- Architecture §2 and §4.1 change on acceptance: the Git repositories container also
  serves sources and workspaces over HTTPS; the mirror arrow stays optional.
- Requirements: a new row is proposed for Johannes, not added here: "A user's workspace is
  saved on the server and restored on any paired PC; sources a workspace mounts update
  automatically by default, or on demand" (from his Q-114 statement).
- Module B gains collection kinds `source` and `workspace`, the `RepositoryHost` port, a
  Git route, mirrors and scheduled repacking; module A gains two permissions and personal
  tokens; the connector gains `WorkspaceSync` and two protocol messages.
- Workspaces put users' own files on the server: they need an owner-only default, deletion
  with the account, and a place in the server's backup and in the privacy rules (Q-123).
- The server now pulls from public remotes (the mirror), its first outbound Git traffic;
  credentials for private remotes stay out of MVP 3.
- Where the host runs for MVP 3 is Q-125; whether DMW becomes a source's primary is Q-122.
- To measure before or during M3-10: memory and time of `git http-backend` per fetch of
  RG_data (about 72,000 files), and repository size after repacking.
