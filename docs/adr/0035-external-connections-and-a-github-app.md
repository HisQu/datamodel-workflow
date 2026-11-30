# ADR-0035: External connections behind a provider port, GitHub App first

- Status: Proposed. Built provisionally, awaiting acceptance.
- Date: 2026-10-27
- Decider: Johannes
- Requirements: FR-VERSION-8, FR-ACCESS-1, NFR-6; SC-23, SC-25 to SC-27; content.md D-18 ("Later, not now": credentials for outside Git hosts).
- Informed by: Johannes's request of 27 Oct, point 5 ([verbatim](../sources/johannes-intent-2026-10-26.md)):
  "I would like github auth connection … we ll probably need more oAuths later of other
  providers as well for integration. Is there a free solution? Else just build that modular
  so it can be exchanged"; the research report `.local/ux-review/oauth-integrations/report.md`
  (27 Oct, R-01); [ADR-0023](0023-server-side-api-key-routes.md) for the vault;
  [ADR-0024](0024-identity-for-companion-apps.md), which keeps Hydra for signing in to
  companion apps.

## Context

Cloud imports (content.md D-18) mirror public `https://` repositories only. RG_data and
Ontology-Development are private on GitHub. Johannes wants a GitHub connection, more
providers later, and a free solution, or else a modular one that can be exchanged.

The report finds a free path: a GitHub App with read-only Contents on selected
repositories, Authlib (BSD-3-Clause) for the OAuth mechanics, and DMW's existing
AES-256-GCM vault. No identity broker is needed. Dex, Kratos, Keycloak and Nango solve
neighbouring problems (sign-in, or hosted token management) and would add a service.
v1 used a GitHub App with one fixed installation and python-jose
(`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/runtime/github_auth.py`).
It backdated the JWT's `iat` by 60 s and renewed the installation token 60 s before
expiry. v2 keeps that timing; the rest of the design differs.

## Decision

**D1 · One port, exchangeable adapters.** Module A owns external connections. Its
`ExternalProvider` port (`accounts/external_connections/provider_port.py`) has the
operations every provider needs: begin and complete an authorization, refresh, revoke,
inspect a repository, and give repository access. An adapter states what it supports
(`ProviderCapabilities`); an unsupported refresh or revoke is reported, never pretended.
GitHub is the first adapter (`accounts/external_connections/github/`). A broker such as
Nango could later be another adapter; DMW keeps the permissions, consent and records.

**D2 · Kept apart from DMW's own accounts and from Hydra.** An external connection is not
a login, a session or a scoped token. DMW's sessions and Git tokens stay hashed. Hydra keeps
its one job of signing people in to companion apps (ADR-0024).

**D3 · Who owns a connection: the person (built); the project (a seam).** A connection
belongs to the DMW account that made it, one per person and provider. It is never
inherited by anyone else. A source uses it only through a **binding**: this project's
source may read this one upstream repository through this connection. The binding names
the consenting person and the time. Whether a project may own a continuing grant (H-01 of
the report: who may approve, which audience, what happens when its maker leaves) is
Johannes's decision. `ConnectionOwnerKind.PROJECT` exists, and every path refuses it with
"project grants await a decision (ADR-0035 D3)".

**D4 · GitHub: an App, not an OAuth App.** The installation's GitHub App asks for
Repository Contents: read-only (Metadata: read comes with it) and is installed on selected
repositories. Three credentials, each with its own lifetime:

- the **App JWT**, RS256, signed with the App's private key by joserfc (Authlib's own
  JOSE library), valid 9 minutes, `iat` 60 s in the past;
- the person's **user token** from the authorization code flow with PKCE (S256) and a
  one-time `state`: 8 hours, its refresh token 6 months, both rotated on refresh;
- the **installation token**, minted per fetch for exactly one repository ID with
  `contents: read`, valid 1 hour, kept in memory only, renewed 5 minutes before expiry.

**D5 · Each fetch is authorized again.** Before a mirror fetch, module B asks A for a
lease on the source's binding. A checks that the binding and the connection are active,
that the person's account is active and may still manage curators in the project, that the
remote is the bound repository, and, with the person's user token (refreshed when due),
that the person can still read it. Only then does the adapter mint the installation token.
The fetch lands in a **quarantine**: a repository inside the source's folder that borrows
the source's objects (Git alternates), so it stays incremental while nothing new enters the
source's object store. B then asks A once more, and A holds the grant (one lock per
connection, which a revocation also takes) while B admits the quarantined objects and
publishes. If the grant, or the connecting person's eligibility, is gone, the quarantine is
deleted: DMW's Git host allows any object ID in a want, so unadmitted objects must never
reach the source.

**D6 · Tokens never leave the trusted server path.** The remote URL stays credential-free.
The token reaches libgit2 only through the credentials callback, as user `x-access-token`,
and only for the bound HTTPS URL. No token appears in `dmw-host.json`, logs, error details,
browser responses, agent instructions or connector messages. Threads' secret patterns
already refuse GitHub tokens in a Thread's log.

**D7 · Secrets at rest: the server's one vault.** The vault moves from Threads' server keys
to the kernel (`dmw.kernel.secret_vault`), with its setting `[vault]
key_encryption_key_file` (was `[threads.server_keys]`). User and refresh tokens and the PKCE
verifier are sealed with associated data that binds each to its connection and kind. The
App's private key and client secret are read from files named in the configuration (a
Docker secret or a 0600 file), never from the configuration itself.

