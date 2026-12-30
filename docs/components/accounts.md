# A · Accounts and projects

Status: draft (connectors and scoped tokens: M3; sign-up and permission history: Q-36,
Q-67) · Owner: Johannes · Container: DMW server · Language: Python
(`server/src/dmw/accounts/`, routes in `server/src/dmw/api/routes/accounts/`)

## Responsibility

Decide who someone is and what they may do in which project.

## Satisfies

FR-ACCESS-1 (own accounts, email and password, invitations), FR-ACCESS-3 (admins decide
who reviews what, per process), the permission side of FR-VERSION-3 (who may merge, send
back or scrap). Designed in, built after the MVP: FR-ACCESS-2 (OIDC, behind the identity
provider port). Carries NFR-5, NFR-6, NFR-13 and NFR-14 for its part.

## Owns

| Record | Collection | Notes |
|---|---|---|
| User | `accounts_users` | Normalised email (unique), display name, Argon2id hash, account role, account state, mail language, first-administrator flag (unique where true). |
| Email token | `accounts_email_tokens` | SHA-256 of a verification or reset token (unique), user, purpose, state, expiry. Never the token (Q-36). |
| Permission event | `accounts_permission_events` | One grant or revocation of a membership, project role or curator assignment: project, user, role or scope, actor, time. Insert only (Q-67). |
| Session | `accounts_sessions` | SHA-256 of the session token (unique), user, transport, expiry, state. Never the token. |
| Invitation | `accounts_invitations` | SHA-256 of the acceptance token (unique), email, account role, the groups the person joins and the project they carry, expiry, state. Invitations from before groups carried them keep their project role and `approves_account` ([GS-7](#gs-7--invitations-from-a-group)). |
| Join link | `accounts_join_links` | SHA-256 of the link's secret (unique), project, group, maker, when made, expiry, the limit of uses and the uses so far, the accounts that joined through it, who revoked it and when. State `active` or `revoked` as stored; `expired` and `used_up` observed ([GS-7a](#gs-7a--join-links)). |
| Access request | `accounts_access_requests` | Who asks, the project (none for an installation permission), the permission, an optional reason, state (`pending`, `granted`, `declined`, `withdrawn`; `expired` observed), when asked and when it ends, who decided and when, the group it was granted through. At most one stored-pending per person, scope and permission ([GS-8](#gs-8--asking-for-access)). |
| Group curation | `accounts_group_curations` | (project, group) unique, the item kinds the group curates there (F133). History after the switch: kept as stored, removed at a purge ([GS-10](#gs-10--the-move-and-the-upgrade-stop)). |
| Group permissions | `accounts_group_permissions` | One per group: its grants (`view`, `curate:<kind>`, …), and which of DMW's own groups it is (`system`; (project, system) unique where set). Permissions revision 3 ([GS-1](#gs-1--groups-scopes-and-inclusion)). |
| Group inclusion | `accounts_group_inclusions` | (project, installation group) unique: the project includes the group, with its grants switched on or off there (PD-3 (b)). |
| Group order | `accounts_group_orders` | One per scope (`installation` or a project): the ordered group IDs and a revision. |
| Permission migration | `accounts_permission_migrations` | `permission_groups_r3`: when the installation came to hold groups as permission sets, by the move or at its first start, and the move's report ([GS-10](#gs-10--the-move-and-the-upgrade-stop)). |
| Project | `accounts_projects` | Name, creator, creation time. |
| Membership | `accounts_memberships` | (project, user) unique, project role. History after the switch: the project's starter groups hold its people. |
| Curator assignment | `accounts_curator_assignments` | (project, user, item kind, optional item) unique. After the switch only an assignment of one item decides; kind-wide ones are history. |
| Device authorization | `accounts_device_authorizations` | SHA-256 of the device code and of the user code (each unique), the device's public key and description, state, expiry, last poll, decision and the connector it created (M3). |
| Pairing ticket | `accounts_pairing_tickets` | SHA-256 of the ticket (unique), the user (at most one pending), state (`pending`, `used`, `superseded`; `expired` observed), when it was made and ends, the session that made it, and the connector it paired (F122, built provisionally). |
| Connector device | `accounts_connector_devices` | Connector ID, user, Ed25519 public key, description, state, paired and revoked times (M3), its owner's name for it, New tool versions, and the tools switched off on it (`switched_off_tools`: item ID and name; absent reads as none; Johannes, 14 Dec 13:35, "ok"; connector.md, Tool consent). Never a private key. |
| Scoped token | `accounts_scoped_tokens` | SHA-256 of the token (unique), user, project, scope (kind and attributes), state, expiry (M3). |

Decisions only A makes: groups, their permissions and their order (account and project roles
until the switch), the permission table, who curates what, which connector belongs to whom,
and whether a connector or scoped token authenticates.

## Concepts

- **Groups as permission sets** (permissions revision 3, accepted by Johannes on 1 Nov 2026,
  [his words](../sources/johannes-intent-2026-10-26.md)): a group is a permission set, and
  groups stand in one ordered list per scope. A person may do whatever any of their groups
  allows; the order decides only who manages whom. The roles below become starter groups
  and the account role becomes the installation's Administrators group, once module A
  switches to the new check ([Groups as permission sets](#groups-as-permission-sets-permissions-revision-3)).
  Module A switched in slice 2 ([GS-11](#gs-11--the-state-of-the-build)): the table below
  is what the check decides; the role bullets say what applied before.
- **Account role:** `administrator` or `member`. Administrators manage accounts and create
  projects. They manage every project's members and curators, and read every project.
  They review only where they are curators. Content work needs a membership. Members
  create projects too, unless the installation switches it off or sets a limit (J-1; see
  [As built: members create projects](#as-built-members-create-projects-j-1)).
- **Project role:** `reader` (read, comment), `contributor` (also propose changes),
  `project_administrator` (also manage members, invitations and curators).
- **Curation scope:** an item kind (`workflow`, `ontology_module`, ...) and optionally one
  item. A kind-wide curator curates every item of that kind in the project. An item
  curator curates only that item. Scopes add up; none overrides another (Q-29). Item kinds
  are names owned by B; A stores them as validated slugs and never interprets them.
- **Principal:** an authenticated user: user ID and account role.
- **Permission check:** `AccessControl.can(principal, action, resource)` and `require`,
  answered by the pure `assess` ([GS-6](#gs-6--one-decision-with-its-reason)) over what one
  question needs (`PermissionReader.for_person`). `Action` is an enum; `resource` is the
  installation, a project, or an item (project, kind, item ID). Each action applies to exactly
  one resource kind; a mismatch is a defect and raises. It is the only permission check: the
  one over roles before groups as permission sets went with slice 4 ([GS-10](#gs-10--the-move-and-the-upgrade-stop)).

Each action needs the one permission `PERMISSION_ACTIONS` names ([GS-2](#gs-2--permissions)),
from any of the person's groups: people may do whatever any of their groups allows. A
project permission counts only for someone who may view the project. The installation's
Administrators keep in every project what account administrators could before (GS-1).

| Action | Resource | Permission |
|---|---|---|
| `create_project` | installation | Create projects; the installation's `member_project_limit` still caps how many one member creates (ST-1) |
| `manage_installation` | installation | Change installation settings (ST-1) |
| `manage_accounts` | installation | Manage accounts and groups below one's highest group |
| `manage_server_keys` | installation | Manage server keys and budgets ([provider-routes.md PR-4](provider-routes.md#pr-4--who-may-use-the-keys-a-group-permission)) |
| `manage_deleted_projects` | installation | Restore and purge deleted projects: list, restore and purge them (F121) |
| `report_problem` | installation | none: every signed-in person (F13, W-08) |
| `read_project`, `comment`, `read_repository` | project | View, comment and clone. The repositories are DMW's Git host's, built provisionally ([ADR-0022](../adr/0022-hosted-workspaces-and-a-source-control-port.md), awaiting acceptance); a Git token is a scoped token of kind `git_access`, bound to one user and one project |
| `propose_change`, `push_repository` | project | Propose changes |
| `make_release` | project | Make and publish releases (F17, built provisionally, awaiting acceptance). Creating a release and publishing it to ResearchSpace both need it |
| `use_server_keys` | project | Run agents on the server's API keys: one's agent turns in the project run on the server's paid keys; everyone else runs on their own connector. Not account administrators' as such (MA-C4, Johannes 2026-10-28; built provisionally, awaiting acceptance of ADR-0023). Module C asks through `ServerKeyUsers` (`may_use`, and `everyone` for the server hosts). A server host is a connector of the person's that module C pairs again after any revoke while this grant holds, a password change's or reset's too (PRV-178) |
| `manage_members`, `manage_curators` | project | Manage people and groups below one's highest group |
| `manage_project_settings` | project | Change the project's rules (ST-1) |
| `delete_project` | project | Delete the project. Never the installation's own project, not even for the installation (F121; see [As built: deleting a project](#as-built-deleting-a-project-f121)) |
| `review_change` | item | Curate, for the item's kind; or an item curator of that item (FR-ACCESS-3) |

Memories are no project's to rule (J-01 (a)): each is its owner's alone, so no project
action covers them.

Other modules never import A (architecture §4.3). The API authenticates the request,
asks A `require(principal, action, resource)`, then calls B, C or D.

- **Connector device** (M3, ADR-0009): a user's paired connector, known by its Ed25519
  public key. Paired by **device authorization** (RFC 8628): the connector starts it with
  its key and description and gets a device code (`dmwd_`, its polling secret) and a user
  code (`XXXX-XXXX` from `BCDFGHJKLMNPQRSTVWXZ`); the logged-in user looks the code up,
  sees label, platform, version and key fingerprint, and approves or denies it.
- **Connector authentication:** per connection, A issues a challenge (32 random bytes,
  kept in memory, single use, valid for `authentication_timeout_seconds`). The connector
  signs `dmw-connector-auth/1\n<public origin>\n<connector id>\n<nonce>`. A checks the
  signature with the stored key and that device and user are active. Failures are
  `authentication_required` without a reason; a valid signature of a revoked device is
  `connector_revoked`.
- **Scoped token** (M3, mcp-endpoint.md): `dmwm_` and 32 random bytes, for one user in one
  project with a **scope** module C defines (kind and string attributes, such as
  `thread_agent_session` with Thread, session key and connector). A stores and matches the
  scope, never interprets it. Revocation selects tokens by kind and some attributes.

## Provided interface

Python: `dmw.accounts` exports `AccountsModule` (built by `open_accounts_module`) and the
types in its signatures; nothing else. HTTP: under `/api` (Q-35), OpenAPI at `/api/docs`,
tag `accounts`.

| Operation | Input → output | Errors | Idempotent |
|---|---|---|---|
| First-administrator status | → open or closed | — | yes |
| Set up first administrator | setup token, email, password, name → user | `first_administrator_setup_closed`, `invalid_credentials`, `invalid_value` | no; exactly once per database |
| Log in | email, password, transport → session and token | `invalid_credentials`, `account_disabled` | no |
| Authenticate | token, transport → principal and session | `authentication_required` | yes |
| Log out | session → ended | `authentication_required` | no (ending twice: `illegal_state_transition`) |
| Invite | `InvitationTerms` (email, account role, optional project and role) → invitation and acceptance token | `permission_denied`, `resource_not_found`, `resource_already_exists` | no |
| List / revoke invitations | project or installation | `permission_denied`, `illegal_state_transition` | revoke: no |
| Accept invitation | token, password, name → user, in the starter group of the invited role | `resource_not_found`, `illegal_state_transition`, `invalid_value` | no; exactly once |
| Make / list / revoke join links | project, group, lifetime, limit of uses → link and secret, shown once | `permission_denied`, `resource_not_found`, `invalid_value`, `illegal_state_transition` | revoke: no |
| Preview / join through a link | secret (join: and a session) → offer or state; the group joined | `resource_not_found`, `rate_limited`, `illegal_state_transition`, `permission_denied`, `resource_already_exists` | no; within its limit |
| List / disable / enable users | administrator only | `permission_denied`, `illegal_state_transition` | no |
| Create, list, read projects | name → project with its starter groups (creator in Administrators and, by default, Curators) | create: `project_creation_not_allowed`, `project_limit_reached`; read: `permission_denied`, `resource_not_found` | no |
| `projects.list_readable` | principal → the listed projects the permission check lets them read: work across projects (Thread search, auto-settle) reads only those (SOT-01); the DMW core is listed but readable only by administrators (F62) | — | yes |
| `groups` · `group_members` · `group_lists` | make, change, remove a group and set its grants · put a person in or out · reorder a list, include a group with overrides (GS-1 to GS-4) | `permission_denied`, `invalid_value`, `resource_already_exists`, `last_project_administrator`, `last_administrator`, `group_order_conflict` | no |
| `access_lists` | a project's or the installation's list, one person's access panel | `permission_denied`, `resource_not_found` | yes |
| `members.suggest` | principal, project, typed text → accounts to add: ID, name and masked email (F15) | `permission_denied`, `rate_limited` | yes; needs `manage_members` |
| Assign, list, remove item curators | user, one item | `resource_already_exists`, `resource_not_found`, `invalid_value` (a whole kind is a group's Curate) | no |
| `can`, `require`, permitted actions | principal, action, resource | `permission_denied` | yes |
| `access.covering_grants` | principal, item → their curation of the item and the groups that let them curate its kind now (F133) | — | yes; a review decision stores them as `reviewer_grants` (Q-67) |
| `registration.status` · `register` | → mode, whether mail is delivered, and why sign-up takes no one now (`closed_because`: `account_limit`, `storage_low`) · email, password, name, mail language → nothing (202) | `self_registration_closed`, `account_limit_reached`, `storage_low`, `rate_limited`, `invalid_value` | no; the same answer whether or not the email has an account |
| `registration.request_verification` · `confirm_verification` | email → nothing · token → user | `rate_limited` · `email_link_invalid` | confirm: once per link |
| `password_resets.request` · `confirm` | email → nothing · token, new password → nothing; every session, scoped token, connector and companion sign-in ends (`CredentialEnds`, PRV-179) | `rate_limited` · `email_link_invalid`, `invalid_value` | confirm: once per link |
| `own_account.change_display_name` · `change_password` | principal, name → user · the signed-in session, current and new password, client address → nothing; every other session, every scoped token, connector and companion sign-in ends, this session stays (#338, PRV-174, PRV-179) | `invalid_value` · `invalid_value`, `invalid_credentials` (counted as a failed login), `rate_limited` | no |
| `users.list_pending` · `approve` · `reject` | administrator, user → user (approval mails its owner) | `permission_denied`, `illegal_state_transition` | no |
| `permission_history.history` · `permissions_at` | principal, project (, time) → events · each person's grants, Everyone's and the item curators then | `permission_denied`, `resource_not_found` | yes; needs `manage_members` |
| `connector_pairing.start` | `DeviceDescription` (public key, label, platform, version) → device code, user code, interval | `invalid_value`, `configuration_invalid` (no public origin) | no |
| `connector_pairing.look_up` · `approve` · `deny` | principal, user code → authorization; approve (with the approving session, or none for a server host) → `ConnectorDevice` | `resource_not_found`, `illegal_state_transition`, `connector_limit_reached`; approve: `authentication_required` if its session ended meanwhile (the device is revoked) | no; decided at most once |
| `connector_pairing.poll` | device code → `pending`, `slow_down`, `approved` (with connector ID), `denied`, `expired` | `resource_not_found` | yes |
| `connector_pairing.list_connectors` · `revoke` | principal (owner, or administrator for revoke) | `resource_not_found`, `illegal_state_transition` | revoke: no; publishes the kernel event `ConnectorRevoked`, on which module C closes the connection, saves its Threads and revokes its tokens |
| `users.display_names` | user IDs → display names | — | yes; for Thread preambles, behind module C's `ParticipantDirectory` port |
| `connector_authentication.issue_challenge` · `authenticate` · `active_connector` | — · nonce, connector ID, signature → connector and principal · connector ID | `authentication_required`, `connector_revoked`, `rate_limited` | no; a challenge is used once |
| `scoped_tokens.issue` · `authenticate` · `revoke` · `revoke_one` · `revoke_all_of` | user, project, scope, lifetime → token · token → grant (principal, project, scope, expiry) · scope filter → count · token ID → whether it was active · user → count | `authentication_required`, `account_disabled`, `invalid_value` | issue: no |

All errors are `DmwError` with codes from `kernel/error_codes.py`, sent as problem details.
401 `authentication_required` never says why (unknown, expired, ended or wrong transport),
and login failure never says whether the email exists. A correct password on an account
that waits for verification or approval gets `account_pending` with its state.

## Required interfaces (ports)

| Port | Provider | MVP adapter |
|---|---|---|
| `DocumentCollection` (app records; new in the kernel with this module) | kernel persistence | MongoDB |
| `PasswordHasher` | A | Argon2id (argon2-cffi), run off the event loop |
| `IdentityProvider[Credentials]` → `Authentication(user, method)` | A | password provider; OIDC after the MVP |
| `EmailSender` (one rendered mail) | external | `none` (default: keeps the last mails in memory, sends nothing) and `resend` (Resend's HTTP API, as v1). `EmailOutbox` sends in the background, so a mail never blocks or fails its request. Invitations still hand their token to the inviter. |
| `Clock` | A | system clock |
| `SignatureVerifier` (Ed25519, M3) | A | `cryptography` |

Repositories are concrete classes over `DocumentCollection`; the driver sits behind that
port, so they need no port of their own. Sessions start from an `Authentication`, never
from credentials. An OIDC provider adds a
login route and an external-identity link; authentication, sessions and `can` stay as they
are.

## Transports

- **Cookie** (browser): token in an `HttpOnly` cookie with configured `Secure` and
  `SameSite`. Unsafe methods also need header `X-CSRF-Token`, an HMAC of the session token
  that the server recomputes, so nothing extra is stored. The login response and
  `GET /accounts/sessions/current` return it, and the session's tag (`session_tag`, a hash
  of the session ID that grants nothing). Which session a cookie request acts in follows
  the browser-session binding below. Signing out ends the session and leaves the cookie: it
  no longer authenticates, and the next sign-in replaces it, so a late sign-out answer can't
  clear another tab's newer session. Pictures and dataset packages are `private, no-cache`:
  a kept copy never skips the binding.
- **Bearer** (API clients): `Authorization: Bearer <token>`, no CSRF header.

A session works only on the transport it was started for. Tokens are 32 random bytes,
URL-safe, prefixed `dmws_` (sessions), `dmwi_` (invitations), `dmwj_` (join links),
`dmwd_` (device codes), `dmwm_` (scoped tokens), `dmwv_` (email verification) or `dmwr_`
(password reset) so secret scanners spot them.

## Browser-session binding

Every browser tab shares the one session cookie, so another tab's sign-in replaces it. A tab
therefore names the session it knows in every request: header `X-DMW-Session`, or query
parameter `dmw_session` where the browser requests by itself (a picture, a download, the live
socket's upgrade, a continuation the sign-in page sends the browser to). One owner decides
which session a request acts in, `dmw.api.browser_sessions`; every route asks it and only
renders its outcome. This table is the contract.

A request comes in at one of three doors: the **API** (the web app's own requests: REST,
downloads, pictures, the live socket), the **session check** (`GET
/accounts/sessions/current`, by which a tab learns its session) or a **browser entry** (a page
the browser opens by itself, or the sign-in page continues to: the companion sign-in bridge,
an HTML IRI). Its credential is its bearer token if it sends one, else the cookie. From the
tab's view the cookie is in one of four states:

```mermaid
stateDiagram-v2
    [*] --> missing
    missing --> current: the tab signs in
    current --> other: another tab signs in
    current --> ended: signed out (revoked) or its lifetime passed (expired)
    other --> ended: that session ends too
    other --> current: the tab signs in again
    ended --> current: the tab signs in again
```

| Entry | Door | Names | current | other | missing | ended |
|---|---|---|---|---|---|---|
| A tab's request | API | tag | proceed | refuse | refuse | refuse |
| A tab of a build from before tags | API | nothing | reload | — | refuse | refuse |
| The session check of a tab that opens | session check | nothing | proceed | — | refuse | refuse |
| The session check of a page a browser entry handed on to | session check | tag | proceed | refuse | refuse | refuse |
| Companion sign-in or outside link (the engine's redirect, a link to an IRI) | browser entry | nothing | ask | — | sign in | sign in |
| Continuation from the sign-in page | browser entry | tag | proceed | refuse | refuse | refuse |
| API client | any | bearer token | proceed | — | refuse | refuse |

"Other" is possible only for a request that names a session. A tag sent empty still names
one, which no session is: it is "other" or "missing", never "nothing". For a bearer token,
"missing" is a header without one, and the cookie is not read. A browser entry that proceeds
(an HTML IRI) sends the browser to the app's page with `dmw_session` naming the entry's
session; that page's session check names it, so a session another tab signed in meanwhile is
refused, never taken over, and the page then drops it from its address. Each medium renders the outcomes:

| Outcome | REST, download, picture | Live socket | Companion bridge | HTML IRI |
|---|---|---|---|---|
| proceed | answered | accepted | engine told yes | page |
| refuse | 401 `authentication_required` | accepted, closed with 4401 (a browser reads a close code only from an opened socket) | engine told no | 401 |
| reload | 400 `malformed_request` | handshake fails; the browser retries | — | — |
| ask | — | — | sign-in page | sign-in page |
| sign in | — | — | sign-in page | sign-in page |

A refusal says why in `details.reason`: `another_session` (other), `session_ended` (missing
or ended), `session_tag_required` (reload). The web app turns each outcome into one step: a
refusal asks to sign in again; a reload loads the page again, at most once a minute, then
asks to sign in; a tab of a build from before tags reads `malformed_request` as a newer build
and offers the reload (F89). The sign-in page answers "ask" with "Continue as …?" for the
account it found signed in, and "sign in" with its form; after a sign-in there it goes on at
once, naming the new session.

HTTP for connectors (`dmw.api.routes.connectors`, connector-protocol.md, Pairing):
`POST /connectors/device-authorizations` and `…/poll` need no session (the device code is
the poller's proof); `GET …/lookup?user_code=`, `POST …/{user_code}/approve` and `/deny`,
`GET /connectors` and `DELETE /connectors/{id}` need the session (and CSRF for cookies).
The verification page is `<public origin>/connectors/pair`, in the web app.

## Invariants

1. No token, password or setup token is stored or logged; only SHA-256 (tokens) or
   Argon2id (passwords) digests are stored.
2. Emails are unique after normalisation (trimmed, lowercased).
3. At most one stored-pending invitation per email, and none for an email with an account.
4. An invitation is accepted at most once; a session ends at most once.
5. The first administrator is set up at most once per database: one insert, guarded by a
   partial unique index on the first-administrator flag.
6. Every project has at least one project administrator after any A operation that
   changes members (checked, then written; see Quality). After the switch: each project's
   Administrators group keeps a direct active member, and the installation keeps an active
   Administrator ([GS-3](#gs-3--the-order-and-who-manages-whom)).
7. A curator is a member of the project; removing a member removes their assignments.
   Reviewing also needs a membership, so a stale assignment grants nothing. After the switch:
   every project grant, Curate included, counts only for someone who may view the project.
8. A disabled user has no active session; their connectors and scoped tokens do not
   authenticate. A disable revokes the scoped tokens, and an enable ends them again before
   the account is active, so it revives none (ADR-0024, PRV-179).
9. Indexes exist before the first read or write of A.
10. Only public keys of connectors and SHA-256 digests of device codes, user codes and
    scoped tokens are stored. A device authorization is decided at most once.
11. Only those who may manage a project's members see account suggestions for it (F15). A
    suggestion carries the account's ID, display name and a masked email (first character
    and domain, `l…@example.org`), never the address. It needs three characters, matches
    the start of a word in a display name or the whole email, never part of one, and lists
    at most eight active accounts that are not members yet. Typing letter by letter thus
    spells out no address, and the throttle bounds how fast names can be probed.

## States and lifecycle

All status changes go through `kernel.state_machine.StateMachine`. Expiry is time-based:
no event fires at the moment of expiry, so the *observed* state is computed from the
stored state and the clock. A stored-pending invitation is written as expired when it
blocks a new invitation.

```mermaid
stateDiagram-v2
  state "Invitation" as I {
    [*] --> pending
    pending --> accepted: accept
    pending --> revoked: revoke
    pending --> expired: expire (observed when now ≥ expires_at)
  }
  state "Session" as S {
    [*] --> active
    active --> ended: log_out
    active --> revoked: revoke (user disabled, password reset or change)
    active --> expired: expire (observed)
  }
  state "Account" as U {
    [*] --> active: first-administrator setup
    [*] --> pending_verification: register
    pending_verification --> pending_approval: verify_email
    pending_verification --> active: verify_email (approval = none)
    pending_approval --> active: approve
    pending_verification --> active: approve_unverified (sender = none only)
    pending_verification --> rejected: reject
    pending_approval --> rejected: reject
    active --> disabled: disable
    disabled --> active: enable
  }
  state "Email token" as E {
    [*] --> pending
    pending --> used: use
    pending --> superseded: another of its purpose is used
    pending --> expired: expire (observed)
  }
```

```mermaid
stateDiagram-v2
  state "Device authorization" as D {
    [*] --> pending
    pending --> approved: approve (creates the connector device)
    pending --> denied: deny
    pending --> expired: expire (observed)
  }
  state "Connector device" as C {
    [*] --> active
    active --> revoked: revoke
  }
  state "Scoped token" as T {
    [*] --> active
    active --> revoked: revoke (by scope)
    active --> expired: expire (observed)
  }
  state "Project (F121)" as P {
    [*] --> active
    active --> deleted: delete (name typed)
    deleted --> active: restore
    deleted --> purging: start_purge (restore period over)
    purging --> purged: finish_purge (every module purged)
  }
```

Approving first stores the decision with the new connector ID (the commit point), then
creates the device; a poll after approval creates it if the server stopped in between. A
revoked device keeps its record, so a late poll never brings it back.

Every transition is one conditional write (filter on the expected state and expiry), so
two concurrent requests cannot both win. Memberships have no status: they exist or not.

## Configuration

Section `[accounts]` in `kernel/configuration_defaults.toml`; all values from there.

| Setting | Default | Range |
|---|---|---|
| `first_administrator_setup_token` | `""` (setup closed) | empty, or ≥ 32 characters; secret |
| `session_lifetime_minutes` | 10080 (7 days) | ≥ 1 |
| `invitation_lifetime_hours` | 168 (7 days) | ≥ 1 |
| `password_minimum_length` | 12 | ≥ 8 |
| `password_maximum_length` | 1024 | ≥ minimum, ≤ 4096 |
| `session_cookie.name` | `dmw_session` | 1–64 letters, digits, `_` or `-`; unique per installation sharing a host |
| `session_cookie.secure` | `true` | set `false` only for plain-HTTP local use |
| `session_cookie.same_site` | `strict` | `strict`, `lax` |
| `password_hashing.time_cost` | 2 | ≥ 1 |
| `password_hashing.memory_cost_kibibytes` | 19456 (19 MiB) | ≥ 8192 |
| `password_hashing.parallelism` | 1 | ≥ 1 |
| `password_hashing.maximum_concurrent_verifications` | 2 | ≥ 1: hashes computed at once; more wait (bounds memory) |
| `self_registration` | `with_approval` | `off` closes public sign-up; other values allow it. Approval is owned solely by `sign_up.approval`. |
| `sign_up.approval` | `required` | `required`, `none`; applies to public and invited sign-ups |
| `sign_up.notify_administrators` | `false` | mail opted-in active installation administrators when approval is required |
| `email_token_lifetime_minutes` | 30 (v1) | 5 to 1440 |
| `email.sender` | `none` | `none`, `resend`; an installation switches it on with `just mail-setup` and checks it with `just mail-test` (distribution.md, "Mail is an installation setting"); the server logs the active sender at startup |
| `email.from_address` · `email.installation_name` | `""` · `DMW` | `resend` needs a from address on its verified domain |
| `email.resend_api_key` | `""` | secret; set in the environment only |
| `email.resend_api_url` · `email.request_timeout_seconds` | `https://api.resend.com` · 10 | |
| `request_throttling.window_minutes` · `requests_per_email` · `requests_per_client_address` | 15 · 3 · 20 | per email and per client address, over every mail-sending request |
| `member_suggestions.window_minutes` · `requests_per_account` · `requests_per_client_address` | 1 · 30 · 60 | account suggestions while adding members (F15), per account asking and per client address |
| `login_throttling.window_minutes` · `free_failures_per_email` · `free_failures_per_client_address` | 15 · 5 · 20 | failed logins allowed before backoff; counts are forgotten a window after the last failure |
| `login_throttling.initial_backoff_seconds` · `maximum_backoff_seconds` | 15 · 900 | the first lock, doubling with each further failure up to the maximum |
| `member_permissions.*` · `project_defaults.*` | `create_projects = true`, `project_limit = "unlimited"`, `creator_curates = true`; ADR-0028's merge rules, `new_member_role = "contributor"`, personal skills allowed | read once, at the first start; then Administration (ST-1) |

Connector pairing and authentication read `[threads.connector_hub]` (`public_origin`,
`device_authorization_lifetime_seconds`, `device_authorization_poll_interval_seconds`,
`maximum_connectors_per_user`, `authentication_timeout_seconds`), given to A at
composition. Scoped token lifetimes come from module C (`[threads.mcp_endpoint]
token_lifetime_minutes`).

Cookies share a host across ports. `just configure-local` sets `session_cookie.name` to
`dmw_session_<12-character origin digest>` for native and Docker use. Hosted deployments
should set a stable, unique name such as `__Host-dmw_production` in
`[accounts.session_cookie]` (environment: `DMW_ACCOUNTS__SESSION_COOKIE__NAME`) and keep
`secure = true`. `__Host-` requires HTTPS, `Path=/` and no Domain; the API always uses
that path and omits Domain when setting and clearing cookies. Secure prefixes are
rejected with `secure = false`. Changing the name requires signing in again. There is
no CSRF cookie: the web app uses the JSON token and `X-CSRF-Token` header. Neither the
web app nor the device-authenticated connector depends on the cookie's name.

The hashing defaults are OWASP's minimum for Argon2id, chosen for low memory (C-2). A
changed parameter rehashes each password at its owner's next successful login. Token
length and hash algorithms are fixed security properties, not settings.

## Quality

- **Security (NFR-6):** see invariants 1 and 8. Login with an unknown email still runs one
  Argon2 verification, so timing does not reveal accounts. Hashing runs in a worker thread.
- **Errors (NFR-5):** every failure is a `DmwError`; driver failures become
  `dependency_unavailable` (503) or `internal_error`, with the cause logged.
- **Startup:** the server starts while MongoDB is down. Indexes are created by an explicit
  step before the first accounts operation (a no-op afterwards); while MongoDB is down,
  that operation fails with 503. Not at startup: a failed startup round-trip only adds a
  retry path, and leaves a half-open driver socket behind on Windows.
- **No transactions:** the test and compose MongoDB is standalone. Accepting an invitation
  first marks it accepted (the commit point), then creates the user and membership. If
  the server dies in between, the invitation is accepted without an account, which is
  logged; an administrator invites again. The last-project-administrator check is
  check-then-write; an administrator can repair a race.
- **Limits:** passwords have a maximum length, and names and emails have length bounds.

## Testing

Offline: password policy and hashing with rehash on parameter change; the `can` table;
the state machines and observed expiry. Against the test MongoDB (`mongo_integration`):
invitation accepted twice at once (exactly one wins), session expiry and logout, setup
only once, last project administrator. API: 401, 403 and 409 problem shapes, the CSRF
check, and cookie versus bearer transport. M3 (databases `test_m3a_*`): the device
authorization machine with slow-down, denial and expiry; two approvals at once pair one
account; a signed challenge authenticates once, not with another key, not late, and not
for a revoked device; scoped tokens by scope, expiry and prefix; the shared protocol
example's signature as a test vector.

## Open points

- **Q-29** Curation scope rules: additive scopes; administrators are not implicit curators;
  do scopes need "outputs of Workflow X"?
- **As built (#338, built provisionally, awaiting acceptance, PRV-174):** a person changes
  their own password on the Account page with the current one, which is checked and counted
  as a login is. The new one is one conditional write at the credential generation the check
  read, and starts the next one, so earlier email links prove nothing. Then every other
  session ends and every connector is revoked, as after a reset (L-2), in the reset's
  order; the session that changed it stays.
- **As built (PRV-179, built provisionally, awaiting acceptance):** one service,
  `CredentialEnds` (`accounts/services/credential_ends.py`), states what ends. A change or a
  reset ends the sessions (a change keeps its own), every scoped token, every connector and
  every companion sign-in; a disable ends the sessions, every scoped token and every
  companion sign-in, and leaves the connectors refused while the account is off; an enable
  ends them again first. The PCs end before the tokens, so none is issued to a PC still
  connected. Every step runs whatever the steps before it did; the first failure is then
  raised. A change, a reset and a disable write first, and their write stands; an enable ends
  first, so a failed end leaves the account off. Tests: `tests/accounts/test_credential_ends.py`,
  `tests/source_control/test_git_tokens_end.py`.
- **As built (PRV-179, slice 1c):** a grant made in a session reads the session again after
  its write, by one test, `session_standing` (`accounts/services/sessions.py`): either the
  ends find the grant, or this read finds the session ended and the grant is undone at once
  (`authentication_required`). A person's Git token is revoked, a PC approved in the browser
  is revoked as on any revoke, and a companion sign-in is ended and the browser not sent on;
  the pairing ticket's re-check uses the same test. A session's start re-reads the account
  at its credential generation instead, as it has no session yet. Tests:
  `tests/accounts/test_grants_in_an_ending_session.py`.
- Without mail (`sender = none`), a forgotten password needs an administrator, who can only
  disable the account. Proposal: an administrator-issued reset link, shown once as
  invitation tokens are.
- **As built (security review M-2, 2026-10-20):** login backs off in the app.
  `LoginThrottle` (`accounts/services/login_throttle.py`) counts failed logins per
  normalised email and per client address (`server.trusted_proxy_addresses`, M-1). After
  the free failures each failure locks its key for twice as long as the one before, up to
  the maximum. While either key is locked, `POST /accounts/sessions` answers
  `rate_limited` (429) with `retry_after_seconds` before any password is checked. A
  success clears its email's count, not its address's. Changing one's own password counts
  its current password with the logins (`SessionService.confirm_password`). Counts live in
  memory, like the mail throttle; at most 10,000 keys, the oldest dropped first. The web
  container's `limit_req` stays a second layer. Tests: `tests/accounts/test_login_throttle.py`,
  `test_sessions.py`.
- Registrations that never verify stay `pending_verification`; an administrator rejects
  them. A clean-up after some days may follow.
- Account roles have no history yet; only project memberships, roles and curations do.
- Sessions have an absolute lifetime, no idle timeout and no refresh.
- When MongoDB runs as a replica set, acceptance and project creation can use
  transactions instead of an ordered sequence.

## As built: members create projects (J-1)

Johannes decided on 2026-10-20 that members create projects, configurable, by default
without a limit ([skills.md, J-1](skills.md#decided-by-johannes-2026-10-20)). Built on the
existing permission check, not beside it:

- **Setting:** the installation's settings (ST-1): `members_create_projects` (J-1's
  permission `create_projects`) and `member_project_limit`, seeded at the first start from
  `[accounts.member_permissions]`. Account roles are fixed, so the setting is per
  installation and binds members; administrators always create projects, without a limit.
- **Check:** since groups as permission sets, members create projects through Everyone's
  "Create projects" ([GS-2](#gs-2--permissions)); the setting decides only whether Everyone
  holds it at the first start ([GS-10](#gs-10--the-move-and-the-upgrade-stop)).
  `ProjectService.create` refuses with `project_creation_not_allowed` (403) when
  `can` says no. The limit is a quota, not a permission, so `ProjectService` holds it, as
  connector pairing holds its connector limit: it counts the projects the member created
  (`created_by`, indexed) and refuses with `project_limit_reached` (409) at the limit. The count is check-then-write:
  two creations at once can pass the limit by one, as with the last project administrator.
- **Creator:** for administrators and members alike, `created_by` is the creator, who
  becomes the project's only member with the role `project_administrator` (a recorded
  `membership_granted` event). With `creator_curates` (default `true`), the creator also
  gets a kind-wide curator assignment for every curatable item kind, so they approve
  their own changes, as a repository owner merges on GitHub (skills.md SK-1, "the owner;
  self-merge"). Each goes through `CuratorService.grant`, the step `assign` uses after
  its checks, and is recorded as `curation_granted` (Q-67). These are ordinary
  assignments: a project administrator can remove them, and administrators stay no
  implicit curators (Q-29). Whether an author's own work merges alone, curator or not, is the
  project's merge rules' job; by default it does, for every class
  ([reviews.md R-2](reviews.md#r-2--merge-needs-every-touched-items-curator),
  the project rule of [ST-2](#st-2--what-is-applied-today-and-the-seams)). Module
  B owns the kinds (`CURATABLE_ITEM_KINDS`: every
  project item kind and `corpus`); the server hands them to A when it builds it, so A
  still imports only the kernel.
- **Web app:** the session (`GET /accounts/sessions/current` and the login response)
  lists the user's installation actions as `permitted_actions` and serves each as a
  decision in `decisions`. "New project" shows when it contains `create_project`; every
  "may this account" question the web asks reads these decisions (GS-8).
  The account role answers only what the server keys to the role itself: words addressed
  to whoever runs the server, and who gets sign-up mails (`useIsAdministrator`).
  `lists_every_project` says whether the project list holds every active project
  (`AccountRole.lists_every_project`, the rule `list_visible` applies), so the web words
  an empty list from it.
- **Tests:** `tests/accounts/test_project_creation.py` (several projects, switched off,
  limit, the creator's roles and curations, `creator_curates = false`), the `can` table,
  and `tests/api/routes/accounts/test_accounts_routes.py`.

J-2 (`use_personal_skills_in_shared_threads`) is not built; it is defined when SK-4 is.

## Sign-up and mail (Q-36)

As v1 (`legacy/dmw/datamodel-workflow/src/datamodel_workflow/auth.py`; evidence in
[v1-decisions-for-open-questions.md](../carry-over/v1-decisions-for-open-questions.md#q-36)),
with v2's rules: tokens stored as SHA-256 (`dmwv_`, `dmwr_`), 30 minutes, single use; a
user's pending tokens of one purpose all work until one is used, which supersedes the rest
(Johannes, 4 Nov: asking twice must not void the first mail); mail sent off the request; no `dev_token`; request
routes answer alike for every email (a taken email gets an "account exists" mail instead);
throttled per email and client address; a reset ends every session, revokes every
connector of the account (`ConnectorRevoked`, security review L-2), ends every scoped token
and companion sign-in (PRV-179), and verifies the email. Routes: `/api/accounts/registration`, `registrations`, `email-verifications` (and
`/confirmation`), `password-resets` (and `/confirmation`), `users/pending`,
`users/{id}/approve` and `/reject`. Texts, en and de, are in `accounts/email/templates.py`.

### SU-1 · Two fail-safes before a new account (built provisionally, awaiting acceptance, PRV-186)

An installation open to anyone stops taking on new people before their number or a full
disk harms the ones it has (intent-map, IM-PROJECTS, the guest tier). `AccountCapacity`
(`services/account_capacity.py`) holds both; neither touches an existing account.

- **The account limit**, the installation setting `account_limit` (ST-1; 200 by default and
  in records made before it existed; none: no limit). People's accounts count
  while `pending_approval` or `active`. Unconfirmed sign-ups do not, so nobody fills the
  limit with addresses they don't hold; the request throttle (20 requests per client address
  in 15 minutes) and the floor bound those. Disabled and rejected accounts do not count, so
  an administrator makes room by disabling, rejecting or raising the limit. At the limit, a
  sign-up, an invitation for a new email, accepting an invitation and confirming an email
  are refused with `account_limit_reached` (409); the link and the invitation stay usable.
  A password reset that would prove an email is refused in the same way and changes
  nothing. A seed's placeholder does not count; inviting its email or claiming it is
  refused as for a new one. Existing accounts are never refused, and an administrator may
  always enable a disabled account, or approve one with an unproven email where the
  server sends no mail, also past the limit. Checked, then written, without a lock, as
  `member_project_limit` is: confirmations at the same moment can each pass, so a burst can
  go past the limit by its size.
- **The data volume's floor**, `content.hosting.minimum_free_disk_bytes` (2 GiB; deploy.md
  recommends 4 GiB on a host that redeploys on itself), read by `kernel/data_volume.py`
  (`DataVolume`), the one reading of free space, when a request would grow storage, and
  each second while a repository is fetched. Bytes promised to a write in progress count as
  used. Below it a sign-up and a non-administrator's invitation or project are
  refused with `storage_low` (507), and so are module B's uploads, Cloud imports, Git
  pushes and people's corpus imports, an administrator's too; no fetch from
  another repository begins, a mirror's or an import's, and one that runs is stopped
  (content.md, "Pull mirror"); a Run whose step needs one is told so. An administrator's
  invitation and project, reading, reviewing, merging and a running Run's own results go on.
- They are no defence against a member who means harm: ordinary work, a Run's own output
  and pictures go on below the floor, and there is no quota per project.
- Refusals carry no number: only the setting's name. Whoever may manage the installation's
  settings (`manage_installation`) reads both fail-safes, with their numbers, at `GET /api/accounts/installation-capacity`, shown on the
  installation settings page; nobody else may read it.
- `GET /api/accounts/registration` says `closed_because` while a mode other than `off`
  takes no one; the sign-in, sign-up and join-link pages then offer no new account and say
  why. At the account limit the sign-in page offers no invitation to accept either; with the
  mode `off` the server does not say so, and the invitation is refused when it is accepted.

## As built: each user's view settings (D14, 2026-10-26)

Johannes, on the Workflow graph: "maybe make the view a bit configurable for information
density, in form of some usersettings that are also saved in the cloud database for the
user" ([johannes-intent-2026-10-26.md](../sources/johannes-intent-2026-10-26.md), D14).
Before this, A kept no view settings; the Thread view's tool-call display is browser-local
([web-app.md](web-app.md) WA-4).

A keeps a small, typed set of view settings with each account, in the user's own record
(`preferences` on `accounts_users`), so they follow the user to every device. Today it has
three viewing settings. `workflow_graph_density`: `compact` (kind and name), `standard` (and one key
fact, the default) or `detailed` (and what the step does; every input starts expanded).
`workflow_graph_layout` (F59): `horizontal` (the main line left to right, inputs above it,
the default) or `vertical` (the main line top to bottom on the left, inputs to the side, for
phones and the split view). `open_help_in_new_tab`: whether the web app opens help in its
own tab (`true`, the default) or in place of the page ([web-app.md](web-app.md) WA-6).
`reading_width` (#262, 19 Dec): how wide the Run page and a reading round's document read,
`standard` (each page's own width, the default), `wide` or `full`. Like `runs_order` and
`settle_waiting`, it is stored only while a person's choice is not the default (choosing the
default again removes it), so a server from before the setting reads every other record; rolling
back past it with records that hold it is [deploy.md D-9](../deploy.md#d-9--backups-upgrades-and-rollback)'s
restore, as for any change to stored data.
Every setting has a default, so a record stored before a setting existed reads as the
default; a new setting is one more typed field. Only the user reads and changes their own
settings: `GET /api/accounts/users/me/preferences`, and `PATCH` with the settings to
change (a setting left out stays; unknown settings and values are refused with 422; a
cookie session needs its CSRF token). Each setting is written as its own field, so two
changes of different settings never undo each other. The web app's settings store forgets them at every session change and sends one read or
change at a time, in order, so each answer is the newest state. The web app changes the
settings from Profile; the density there is the default for a Workflow view not yet set, and the graph's
toolbar sets the density of its own view only (F76).

Since ADR-0031 D5 (2026-10-27, built provisionally, awaiting acceptance) the settings are
the person's own, not only for viewing: `personal_memory_policy` (`keep`; `confirm`;
`off`, the default for new accounts and absent settings since D-4, 30 Oct) decides whether
their agents may save memories and what becomes of them. Johannes
asked for memory permissions "in user settings", which DMW Grilling read as "a config for
the user themselves under profile" (decisions-frontend.md, 17bddb1b). It replaces the
personal half of the project's agent memory policy; since J-01 (a) (29 Oct) every memory is
personal, and the project's half is gone. Module C reads it through its `MemoryPermissions`
port for turn preparation, route options and each save.

Tests: `tests/accounts/test_user_preferences.py`,
`tests/api/routes/accounts/test_preferences_routes.py`.

## Permission history (Q-67)

Earlier approvals keep counting after a curator assignment is removed. A records every
grant and revocation as an immutable event with actor and time, right after the change
(no transactions: a failed second write fails the request and is logged). The pure fold
`permissions_at(project, events, T)` answers who held which role and curation at `T`.
A project group gives View in this history only from the installation's first start with
PRV-173 (its mark, built provisionally); after a rollback and a later redeploy, that first
time still counts.
Memberships and assignments older than the history were reconstructed once, marked
`reconstructed`, by the starts up to the upgrade stop 7957a4150, before its move
([GS-10](#gs-10--the-move-and-the-upgrade-stop)). A review decision stores `reviewer_grants`, the IDs of the reviewer's
covering assignments, so it says what they held then. Routes:
`/api/projects/{id}/permission-history` and `/api/projects/{id}/permissions?at=`.

## Settings: installation, project, personal (F10, 2026-10-26)

Johannes, 26 Oct: permissions belong with the project's settings; he expects a
state-of-the-art permission screen and a way to set defaults. Decided the same evening, as
GitHub and GitLab do it: the installation sets defaults and limits, and each project
chooses within them ([F10](../decisions-frontend.md#f10--permissions-on-screen),
[his words](../sources/johannes-intent-2026-10-26-frontend.md#passing-on-the-download-and-the-permission-split-f2-f10)).
ADR-0028 (accepted, D24) places the merge rules in A with history and a reason per change.

| Level | Who sets it | What |
|---|---|---|
| Installation | administrators, Administration (web-app.md WA-8) | accounts and sign-up approval; who may create projects and how many; whether a creator curates; server keys; ResearchSpace (K-13); the rules new projects start with |
| Project | project administrators, the project's settings (WA-5) | members and roles; curators per item kind; the group new members join; merge rules per kind of change; personal skills in shared Threads; publishing to ResearchSpace (K-13); write-back (F8, not yet) |
| Personal | each user, on their own PC | which tools may run there (D7, D38) and the connector's permission profile; the profile only points there |

### ST-1 · Settings are records with a reason

At the switch to groups as permission sets (accepted 1 Nov 2026): `release_roles` and
`server_key_groups` (project) become group permissions, `members_create_projects` becomes
Everyone's "Create projects", the installation's `server_key_groups` approvals give way to GS-4
(only key managers give the server's keys, with a reason), and `new_member_role` becomes the
default group when adding people (`new_member_group`, 17 Nov 2026, GS-5). Giving a group a permission is a grant, recorded with actor
and time as role and curator grants are; the other rules below keep their reason.
`merge_rules` stays as stored: its columns then read "the author is in the project's
Administrators" and "any other author" (ADR-0028, amendment of 1 Nov 2026).

- A owns both levels. Each change is an immutable record in the permission history (Q-67)
  holding the **whole set afterwards**, the names that changed, the actor, the time and a
  **required reason** (1 to 500 characters, `checked_reason`). The newest record up to a
  time is in force, so the history answers what held then. A change that changes nothing
  is refused (`invalid_value`).
- **Installation** (`installation_settings_changed`): `members_create_projects`,
  `member_project_limit` (none: no limit), `account_limit` (SU-1; 200, left out of a record
  while it holds that default), `creator_curates`, and `new_projects`, the rules
  a new project starts with. The DMW library every project pins is no setting: the
  installation owns it (ADR-0037; "As built: the installation's account and its project"
  below). `new_project_libraries`, the provisional F16 list it replaces, is retired: records
  from then keep it and `new_project_libraries_admitted_by`, read and ignored, and a record's
  `changed` no longer names it. The
  configuration file (`[accounts.member_permissions]`,
  `[accounts.project_defaults]`) only seeds the **first record, at the first start**;
  afterwards it is not read. Action `manage_installation`, administrators only. It holds
  `server_key_groups` too, **dead** since groups as permission sets (permissions revision 3,
  slice 4, 2 Nov 2026): the installation groups account administrators approved for the
  server's paid API keys (Q-SK-1) before GS-4. Every record still carries it, copied forward
  unchanged; nothing decides by it. Whether it stops being written is a store-format
  decision, Johannes's. And `new_account_groups`, the installation groups new accounts join
  (F133, GP-3).
- **Project** (`project_settings_changed`): `new_member_group` (GS-5: the project's own group
  Add people and a new join link start at; none, the project's Readers; never set in the
  installation's `new_projects`, since a new project's groups are made after its first rules;
  records from before it read none), the **dead** `new_member_role` (kept as stored, copied
  forward), `merge_rules` (ADR-0028-D3: kind of change × the author's role →
  `allowed`, `only_without_other_curator`, `only_when_alone`, `never`; the shipped defaults
  are ADR-0028's as amended on 14 Dec: `allowed` in every row a merge reads), `personal_skills_in_shared_threads` (J-2, default allowed) and
  `publish_to_researchspace` (F5, default off; module D reads it through its port and
  applies it, knowledge-data.md K-13) and `pinning_projects` (JD-2, default off: if the
  project is a library, the projects that may pin it; off, every project may), the **dead**
  `release_roles` (F17) and `server_key_groups` (MA-C4): since groups as permission sets, a
  group's own permissions decide who makes releases and who uses the server's keys
  (permissions revision 3, slice 4, 2 Nov 2026). Every record still carries both, copied
  forward unchanged; nothing decides by them, and whether they stop being written is a
  store-format decision, Johannes's. And `installation_merges_system_changes` (MA-C1,
  Johannes 2026-10-28: "accepted as default and configurable in permissions"; built
  provisionally: the installation merges the system change it proposes here, such as the
  move to a new DMW process ontology release; off, the change stays open for the project's
  curators and the project waits for it; the DMW project itself always merges; default on,
  from `[accounts.project_defaults]`, and older records read as on). And
  `large_batch_pilot_above` (R10, workflows.md; default off): above this many plannable
  documents a batch plan needs a released content version and a pilot; switching it on in
  the Rules tab sets `LARGE_BATCH_PILOT_ABOVE_WHEN_ON` (5), the server's one value for it.
  Module C reads it through its port `LargeBatchRule`. It is stored only while on, and named in
  a record's `changed` only by a change of it, so a project that never switched it on keeps
  records an older release reads (rollback); a project that did cannot be read by one. A change
  publishes `ProjectRulesChanged`. A new
  project's **first record copies the installation's `new_projects`** at creation, so a later
  change to the defaults leaves existing projects alone. Projects older than rules get that
  record once at start-up (no actor). Action `manage_project_settings`, project
  administrators and account administrators.
- Routes: `GET`/`PUT /api/projects/{id}/settings` (the rules, who changed each last, and the
  installation's settings read-only; `PUT` with `rules` and `reason`), and `GET`/`PUT
  /api/accounts/installation-settings` (the records, newest last; `PUT` with `settings` and
  `reason`).
- Rules › Rule history shows who changed each rule last and, on one line, the rules still at
  the installation's defaults; it differs on purpose from the History tab's first rules entry,
  which lists every rule the project's creation set.
- The project's permission history (Q-67) names what each rules record changed (walk 4, 17 Nov
  2026): its event carries the whole set it set (`rules_after`), the set of the record before
  it (`rules_before`, none for the project's first) and the groups those name by their names
  at the record's time, from the project's own group events (`rule_groups`); nothing new is
  stored. The web shows each changed rule "from → to", the first record only the value it
  set; a group with no name in that history reads by today's name, said so. A page reads
  no more than it needs, never the history: with a rules record, one read of the rules record
  before its first (index `project_change_order`), and for each rules record one read per
  group its rules name, that group's last recorded name by then (index
  `project_group_named_order`, of events that recorded a name); each read examines one event.
  Without one, nothing more. An event that records no name, such as a join link revoked after
  its group, leaves the last name recorded. Rules the screens hide (web `shownRules.ts`) are
  named nowhere, and a record that changed only those makes no line. Of `merge_rules`, the
  screens show the rows a merge reads (`process`, `data_model`, `executable`, `governance`);
  `editorial`, which never restricts a curator, and `corpus` and `knowledge_data`, which
  `change_class` never yields, stay hidden.

### ST-2 · What is applied today, and the seams

- **Who may create projects and how many** are read from the newest installation record
  for every check (`AccessControl` asks only for installation questions;
  `ProjectService.create` for the limit and `creator_curates`).
- **Merge rules.** Every row of `merge_rules` is applied (ADR-0028-D1 to D3; built
  9 Dec 2026, which closed this seam; until then only the `executable` row was). Module B
  classes each touched item with `change_class` (ADR-0028-D2; both sides of the diff count).
  A answers `second_reviewer_rule(project)`: for each author and item, whether their own
  coverage of that item needs a second reviewer, from its class's row in their column; the
  routine classes (`editorial`, `process`) never restrict a curator's own coverage, since the
  `process` row decides only own work (below). A member of the project's Administrators group is in the project administrator
  column, everyone else in the contributor one (ADR-0028-D3). `only_when_alone` counts the
  people with View in the project; `only_without_other_curator` asks per item whether
  another member curates it, as the own-work rule does. Each row also decides own work, an
  author's change to an item they don't curate (ADR-0028 amendments of 25 Nov and 14 Dec): A
  answers `own_work_rule(project)` per author, class and item, from that class's row in the
  author's column (the `process` row for a routine class) and whether someone else curates the
  item; an item-specific curator assignment held by someone else keeps the item for them
  whatever the row says. Since 14 Dec every row a merge reads defaults to `allowed` (Johannes,
  14 Dec 13:18, verbatim: "Everyone must be able  to create their tools and sahre them within
  a project, the people in the project are trusted and maintainaers can share it and people can
  take tools as wished, curation is a necessary exactra setting for projects that don#T trust
  their memebers, we don't want these blockers!"; 13:20: "So no we do not want the extra
  approve step, i think i said that now so many times that i am sick and tireed of having to
  repeat it over and over we want frictionless working environments, people can aleady set
  usage of their PC and select that they opt in and out of tools under their preferences i
  assume"). A project that wants review sets a row to `only_without_other_curator`,
  `only_when_alone` or `never`. One-time start-up steps moved existing projects and the
  installation's defaults for new projects, column by column, where nobody set the row by
  hand: `process` on 25 Nov (G, `permission_defaults_2026_11_25`); `data_model`,
  `executable` and `governance` on 14 Dec (`permission_defaults_2026_12_14`). Each logs, per
  row, how many projects it moved and how many keep a value set by hand. Two protections stay
  as they are: the installation needs no second reviewer only in its own project "DMW"
  (ADR-0037 D1), and whether a tool runs on a person's PC is that person's setting for the PC
  (New tool versions, Automatic by default; a version they declined stays declined;
  connector.md TA-3). The API hands B that answer, and B asks it of every
  author whose coverage it counts, the merger and a loader's merge included; a system change
  the installation merges (MA-C1) asks no author. A refused merge names the items and their
  class (`second_reviewer_kinds`). This replaces the installation's former
  `[content.reviews] executable_items_require_second_reviewer`.
- **Library pins** (JD-2, [statement](../sources/johannes-intent-2026-10-26.md#docker-build-cache-jd-1-jd-2-jd-3-and-gta-access)). A answers
  `require_pinnable(principal, project, libraries)`: the principal reads each library, and
  its `pinning_projects` admits the project; otherwise `permission_denied`
  (`details.rule: pinning_projects` when the list refuses). The content admissions ask it
  through edit planning, for the pins an edit adds or moves only (process-governance.md,
  As built), so pins in place keep working when the list or a member's access changes. The installation's `new_projects`
  carries the rule too; switched on there, a new project starts with an empty list. The
  configuration file has no key for it: a list names projects, and the first start has none.
- **Personal skills in shared Threads** is stored and shown; SK-4 reads it once personal
  skills exist.
- **Publishing to ResearchSpace** is module D's setting (K-13, package `fe-release`), shown in
  the project's Rules section. **Open:** ADR-0028's rule says one owner for project
  settings; whether D's switch moves into A's records is for the orchestrator to decide.
- **Write-back** (F8) is listed, greyed out, until F6's outside connection exists; nothing
  is stored for it.

### ST-3 · The permission history, readable

- Item kinds show their translated names, never their internal keys; a single-item scope
  says "one item of the kind …", never the item's ID. Rule records say which rules changed
  and why; a project's first record says it came from the installation's defaults.
- **One line for one act.** The history keeps one event per curator assignment, because
  `permissions_at` and later revocations need each one. The web app shows consecutive
  kind-wide `curation_granted` events for the same person by the same actor within a minute
  as one line, "became curator of every item of 14 kinds", with the kinds beneath, for old
  records as well as new ones.

## Groups as permission sets (permissions revision 3)

Accepted by Johannes on 1 Nov 2026 ("signing off the recommendationd on perm changes";
[his words](../sources/johannes-intent-2026-10-26.md)), with PD-3 (b). His asks: "where do i
set permissions for what all members in a certai ngroup get and priority of groupos who is over
who … at least as gooed as discords permission ssstem, but preferably better than teamspeaks";
"as simple and intuitive as possible, The less actions it needs to get what you want the
better". The design, with its research and screens, is in the redesign record (permissions
revision 3, R3-0 to R3-10). It replaces the roles, the role grants of groups (GR-3), group
curation (GP-1), the release rule (F17) and the server-key rule (MA-C4). Module A switched to
`assess` in slice 2 ([GS-11](#gs-11--the-state-of-the-build)); the sections on those below say
what applied before.

**The rule** (on screen once per list): people may do whatever any of their groups allows;
the order only decides who manages whom: managers manage the groups below their highest one.
Discord's own documentation says a role's position does not decide permissions either; here
nothing denies, so nothing needs resolving.

### GS-1 · Groups, scopes and inclusion

- An **installation group** holds installation permissions, and project permissions that
  apply in every project that includes it. It may sit inside another installation group;
  its members are members of the one around it (GR-2).
- A **project group** holds project permissions in its project, and always View there, fixed
  (#334; built provisionally, awaiting acceptance, PRV-173).
- A project **includes** an installation group by placing it in its list. It may switch each
  of the group's grants on or off there (PD-3 (b): "as in the installation", "on here",
  "off here"). An override changes only that group's part; a person's other groups still add
  theirs.
- **System groups:** the installation's **Administrators** (pinned on top; every installation
  permission, and in every project what account administrators may today: read and clone
  without comment, manage people and groups, rules, delete; no content work, Q-29) and
  **Everyone** (pinned last; every active account, without membership records); and each
  project's **Administrators** (pinned on top; View, See others' Runs, Propose, Manage people
  and groups, Change rules and Delete fixed, so nobody locks a project; Releases switchable).

### GS-2 · Permissions

Fourteen, each covering actions of the one check (`PERMISSION_ACTIONS`); every `Action`
needs exactly one, except `report_problem`, which every signed-in person may take.

| Permission | Actions |
|---|---|
| View, comment and clone | `read_project`, `comment`, `read_repository` |
| See others' Runs | `read_others_runs` |
| Propose changes | `propose_change`, `push_repository` |
| Curate, per item kind | `review_change` |
| Make and publish releases | `make_release` |
| Run agents on the server's API keys | `use_server_keys` |
| Manage people and groups below one's highest group | `manage_members`, `manage_curators` |
| Change the project's rules | `manage_project_settings` |
| Delete the project | `delete_project` |
| Create projects | `create_project` |
| Manage accounts and groups below one's highest group | `manage_accounts` |
| Manage server keys and budgets | `manage_server_keys` |
| Change installation settings | `manage_installation` |
| Restore and purge deleted projects | `manage_deleted_projects` |

Every project permission counts only for someone who may view the project, as reviewing
needed a role before. Whoever is in one of a project's own groups may view it; an included
installation group gives View only as its inclusion says (built provisionally, awaiting
acceptance, PRV-173). Item curators (one person, one item) stay as they are (FR-ACCESS-3).

**See others' Runs** (built provisionally, awaiting acceptance; Johannes, 9 Dec 16:02: "we
also need thread visibility controls for subannotators so that they can't see the threads of
each other"). Every starter group holds it, Curators too, as they review others' work. A
start once gave it to every existing group that gives View, to every Curators group and to
every inclusion that switches View on (`see_others_runs_2026_12_09`), so nothing changed where nobody switches it off. Without it, a
person reads only the Runs they started, host or wrote in: in the list, search, forks, batches,
the kept HTML pages, the live socket, the agent's tools and a start's bound outputs (module
C's `RunVisibility`). The installation's Administrators and a project's Administrators group
read every Run whatever the other groups say.

### GS-3 · The order and who manages whom

- One list per scope; a drag rewrites the whole list against its revision.
- Managing a group needs the scope's manage permission and the group strictly below one's
  highest group in that list; the installation's Administrators stand above every list.
  Nobody manages their own highest group, except that Administrators manage Administrators.
- A child group sits right below its parent and moves with it. Disabling an account, or
  taking someone out of a group, needs their highest group below one's own.
- Kept before every write that could break them: an active installation Administrator, and a
  direct active member of each project's Administrators.

### GS-4 · Grant authority

Every change that could give anyone a permission (a group's grants, a member, nesting, an
inclusion, an invitation sent or accepted, a request granted) passes one check over its
effective delta, nesting included. Curate is given by whoever may manage the group; the
server's keys only by holders of "Manage server keys and budgets", with a reason (spending,
Q-SK-1), after which the group's managers choose its members (Johannes, 28 Oct: "users that
were added in the project settings to a group of people who are allowed to use paid server
tokens"); every other permission only by someone who holds it in that scope.

### GS-5 · Starter groups

Every project starts with Administrators, Curators (Curate every kind, See others' Runs, and
View as every project group gives it; built provisionally, awaiting acceptance, PRV-173),
Contributors (View, Propose) and Readers (View); the former roles map onto them
(`ROLE_PRESETS`). The creator joins Administrators, and Curators where `creator_curates` is
set. "Default group when adding people" replaces `new_member_role`: the project's rule
`new_member_group` (ST-1), changed with a reason on the project's Access page. Johannes, 17 Nov
09:07: "I think those should be comfigurable by the project, i mean join links being reader by
default makese sense b4 any adjustments, but you create them from within a group most of the
times". Until the project chooses a group, and again once its chosen group is deleted, new
members join its Readers. The stored rule may keep naming the deleted group, and the deletion
writes nothing more: one policy reads it as Readers, for the rules in force once the group's
row is gone, the one truth that it exists, and for the History from its recorded removal on,
which is final there. The History says so at the removal and reads the rule's next change from
Readers (the orchestrator and Sol, 18 and 19 Nov).
One rule presets both Add people and a new join link. Both start
only at a group the maker may give a newcomer, as the server lists for an invitation (GS-7,
GS-4), else at the least powerful such group. The rule shows on the Access page to whoever sees
it, editable by whoever may change the project's rules, people managers or not; to the others
with what they lack (GS-8). It is edited there only; the Rules tab says where.

### GS-6 · One decision, with its reason

`assess(subject, action, resource, …)` (`domain/assessment.py`) is the one pure decision:
allowed, with the groups or the source that allow it; or refused, by a block (a project that
isn't active, DMW's own project, one that can't be deleted) or for the grant that is missing.
It checks in `can()`'s order. Module A serves it as the shared decision shape
`{action, allowed, refusal}` (SOT-02, D-1), so the access panel, every refusal and "Ask for
access" read one answer.

### GS-7 · Invitations from a group

Johannes, 1 Nov: "you need to be ble to invite people from a permission setting context so
they get autoassigned that permission group so they won't need approval obviously, if they
were invited". An invitation is made from a group or names groups; accepting puts the person
in them at once, and the account is active when the email is confirmed where mail is
delivered, or at acceptance where it isn't. Who may invite into a group: whoever may manage
it, checked when sent and again when accepted.

As built (slice 3): the invitation names its groups and carries their project, one at most.
Inviting into a project needs managing its people; an administrator, an invitation into no
project or into an installation group needs managing accounts. No invited account waits for
an administrator (PD-1). New invitations name no role; stored ones keep theirs and join its
starter group. `new_member_role` leaves the rules, its stored value carried over.

A project's list (`GET /api/accounts/invitations?project_id=`) holds only the invitations still
open into it; the installation's list keeps every state. Each row says whether its reader may
revoke it (`revocable`, by the check revoking runs): one that also carries an installation group
or makes an administrator needs managing accounts. Project › Access lists them for whoever manages
the project's people. A person's panel there lists the items they curate one by one; whoever may
manage curators adds one from the project's library or takes one back.

### GS-7a · Join links

Tester comment #192.2 asked for a shareable link to join a project. Johannes, 13 Nov: "Yes, we
should have sth like github here for managing those too to be able to revoke later", in answer
to the recommendation "an expiring, revocable, use-limited group link".

As built (provisional, `JoinLinkService`): whoever manages a project's people makes a link into
one of its own groups they may give, as an invitation into it needs (`InvitationAuthority`),
holding one hour to 90 days for 1 to 1000 people. The secret (`dmwj_`) is shown once and stored
as its SHA-256. Project › Access lists the project's links with the group, maker, time made, uses
and expiry; revoking one ends it at once. The link's page is `/join#secret=…`: the secret sits in
the fragment, which no server or referrer sees, leaves the address bar when the page opens, and
travels only in request bodies; while its holder signs in or registers the page keeps it in
memory, and only the way back (`/join`) goes through the routing state, which sign-in and
registration carry on. A deleted project's link says nothing it offered.

Joining is ordered as accepting an invitation is, since MongoDB runs without transactions: the
checks, then one commit point, then the membership. An account that used the link before is
refused, whatever its membership, so a person a manager took out stays out. The checks are those
of putting a person in (`GroupMemberService.check_addition`), by the maker as their account and
rights are then. The commit point is one conditional write on the link that adds the account to
those who used it and counts its use, only while the link is unrevoked, unexpired, below its
limit and the account has not used it. Revoking writes the same document, so whichever comes
first wins; of two people at the limit one gets in, and one account takes one use. Then the
membership is written. Only the request that committed may give the use back, and only on a
definite non-write (the person was put in meanwhile); a write that fails may have landed, so its
use stays spent and the failure is logged. Any link not revoked yet can be revoked, used up or
expired too; the Access page offers it for an active or used-up link, since a use given back
makes a used-up link admit again, and not for an expired one, which never does. So a link gives
nothing its group and its maker could not.

Known limits: a crash between the commit and the membership leaves the use spent and the person
outside the group, and a manager adds them by hand or makes a new link; the commit compares the
expiry with the time read just before its write, so a join whose write lands a few milliseconds
after the expiry is accepted.

Accepted limits of accounts as a whole (Johannes to note): the maker's rights are read just
before the commit, not inside it, the gap every addition in accounts has without transactions;
and a history write can fail after the change it records.

Signed out, the page offers sign-in or registration where the installation allows it, both of
which come back to it, through an account that waits for confirmation or approval too.
Previewing and joining take the sign-in backoff per client address, with its settings but
counts of their own, so failed sign-ins and failed lookups do not add up: an unknown secret, a
revoked, expired or used-up link and a refused join count; admissions don't, nor does a valid
link's refusal only because this account used it or is in the group already. The web container
gives the two routes their own request bucket, apart from sign-in's, with room for a seminar
room of thirty previewing and joining from one shared address; the web app tries a preview or
join the web container refused as busy again by itself after a short pause, saying so, since that
refusal never reached the server. It never retries the server's lock, which would spend its
holder's tries by itself: the page says the address is locked after too many links that did not
work, and in how many minutes to open the link again. The page asks about a link once per
opening (`useLoad` with `once`): a change of language does not ask again, nor does a lookup that got
no answer until the person presses Try again, and leaving the page stops one still waiting. A link that does not work, an address
without one and the lock each have the page's own words and a way onward (sign-in, or the
projects when signed in), with no request ID. A new link starts at the group new members join
(GS-5), or at the group whose screen it is made from, which lists that group's own links with
Revoke as the Access page does; where its maker may not give that group,
at the least powerful group they may give. It says what joining through it gives. The link's dialog and its
page, like an invitation's page, name what it gives by the permissions' full names, a line each;
the page has them from the preview, worked out as an invitation's offer is (F133). The issued
link says apart the group it joins, how many people it admits and when the link expires, and a
link's row how many of its places are used (a use can stay spent without a membership, so not
"people joined") and the same expiry: the membership itself does not end then. Joined, or in the group already, the page says so once, naming the group and the project,
with the project to open. The groups offered to an
invitation or a link are only those whose permissions their maker may give, as sending checks; links and the join page
name DMW's own groups as the group list does. Making and revoking a link are
`join_link_made` and `join_link_revoked` in the permission history, by the group's identity even
once it is removed; each use is a `group_member_added` naming the link.

### GS-8 · Asking for access

Johannes, 1 Nov: "one unified way … turned on/off as a feature by just switching a single
boolean". One decision (`assess`), one refusal shape, one shared screen component, one place
for requests (granting adds the person to a group), one installation setting. A refusal shows
group and people names only to someone who may already read the project.

As built (slice 3, server):

- **One refusal shape.** Module A's decisions are the kernel's `ActionDecision` (`AccessAction`):
  a block is A's own code (`project_not_active`, `not_deletable`, `dmw_core`, concern `state`),
  a missing grant the kernel's `missing_permission` (concern `viewer`) with A's remedy
  `{needs, holders, holder_groups, deciders, can_request}`. Module C's two permission codes
  became `missing_permission` too, with the remedy A names for each follower.
  `holder_groups` names the groups of `holders`, in the same order, each with which of DMW's
  own groups it is (`system`), so a refusal names those in the reader's language (walk 4,
  17 Nov 2026); `holders`, the stored names alone, stays for web builds older than it.
- **The remedy** (`domain/access_remedies.py`): the groups of the scope that give the grant,
  the installation's Administrators and Everyone aside, and who may put the person into one,
  by the checks of adding a member: the scope's manage permission, the rank and the grant
  authority. The project's own people are named before the installation's administrators,
  who are named only where nobody in the project may. Names go only to someone who reads the
  project; an installation permission names nobody. `can_request` needs the setting and
  someone who could grant it.
- **Where it is served.** A refused `require` carries `{action, resource_kind, refusal,
  concern, remedy}`; the project overview and the session carry `decisions` beside
  `permitted_actions`, which stays until the web asks the decisions.
- **Requests** (`services/access_requests/`, `/api/accounts/access-requests`): ask (only what
  one lacks, only View in a project one can't read, only what someone could grant), one's own,
  the ones one may grant with the groups each could go through (the one adding least first,
  of equal ones the lower in the list), grant (through `add_member`, so every check of adding
  a member holds), decline, withdraw. A request waits 30 days (built provisionally). A purge
  removes a project's requests.
- **The switch**: the installation setting `access_requests`, on by default and in records made
  before it existed (PV3-5). Off, a refusal still says what is missing and who decides, and
  waiting requests can still be decided.

### GS-9 · Stored records

`accounts_group_permissions`, `accounts_group_inclusions`, `accounts_group_orders` and
`accounts_permission_migrations` ([Owns](#owns)). Groups and their members stay in
`accounts_groups` and `accounts_group_members`; the groups the migration makes are ordinary
records there.

### GS-10 · The move and the upgrade stop

**The move (slices 1 to 3, in 7957a4150).** Its start mapped every grant of the roles exactly:
a membership to the project's starter group of that role; own curation to Curators or to a
group curating exactly those kinds; a group's role and curation to a project group's grants or
an included installation group's "on here" overrides; release roles closed upwards to Releases
on the groups holding them, any other set to a group of today's releasers; approved server-key
groups to that permission there; account administrators to Administrators, and "members create
projects" to Everyone's "Create projects". It only added records, each with an identifier
derived from what it stands for. Before writing, it asked the check over roles and `assess`
every question for every account and refused to start if any answer differed. The live
database moved on 1 Nov 2026 at 7957a4150, after a read-only dry run of the same comparison:
7,066 questions, none answered differently.

**The upgrade stop (slice 4).** Later releases carry neither the mapping nor the check over
roles: 7957a4150 is a required upgrade stop, as GitLab's are. Module A's one-time preparation
asks `InstallationStart` (`services/permission_groups/installation_start.py`) first, before
anything is written:

- the move recorded (`accounts_permission_migrations`, `permission_groups_r3`): nothing to do;
- no person's account and no project: a first start. Once the installation's account exists,
  it makes the installation's Administrators (every installation permission) on top and
  Everyone ("Create projects" where `[accounts.member_permissions] create_projects` says so)
  last, with the identifiers the move gave them (`domain/installation_groups.py`), records
  them in the history and records the move. A start stopped part way is finished by the next;
- anything else is a database from before the move that never moved: the start refuses,
  failing closed, and names 7957a4150 as the release to start on it once first
  ([deploy.md D-9](../deploy.md#d-9--backups-upgrades-and-rollback)).

The old records (own memberships, group roles, group curation) stay as stored and decide
nothing; a project's purge removes them. The starts up to 7957a4150 reconstructed the
permission history from them where it had none; later starts no longer do, since every
database they accept has moved or holds no one's work.

### GS-11 · The state of the build

Built in slices on `wt/permissions-r3`. Slice 1: the stored model, `assess`, the migration, its
proof and the dry run.

Slice 2, the switch:

- **Start-up.** Module A's one-time preparation (`services/start_up.py`) makes the
  installation's account, then applies the move. The move compares first and writes nothing
  if any answer would differ: the server then refuses to start, failing closed. It records
  every group, member and inclusion it made as history events, each once.
- **Decisions.** `AccessControl` answers every check with `assess`; `permitted_actions` and
  the review decision's covering grants (Q-67) come from it. The project list is the
  projects one's groups let one view; administrators see every active project.
- **Changes** (`services/permission_groups/`): groups, members, each scope's order (written
  whole against its revision) and inclusions with overrides, behind one guard. The guard asks
  the scope's manage permission, the rank (GS-3), then the grant check over the effective
  delta (GS-4), then the invariants. A new project gets its starter groups; an invitation's
  role is its starter group, joined on accepting. The routes: `GET /api/accounts/groups`,
  `GET /api/projects/{p}/access`, `GET …/access/people/{u}`, `PUT …/access/order`, `PUT`/`DELETE
  …/access/included/{g}`, `POST /api/projects/{p}/groups` and `/api/accounts/groups`, and per
  group `PUT`/`DELETE /api/accounts/groups/{g}`, `PUT …/grants`, `POST`/`DELETE …/members`,
  `POST …/member-suggestions` (accounts to put in, for the group's managers, its members left
  out). `GET /api/projects/{p}/reviewers?item_kind=…&item_id=…` says who may review one item
  now, from the permission check, for "ask someone".
- **Access changes are told** (SOT-01c, the orchestrator's decision of 1 Nov): after every
  write that can change what someone may do in a project, module A publishes the kernel event
  `ProjectAccessChanged` with who (`user_ids`, None for everyone), where (`project_ids`, None
  for every project) and when. Module C asks the permission check again and ends the
  in-flight turns of whoever may no longer work there. The writes that publish it are a group's
  grants, members, nesting or removal, an inclusion or its overrides, an administrator's
  role, a disabled or rejected account, and a project adopted as DMW's own. Its shape is built
  provisionally and agreed with the quality lead, who builds C's side.
- **Choices made in the build** (provisional, reversible):
  - The installation's Administrators are the accounts whose role is administrator. That role
    stays the one owner, which sessions carry. Putting someone into or out of the group
    changes it. Everyone and Administrators take no groups inside them.
  - Records of the old model stay stored and decide nothing: own memberships, group roles,
    group curation and kind-wide assignments. Item curators stay.
  - The release rule, the server-key rule, the installation's approvals and "members create
    projects" leave the forms and the API. Their stored values are carried over unchanged, for
    the move's proof only. `new_member_role` remains as the default starter group for
    invitations until invitations from a group (GS-7) replace it.
  - A group isn't made with the server's keys on; that takes a change with a reason. The
    installation's own account doesn't count as the active administrator the installation
    keeps.
  - `permissions_at` answers from the group events after the move and from the role events
    before it. Both give each person's grants.
- **Removed** with the switch: `GroupService` and its routes, `GroupAccess` outside the
  proof, the people fold (`holdings.py`, `project_access.py`), and the member routes and
  bodies. The member service keeps only account suggestions; the old check moved to
  `domain/legacy_permissions.py` and `services/legacy/`.

Slice 3: invitations from a group ([GS-7](#gs-7--invitations-from-a-group)) and asking for
access ([GS-8](#gs-8--asking-for-access)), as built above; their screens follow.

Slice 4, the clean-up: the check over roles (`domain/legacy_permissions.py`,
`services/legacy/`), the mapping and its proof (`PermissionMigration`, `domain/permission_migration.py`,
`domain/permission_mapping.py`) and `dmw-permission-groups-dry-run` are gone, with the old
records' writers and readers that only they used. The start's safety is the upgrade stop
([GS-10](#gs-10--the-move-and-the-upgrade-stop)), decided by the slice's builder on the
evidence that the live database moved and no other installation from before exists outside
DMW's own sandboxes (built provisionally).

## Groups (F18, built provisionally, awaiting acceptance)

Superseded by [Groups as permission sets](#groups-as-permission-sets-permissions-revision-3)
since the switch (slice 2): roles given to groups became inclusions and project groups' grants.
The routes below are gone.

Johannes, 27 Oct: groups that users fall into, set up once, so permissions are not given
person by person; administrators create groups for the installation and a project gives a
group a role, curation or merge rule, as GitHub teams do; groups can have several levels
within the installation, and there can be groups for certain projects
([F18](../decisions-frontend.md#f18--permission-groups),
[his words](../sources/johannes-intent-2026-10-27-frontend.md#answers-breadcrumb-versions-search-navigation-buttons-library-capabilities-chat-insertions-release-permission-groups-the-split-brain-fix-f17-to-f40)).
ADR-0028 (accepted, D24) already names groups as a source of who may merge. It decides who
may act, so it is built provisionally (`rule:provisional-builds`).

- **GR-1 · Two scopes.** An **installation group** belongs to the installation; it may sit
  inside another installation group, at any depth, never inside itself or a group it
  contains. A **project group** belongs to one project and nests in nothing. Names are 1 to
  100 characters, unique per scope regardless of case (`accounts_groups`, index
  `scope_name_unique`).
- **GR-2 · Membership passes outwards.** A person put into a group is a member of every
  group it sits in (`accounts_group_members`), as GitHub's nested teams: a role given to a
  group reaches the groups inside it.
- **GR-3 · A project gives a group a role** (`accounts_group_grants`: one role per project
  and group). A project group is given roles in its own project only. In a project a person
  holds the **strongest role** that their own membership or any of their groups is given
  (`strongest_role`, reader < contributor < project administrator). `AccessControl` asks
  `GroupAccess`, the one reader of what groups grant, for every project question; the
  project list, and the member count that the merge rules' "only when alone" reads, include
  people reached through groups. The merge rules follow the role (ADR-0028's columns are
  roles), so a group's merge rule is its role.
- **GR-4 · Who manages.** Installation groups and their members: administrators
  (`manage_accounts`). A project's own groups, their members, and which groups hold which
  role in it: those who manage the project's members (`manage_members`). Anyone who reads
  the project sees its groups and whom their roles reach.
- **GR-5 · History.** Giving, changing and taking a group's role are recorded in the
  project's permission history (`group_role_granted`, `group_role_changed`,
  `group_role_revoked`, with the group's name then). Deleting a group takes its roles
  first, so each is recorded; a group with groups inside it is not deleted.
- **GR-6 · Seams (not built).**
  - Who is in a group is current state only; its changes have no history yet. So
    `permissions_at` replays people's own roles and curations, and what groups held is
    in the group events.
  - The last project administrator rule (F12) counts own memberships only, so a project
    never depends on a group for its administrator.
  - Group curation and the people list: see "As built: groups as the permission setup".
- Routes: `GET`/`POST /api/accounts/groups`, `PUT`/`DELETE /api/accounts/groups/{g}`,
  `POST /api/accounts/groups/{g}/members`, `DELETE …/members/{u}`; `GET`/`POST
  /api/projects/{p}/groups`, `GET /api/projects/{p}/grantable-groups`, `PUT`/`DELETE
  /api/projects/{p}/groups/{g}/role`, `PUT /api/projects/{p}/groups/{g}/curation`. Web:
  Administration › Groups, and Groups in the project's settings below its people.

## As built: groups as the permission setup (F133, built provisionally, awaiting acceptance)

Superseded since the switch (slice 2) by [Groups as permission sets](#groups-as-permission-sets-permissions-revision-3):
group curation becomes the Curate permission (GS-2), default groups become Everyone and each
group's "new accounts join" flag, and invitations follow GS-7.

Johannes, 30 Oct (W22-D2): "get people to be able to be curator", "new users to be put in a
default group", "invite people from a specific permissions setup … then you don't need to
approve them anymore". Shape A, accepted by the orchestrator on 31 Oct with PP-D1 to PP-D6:
groups are the permission setup, as GitHub's invitations with teams, Keycloak's and
Atlassian's default groups and GitLab's members list with each role's source. Named presets
were rejected: a second record that drifts from what people hold.

- **GP-1 · Group curation** (closes GR-6's curation seam, as F18 decided). A project lets a
  group curate item kinds, kind-wide (`GroupCuration`, `manage_curators`; none takes it). It
  reaches the same people as the group's role, and grants no access by itself.
  `AccessControl` adds the group's kinds to a member's curation scopes, so `can` is
  unchanged. `covering_grants` returns own assignment IDs and `group:<group id>:<kind>`;
  module B stores them as before. `curators.kind_curators` (the process graph's curators and
  the source push's maintainers) reads the same holdings (`holdings_in`), so every reader of
  "who curates this kind" agrees with `can`. History: `group_curation_changed` with the
  group's name and its kinds afterwards; deleting a group records an empty set; a purge
  erases them.
- **GP-2 · People with access.** `members.people_with_access` (`GET /api/projects/{p}/access`,
  `read_project`): everyone with a role, own or through a group, with the strongest role,
  their own role, the groups that give a role or curation, the kinds they curate, and their
  project actions now, from `permitted_actions` per person; an account that isn't active keeps
  its holdings, shows its state (a pending one what it waits for, `AccountOnboarding.waits_for`)
  and has no actions. The web app shows it as it is, and the
  settings page reads it again after every change of roles, groups, curation or rules.
  `GET …/members` stays for the other readers.
- **GP-3 · Default groups.** The installation setting `new_account_groups` (installation
  groups only, `installation_group`; none at the first start and in older records).
  `AccountOnboarding.join_groups` puts an account into them, and into its invitation's groups,
  just before it first becomes active: on approval, on confirming the email where no approval
  is needed, and on an administrator's invitation accepted without mail. It runs before the
  state is written and skips groups the account is already in, so a failed write leaves the
  account pending and a retry completes it. Enabling a disabled account doesn't; existing
  accounts keep their groups (PP-D3).
- **GP-4 · Invitations carry groups.** `InvitationTerms.groups`: installation groups from an
  account administrator, the invited project's own groups from whoever manages its members
  (`invitation_group`); `GET /api/accounts/invitations/groups?project_id=` lists exactly the
  groups the caller may name, for both invitation forms. `POST /api/accounts/invitations/preview`
  shows the token's holder who invited them and what they get: what they will hold in the
  invited project, by the people list's fold (`holding_offered`: the role, the groups it comes
  through, the kinds curated), and every group they join, the default ones included
  (`AccountOnboarding.groups_to_join`, which `join_groups` also uses; F133-T1, built
  provisionally). Its holder isn't signed in, so the route adds the process ontology's words for
  the kinds they will curate, and no others (`kind_words`, from the packaged ontology), and the
  page names those kinds as everywhere else. A finished invitation (accepted, revoked, expired)
  tells its holder only its state, nothing it offered. The listing and the pending accounts carry the invitation's terms by
  name, with `needs_approval` from `AccountOnboarding`.
- **GP-5 · Invitations that approve** (PP-D1, PP-D2). An account administrator's invitation
  stores `approves_account`. Where mail is delivered, confirming the email activates the
  account (`verify_email_open`) and no review mail goes out; where none is, accepting
  activates it (`approve_unverified`, the inviter as actor). A project administrator's
  invitation follows the installation's approval policy, as a sign-up does (M-7): where
  `sign_up.approval` requires approval, its account waits for an administrator.
- **GP-6 · What an account waits for.** `AccountWait` (`confirm_email`,
  `confirm_email_then_approval`, `approval`), from `AccountOnboarding.waits_for`: in the
  login refusal's `details.waits_for`, the acceptance response, the pending list, the list of
  all accounts and the project's people list (`wait_of` where any account is listed). Approving
  is offered only where it is the administrator's turn.
- **Accounts table without projects** (F133-T2, provisional). The design's Projects column on
  Administration › Accounts is not built: each project's People table says who holds what there,
  as GitHub's organisation people list shows roles and teams, not repositories.
- **Stored data:** additive. New optional fields on invitations and installation-settings
  records read as before when missing; one new collection, which the storage step creates with
  its index at start. No record is rewritten and no migration runs
  (`test_the_server_takes_up_a_database_of_records_from_before_by_itself`).
- Tests: `tests/accounts/test_onboarding.py`, `test_group_curation.py`.

## Carry-over

v1's `legacy/dmw/datamodel-workflow/src/datamodel_workflow/auth.py` was read for ideas:
hashed refresh tokens with a TTL index, a CSRF token next to the cookie, and the sign-up
flow and Resend use above (Q-36).


Security follow-up L-3 (2026-10-20): all device-authorization routes share a per-client
address counter. Every admitted attempt counts, including starts, polling, lookups and
decisions. It reuses `accounts.login_throttling`'s address allowance, doubling backoff,
window and bounded storage, in a separate instance from login. Untrusted forwarded
headers cannot choose the address. A throttled request fails before pairing database work.


## As built: the installation's account and its project (ADR-0037, 2026-10-27)

Accepted by Johannes on 27 Oct (ADR-0037 D1 and D5).

- **The installation's account** (`AccountKind.INSTALLATION`, `services/installation.py`) is
  made at its first start: named "DMW", an administrator, active, with the address
  `installation@dmw.invalid` and no password. One exists at most (unique index on `kind`).
  It shows in no user list and no member suggestion; nobody approves, rejects, disables or
  enables it, and no one removes it from its project or changes its role there
  (`permission_denied`, `reason: installation`). It signs in only in the server's process
  (`open_session`, method `installation`, bearer), for the DMW library's load, and the
  session ends when the load does. It takes no credential and acts by none
  (`User.may_hold_credential`, asked wherever one is accepted and before a reset or sign-up
  mail): no reset or sign-up mail, no email link, password, token, paired PC or app
  sign-in, and one stored on it is refused. Reset, sign-up and sign-in answer as for an
  email without an account.
- **The creator's choice** (`Project.starts_with_dmw_library`): whether the creator asked
  for the project to start pinning the DMW library (ADR-0037 D2; a seed asks for an empty
  one). Older records read as true, as projects were made with the start.
- **The DMW project** is the one project marked `installation_owned` (unique index;
  `ProjectBody.installation_owned`). The installation administers it. An installation from
  before ADR-0037 adopts the project that holds the library seed's bindings artifact: it
  marks it, names it "DMW" and adds the installation as a project administrator; who created
  it, its members and its history stay. Otherwise the installation creates it.
- **Read-only for people** (decided by Johannes 2026-10-27, ADR-0037 D5; F62). Access control
  marks a person's access to the DMW project `release_only`: account administrators may read
  the project and clone its repository (`RELEASE_ONLY_ACTIONS`), nothing else; everyone else,
  its adopted members included, may do nothing there. Only the installation writes it.
- **Four eyes** (`second_reviewer_rule`, decided by Johannes 2026-10-27):
  the installation's account is no member when the merge rules count people. It
  merges without a second reviewer only in the DMW project, where it installs the core a
  release ships; in every other project it is no exception.
- **Pinning it** (`require_pinnable`): every project may pin the DMW project's library,
  whatever the caller can read and whatever its `pinning_projects` says (D2). Module A tells
  module B which library no project may unpin (`RequiredLibraries`, content.md).

## As built: deleting a project (F121)

Johannes, 29 Oct: "for admins there needs to be a button to remove it… danger zone… red…
type the project's name", "(and owners of the project)". The design for a database that is
never reset follows GitHub's deleted repositories and GitLab's delayed deletion. Johannes
accepted the three choices on 29 Oct: "Sounds good" (`eda1d9262`): restore remains possible
after 30 days until a purge starts; the state is "gelöscht"/"deleted"; only administrators
restore and purge.

- **Who:** `delete_project`, for the project's administrators and for administrators, from
  the danger zone at the end of the project's settings. The name is typed once more, and the
  server compares it too (`typed_name`, `invalid_value`). Nobody deletes the installation's
  own project: `Project.deletable` is false, and `can()` refuses even the installation.
- **Deleted:** `ProjectState.DELETED`. The project leaves every list and grants nobody
  anything: `can()` is false for every action, and `require` answers `resource_not_found`.
  People, connectors' Git access, agents' tool calls and turns on the server's keys stop
  there, since they all ask `AccessControl`; scoped tokens bound to the project stop
  authenticating, so a running tool can't read sources or upload either. ResearchSpace drops
  its pages (`publishes` is false; A announces `ProjectLifecycleChanged`, and D applies its
  configuration again). Nothing is erased, and a restore brings all of it back. A library
  version another project pins stays readable through that project, as the DMW core's does
  (JD-2): deleting a library never breaks its users; only a purge would, and content's purger
  refuses while it is pinned.
- **Restore period:** the installation setting `deleted_project_restore_days` (1 to 365,
  default 30; older records read the default). The deletion stores `purgeable_from`, so a
  later change moves no date already shown.
- **Restore and purge:** administrators (`manage_deleted_projects`), on Administration →
  Deleted projects. Restoring brings the project back as it was, until it is purged. A purge
  waits for `purgeable_from` and needs the name typed. It first moves the project to
  `purging`, so no restore races the erasing; then each module's `ProjectDataPurger` erases
  what it holds, and A erases its memberships, curators, group grants, the project's groups,
  invitations, scoped tokens and repository bindings. Then `purged`. A purge cut off stays
  `purging` and is finished by purging again; every purger is idempotent.
- **Work nobody asked for:** module C asks A through its `RemovedProjects` port, so a deleted
  project's Threads decide, run and send nothing (the runner's `advance`, the dispatch of
  queued turns, the take-over of built-in turns), and its batch rounds and source-update
  Threads start nothing; all of it waits for a restore. On `ProjectLifecycleChanged` after a
  restore, module C advances the project's live Threads, so a turn that finished meanwhile
  goes on to its next step (a restart's recovery does the same if the event is missed); the
  batch, source-update and dispatch sweeps resume by themselves. Mirrors and workspace pins
  keep refreshing files nobody can open; they skip nothing yet.
- **Durable record:** each move (`ProjectTransition`: event, actor, time) is pushed onto the
  project's record in the same conditional write as the state. A then publishes
  `ProjectLifecycleChanged` and writes the history line at the move's own time; a line that
  failed to write is written at the next start from the record
  (`reconcile_project_lifecycles`, matched by change, actor and time, so never twice).
- **Purgers still to build** (`UNPURGED_PROJECT_DATA` at the composition root; a purge
  refuses with `project_purge_unavailable` before it starts while any is listed, and the
  list only shrinks). Each module provides one idempotent `ProjectDataPurger` that erases,
  through its own records:
  - **C, Threads:** the project's Threads and their entries, turns, claim tokens, agent
    sessions, host offers, connector reports, imports, HTML pages, placements, pin orders,
    last hosts and due presentations; its batches with their items and chunks; its
    memories; their files on disk (frozen scopes, tool uploads).
  - **D, knowledge data:** the project's datasets, versions, exports, extractions, companion
    admissions and ResearchSpace publications, and their graphs in the knowledge store.
  - **B, content:** the project's collections with their Git repositories, mirrors, uploads
    and quarantine; their change sets with checks, conflict checks, reviews, marks,
    requests, subjects, impact decisions and term candidates; comments, issues, item
    locations and search documents. B refuses while another project that isn't purged pins
    one of the project's library versions.
- **What stays:** the project record (name, who deleted and purged it, when) and its
  permission history, append-only as ever: `project_deleted`, `project_restored` and
  `project_purged`, each with its actor.
- **Older records:** a project stored without `state` is active; queries fold a missing state
  into `active`, so no migration writes the live database.
- **Counting:** a member's project limit counts their active projects only.

## As built: installation account approval (M-7, 2026-10-20)

[Johannes's decision](../sources/johannes-intent-2026-10-20.md): the person signs up;
an installation administrator decides whether their account may work.

- State machine: own sign-up creates `pending_verification`; verifying the email moves
  to `pending_approval`; installation approval moves to `active`, rejection to `rejected`.
  Approval cannot bypass verification. With `[accounts.sign_up] approval = "none"`,
  verification moves directly to `active`. Active accounts can still be disabled and enabled.
- Invitations approve membership in the named project. Accepting requires the invitee's
  own password and name, then email verification and the same installation approval.
  Project administrators can invite, but cannot create an active account or approve one.
  Since F133 an account administrator's invitation is the approval (GP-5).
  The first administrator's protected setup is the bootstrap exception. Changed by Johannes
  on 1 Nov 2026 and built with the invitation slice: every invitation is made from a group
  or names groups, and accepting it activates the account and joins them, whoever invited
  ([GS-7](#gs-7--invitations-from-a-group)). Self sign-up keeps the approval above.
- Every account creation and transition is appended to `accounts_permission_events`,
  with previous/new state, actor and time. Installation administrators read these at
  `GET /api/accounts/users/permission-history`. Like project permission events, history
  is a second write without MongoDB transactions: a failed history write fails the request.
- `notify_administrators = true` mails every active installation administrator whose
  profile opt-in is enabled (off for existing and new users). New-registration mail has
  only the person's name, email and `/profile/accounts` link; no credentials or tokens.
  Approval and rejection mail the person through the existing background `EmailSender`.
  `none` sends nothing; `resend` delivers when configured. Without delivery nobody can
  verify an email, so an administrator approves an unverified account directly
  (`approve_unverified`, `pending_verification → active`; the same `approve` action, the
  service picks the event). The service allows it only while the sender is `none`
  (`EmailOutbox.delivers` is false); with `resend` the person must verify first and
  approval of an unverified account is `illegal_state_transition`. The account history
  records it with the administrator as actor. Built provisionally, awaiting acceptance: it
  decides who may activate accounts.
- Web: Pending accounts at `/profile/accounts`, profile notification toggle, and
  `/waiting-for-approval`. A correct password for a pending account leads to the waiting
  page without issuing a session. Product APIs, connectors and scoped tokens still require
  an active account. English and German strings cover the flow and mails.
- Tests: `test_account_approval.py`, registration and invitation tests, HTTP fixtures
  which now complete verification and approval before using an invited account.

## As built: sign-in for companion apps (M3-8, 2026-10-21)

Built provisionally, awaiting acceptance of who may sign in to a companion app, on the
accepted [ADR-0024](../adr/0024-identity-for-companion-apps.md). Ory Hydra v2.3.0 is the
OIDC engine; module A is its login, consent and logout. No Kratos, no Java service.

- **Links.** `accounts_companion_links` holds one live link per `(app, account)`: a random
  `app_subject` (192 random bits, never recycled), the exact `issuer`, link and tombstone
  records and recorded aliases of older actor keys. `CompanionIdentityService` creates a
  link at the first sign-in of an active account, resolves `(app, issuer, subject)` to an
  active account (`PERMISSION_DENIED` for anything else), tombstones a link and records an
  alias on an administrator's proof. A tombstone keeps the subject resolvable for history
  (`historical_actor`) and logs nobody in. A key already used by another link is refused.
- **Bridge.** `GET /api/accounts/companion/login`, `/consent` and `/logout` take the
  engine's challenge. Login needs the DMW session cookie (else it sends the browser to
  `/login?companion_login=<this URL>`, and the web app returns to it after sign-in), checks
  the registered client and the active account, and accepts with the app's subject.
  Nothing is remembered in the engine, so account state is read at every sign-in. Consent
  releases `openid` plus the app's configured scopes, the claim `preferred_username` (the
  same pseudonym) and the app's configured `roles` in the access token. No name or email.
- **Disable.** `UserAdministrationService.disable` ends the DMW sessions and revokes the
  engine's login and consent sessions of every link of the account; a password change and a
  reset do too (PRV-179). A failure is recorded
  in `accounts_companion_revocations` and retried by a background task
  (`revocation_retry_seconds`).
- **Settings.** `[accounts.companion_identity]`: `engine_admin_url` (empty turns the bridge
  off), `issuer`, `revocation_retry_seconds`, and `[[...apps]]` with `app_id`, `client_id`,
  `scopes`, `roles`.

**Departure from ADR-0024 (Q-131, accepted by Johannes 2026-10-25,
[verbatim](../sources/johannes-intent-2026-10-25.md)).** The ADR asks for
Hydra's pairwise subjects. Hydra refuses pairwise subjects for a client whose access tokens
are JWTs ("not supported by the JWT access token strategy"), and ResearchSpace 4.1.0 parses
its access token as a JWT to read roles. So the client is `public`, and module A gives
Hydra its own per-app pseudonym as the login subject. The result is what the ADR wanted:
distinct per app, random, no personal data, A the only resolver. Hydra's database now holds
only pseudonyms, never the DMW account ID. This is the way DMW meets ADR-0024's
"pairwise" requirement.

**Findings on the pinned ResearchSpace 4.1.0 (real login proven, see tests).**
1. Its OIDC ini names `io.buji.pac4j.filter.*` classes that the bundled buji-pac4j 8.2.0
   no longer has; start-up fails. Its Java already uses `org.pac4j.jee.filter.*`.
2. The ini's `${RS_SSO_*}` placeholders reach the client blank (`clientId cannot be blank`).
3. It sends `client_secret_post`, S256 PKCE and the callback `/sso/callback`, and no nonce.
4. It reads roles from the access token as a JWT and Hydra nests extra claims under `ext`
   (role path `$.ext.roles`). Roles map to permissions only with `enableLocalUsers=true` and
   a `shiro.ini` that defines `[roles]`; `tools/researchspace-config` writes one with an
   empty `[users]`, so no local human credential exists (the form is hidden as well).
5. The ini never declares buji-pac4j 8's `Pac4jShiroBridge`, so the pac4j profile never
   logs the Shiro subject in. Pages load, but every permission check sees an anonymous
   user: REST answers 401 and `/sparql` 403. Evidence (2026-10-21): with the bridge
   declared, the SSO historian's `SELECT ?__useruri__` answers 200 with
   `…/resource/user/<pseudonym>`. A temporary local Basic user with the same role answered
   200 before the bridge was added, so the role is right and the subject was the fault. A
   raw SPARQL update by the historian is still 403, because the role grants no update.

**Owner: upstream ResearchSpace; fixed in DMW's fork.** Items 1, 2 and 5 are defects of
ResearchSpace 4.1.0. They are fixed in the fork HisQu/RS-DMW-fork, branch `dmw/4.1.0`, at
`0b34eaf2` ([researchspace-fork.md](../research/researchspace-fork.md)). Since 2026-10-21 the
stack pins its image by digest. The interim override file `shiro-sso-params.ini` and the
QLever token proxy are gone. The client settings reach the fork through its environment
(`identity.env`), and the role path through `RS_SSO_OIDC_ROLE_JSON_PATHS`. Re-checked live on
the fork from a fresh `just rs-up`: the live sign-in tests pass, the historian reads pages
and text search, and a raw update stays 403. No upstream pull request: Johannes decides per
feature. Items 3 and 4 are client behaviour and are configured, not repaired.

**Memory** (Docker Desktop, idle after one login): Hydra 25.7 MiB, its PostgreSQL 17
45 MiB, ResearchSpace 1.14 GiB, QLever 102 MiB, proxy 15 MiB. Hydra and its database add
about 71 MiB (6 %) to the stack. Login and edit bursts, refresh, restart peaks and the
swap/OOM record are not measured.

**Not proven yet.** (a) "Edits map to their DMW accounts" belongs to the M3-7 adapter
([companion-proposals.md](companion-proposals.md)). (b) The five-minute bound for existing
sessions: the stack sets `shiroSessionTimeoutSecs=300`, not yet tested; DMW already refuses
proposals of a disabled account at once. (c) Key rotation and restore of Hydra,
back-channel logout. (d) Nonce (ResearchSpace sends none).

Tests: `tests/accounts/test_companion_identity.py` (fake engine: links, bridge, disable,
retry), `tests/api/routes/test_companion_sign_in_live.py` (opt-in, real Hydra, a real DMW server:
two historians, distinct stable subjects, no email or name, code replay, wrong secret and
redirect, anonymous redirect, disabled account), `tools/researchspace-config/tests/
test_identity.py`.

## As built: external connections (ADR-0035, 2026-10-27)

Built provisionally, awaiting acceptance of [ADR-0035](../adr/0035-external-connections-and-a-github-app.md);
who may own a continuing grant is [Q-140](../open-questions.md#q-140--who-may-own-a-continuing-grant-to-a-private-repository).
Johannes asked for a GitHub connection, modular so it can be exchanged (27 Oct, point 5).
Code: `accounts/external_connections/`.

- **Kept apart.** An external connection is not a login, a session or a scoped token.
  DMW's own tokens stay hashed; Hydra keeps its job for companion apps.
- **One port, exchangeable adapters.** `ExternalProvider` (`provider_port.py`): authorize,
  complete, refresh, revoke, inspect a repository, give repository access, release it. An
  adapter reports what it supports. GitHub's App is the first (`github/`); the OAuth
  mechanics are Authlib's, the App's JWT joserfc's.
- **Records.** `accounts_external_connections`: one per person and provider instance, with
  the upstream account's stable ID, a state machine (`active`, `needs_reconnect`,
  `revoked`), a `revision` every write compares and a `generation` every revocation raises;
  the user and refresh tokens sealed by the server's vault (`dmw.kernel.secret_vault`),
  bound to their record and kind. `accounts_external_bindings`: this project's source may
  read this repository (its stable ID) through this connection; consented by whom, when.
  `accounts_external_connect_attempts`: a started connect, keyed by the SHA-256 of its
  one-time `state`, with the sealed PKCE verifier and the web app path to return to.
- **Connect.** `POST /api/accounts/users/me/external-connections/{provider}/authorization`
  gives GitHub's page (code flow, PKCE S256, `state`). GitHub returns the browser to the web
  app's `/connections/<provider>/callback`, because the session cookie is `SameSite=Strict`;
  that page posts `state` and `code` to `.../completion`, once. Reconnecting with another
  GitHub account stops what the old one bound.
- **Use.** A Cloud import of a private repository names the person's connection
  (`external_connection_id`); A checks `manage_curators`, that the person sees the repository
  and that DMW's App is installed on it, and binds it before B creates the source (all or
  none). Each mirror fetch asks A for a lease (`leases.py`): binding and connection active,
  the connecting person still active and still allowed to manage curators in the project
  (SC-27), the remote the bound repository, the person still able to see it upstream
  (refreshing their token first, under a lock, compare-and-swap). Only then is an
  installation token minted for that one repository, `contents: read`. The fetch lands in a
  quarantine repository that borrows the source's objects; B asks A again, and A holds the
  grant (a per-connection lock a revocation also takes, owner eligibility checked again)
  while B admits and publishes. Otherwise the quarantine is deleted.
- **Disconnect** (`DELETE .../{connection_id}`), one operation under the connection's lock:
  revoked here first (bindings revoked, minted tokens released), then the grant withdrawn
  at GitHub with the current tokens, which are deleted only then, with GitHub's answer
  recorded and shown. Asked again after stopping half-way, it finishes.
- **Configuration.** `[accounts.external_connections]` `connect_attempt_lifetime_seconds`;
  `[accounts.external_connections.github]` `app_id`, `client_id`, `private_key_file`,
  `client_secret_file`, `web_url`, `api_url`, `request_timeout_seconds`. Secrets are files,
  read once at start. Without them, or without `[vault]` or a public origin, GitHub says
  "GitHub connection not configured" and public imports work as before.
- **Not built:** project-owned grants (Q-140), webhooks, an audit log beyond the binding's
  consent record and log lines, freeing a binding when its source's remote changes or the
  source is archived, LFS and submodules.
- **Tests:** `tests/accounts/external_connections/` against a fake GitHub on a local port
  (OAuth, REST and Git smart HTTP): the adapter, the libgit2 credentials callback, and the
  whole path over HTTP with MongoDB, including where no token may appear.