**D8 · States are explicit.** A connection is `active`, `needs_reconnect` (refresh refused)
or `revoked`. Disconnecting is one operation under the connection's lock: the connection is
revoked first (every use is refused from then on) and every binding stops; then the grant
is withdrawn at GitHub (`DELETE /applications/{client_id}/grant`) with the current tokens,
and only then are they deleted and GitHub's answer recorded. A disconnect that stopped
half-way finishes when asked again; a missing answer is reported as failed, never as done.
A person's tokens are used only under the connection's lock, after reading it again
(`ConnectionCredentials.use`), so nothing that read the connection before a disconnect
uses them after it. A refresh writes the new token pair with a compare-and-swap on the
connection's revision; a revoked connection is never brought back by a racing refresh.

**D9 · Off without configuration.** Without the App ID, client ID, both secret files or the
vault, the feature says "GitHub connection not configured". Public Cloud imports work as
before.

## Consequences

- Private GitHub repositories can be Cloud-imported by a person who connected GitHub and
  installed the App on them. Their copies in DMW follow DMW's project permissions; whether
  a private repository's content may be shown to every project member is the connecting
  person's decision when they bind it, and the form says so.
- Revocation stops future fetches; it cannot recall what was already copied (SC-27).
- Rotating the App's private key or client secret needs a server restart.
- Each connection has one lock, held to refresh, revoke, switch the upstream account, bind a
  repository and publish a fetch; what runs under it runs to its end even if cancelled.
  The lock lives in the server process; a second server process would need it in the
  database. Compare-and-swap on the revision already keeps two processes from both writing
  a refreshed pair.
- NFR-6 as amended on 28 Oct (night) covers external connections: the server can open a
  person's GitHub tokens with the KEK, as it must to fetch on their behalf, and they are
  stored encrypted, never readable back and never in logs, Threads or exports. The App's
  private key and client secret are secret files outside the database (D7) under the same
  rule.
- Not built: project-owned grants (D3), webhooks, an append-only audit log beyond the
  binding's consent record and log lines, reconciliation of uninstalled installations
  other than failing the next fetch, LFS and submodules.

## Amendment (28 Oct, evening): writing a release as the installation

- Status: Accepted by Johannes, 28 Oct (night): "4. accept"
  ([his words](../sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening),
  `:1308`). The rest of this ADR keeps its status above. Johannes, 28 Oct evening, on the
  publishing route of the DMW process ontology (V14): a draft pull request on
  `HisQu/hisqu.github.io`; he gives the App "Datamodel Workflow" access to that repository and
  "Pull requests: write" ([his words](../sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening)).
- **D10 · A confirmed release is written as the installation.** The one write DMW makes on
  GitHub is a release's publish step ([ontology-releases.md](../components/ontology-releases.md)
  OR-6). It runs as the installation that executes the release (ADR-0037 D8), not with a
  person's user token: who may release was decided in DMW, by `make_release`, when the step
  ran. The adapter mints an installation token for exactly the one repository the project's
  target names, with `contents: write` and `pull_requests: write`, uses it for one commit on a
  new branch and one draft pull request, and revokes it. It never merges, never force-pushes
  and never moves an existing branch. The App's permissions grow by Contents: write and Pull
  requests: write on the repositories the installation selects; D4's reads still mint
  `contents: read` tokens.

## Appendix: setting up the GitHub App (Johannes, H-02 to H-06)

1. **Register the App** under the organisation that owns the repositories (HisQu):
   GitHub → organisation Settings → Developer settings → GitHub Apps → New GitHub App.
   - Name: for example "DMW (<installation name>)". One App per DMW installation.
   - Homepage URL: the installation's public origin, for example `https://dmw.example.org`.
   - Callback URL: `<public origin>/connections/github/callback`, exactly; the public
     origin is `threads.connector_hub.public_origin`.
   - Check "Expire user authorization tokens". Leave "Request user authorization (OAuth)
     during installation" unchecked. Setup URL: empty.
   - Webhook: uncheck "Active" (webhooks are not built).
   - Repository permissions: **Contents: Read-only**. Metadata: Read-only is added by
     GitHub. No other permission. No account permissions.
   - Where can this App be installed: "Any account" (#227; built provisionally, awaiting
     acceptance: "Only on this account" lets only this organisation's repositories be
     imported). Installing grants nothing by itself: a fetch still needs a person whose
     own connection sees the repository (D5).
2. **Install it** on the organisation: the App's page → Install App → "Only select
   repositories" → RG_data and Ontology-Development. An organisation owner may need to
   approve. Another account or organisation installs it on its own repositories the same
   way; DMW finds the installation that covers each repository.
3. **Create the two secrets**, on the App's settings page:
   - "Generate a private key": a `.pem` file downloads.
   - "Generate a new client secret": copy it once into a file.
   Put both on the server as files readable only by the server's user (a Docker secret,
   or `chmod 600`), outside the repository and outside MongoDB.
4. **Configure DMW** in the installation's local configuration file:

   ```toml
   [vault]
   key_encryption_key_file = "/run/secrets/dmw-kek"   # if not set already

   [accounts.external_connections.github]
   app_id = "<App ID from the App's page>"
   client_id = "<Client ID from the App's page>"
   private_key_file = "/run/secrets/dmw-github-app.pem"
   client_secret_file = "/run/secrets/dmw-github-client-secret"
   ```

   The KEK file holds 32 random bytes in base64, for example from
   `python -c "import base64, os; print(base64.b64encode(os.urandom(32)).decode())"`.
   Back it up apart from the database. Restart the server.
5. **Connect**: Profile → Connections → Connect GitHub, then Cloud import with the
   repository's `https://github.com/HisQu/<name>.git` address.
6. **Operations**: App private keys do not expire. To rotate one, generate a new key,
   replace the file, restart, then delete the old key on GitHub. The same goes for the
   client secret. Revoking a person's connection in DMW also revokes their authorization
   of the App on GitHub.
