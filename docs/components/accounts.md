# A · Accounts and projects

Status: draft · Owner: Johannes · Container: DMW server · Language: Python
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
| User | `accounts_users` | Normalised email (unique), display name, Argon2id hash, account role, account state, first-administrator flag (unique where true). |
| Session | `accounts_sessions` | SHA-256 of the session token (unique), user, transport, expiry, state. Never the token. |
| Invitation | `accounts_invitations` | SHA-256 of the acceptance token (unique), email, account role, optional project and project role, expiry, state. |
| Project | `accounts_projects` | Name, creator, creation time. |
| Membership | `accounts_memberships` | (project, user) unique, project role. |
| Curator assignment | `accounts_curator_assignments` | (project, user, item kind, optional item) unique. |

Decisions only A makes: account and project roles, the permission table, who curates what.

## Concepts

- **Account role:** `administrator` or `member`. Administrators manage accounts and create
  projects. They manage every project's members and curators, and read every project.
  They review only where they are curators. Content work needs a membership.
- **Project role:** `reader` (read, comment), `contributor` (also propose changes),
  `project_administrator` (also manage members, invitations and curators).
- **Curation scope:** an item kind (`workflow`, `ontology_module`, ...) and optionally one
  item. A kind-wide curator curates every item of that kind in the project. An item
  curator curates only that item. Scopes add up; none overrides another (Q-29). Item kinds
  are names owned by B; A stores them as validated slugs and never interprets them.
- **Principal:** an authenticated user: user ID and account role.
- **Permission check:** `can(principal, action, resource, project_access) -> bool` is one
  pure function over typed values. `Action` is an enum; `resource` is the installation, a
  project, or an item (project, kind, item ID). `project_access` is the principal's
  project role and curation scopes in that project, read from the repositories by
  `AccessControl`. Each action applies to exactly one resource kind; a mismatch is a
  defect and raises.

| Action | Resource | Allowed for |
|---|---|---|
| `create_project`, `manage_accounts` | installation | administrators |
| `read_project` | project | members; administrators |
| `comment` | project | members |
| `propose_change` | project | contributors, project administrators |
| `manage_members`, `manage_curators` | project | project administrators; administrators |
| `review_change` | item | members whose curation scopes cover the item |

Other modules never import A (architecture §4.3). The API authenticates the request,
asks A `require(principal, action, resource)`, then calls B, C or D.

## Provided interface

Python: `dmw.accounts` exports `AccountsModule` (built by `open_accounts_module`) and the
types in its signatures; nothing else. HTTP: OpenAPI at `/docs`, tag `accounts`.

| Operation | Input → output | Errors | Idempotent |
|---|---|---|---|
| First-administrator status | → open or closed | — | yes |
| Set up first administrator | setup token, email, password, name → user | `first_administrator_setup_closed`, `invalid_credentials`, `invalid_value` | no; exactly once per database |
| Log in | email, password, transport → session and token | `invalid_credentials`, `account_disabled` | no |
| Authenticate | token, transport → principal and session | `authentication_required` | yes |
| Log out | session → ended | `authentication_required` | no (ending twice: `illegal_state_transition`) |
| Invite | `InvitationTerms` (email, account role, optional project and role) → invitation and acceptance token | `permission_denied`, `resource_not_found`, `resource_already_exists` | no |
| List / revoke invitations | project or installation | `permission_denied`, `illegal_state_transition` | revoke: no |
| Accept invitation | token, password, name → user (and membership) | `resource_not_found`, `illegal_state_transition`, `invalid_value` | no; exactly once |
| List / disable / enable users | administrator only | `permission_denied`, `illegal_state_transition` | no |
| Create, list, read projects | name → project (creator becomes project administrator) | `permission_denied`, `resource_not_found` | no |
| Add, change, remove member | email or user, role | `resource_already_exists`, `last_project_administrator` | no |
| Assign, list, remove curators | user, scope | `resource_already_exists`, `resource_not_found` | no |
| `can`, `require`, permitted actions | principal, action, resource | `permission_denied` | yes |

All errors are `DmwError` with codes from `kernel/errors.py`, sent as problem details.
401 `authentication_required` never says why (unknown, expired, ended or wrong transport),
and login failure never says whether the email exists.

## Required interfaces (ports)

| Port | Provider | MVP adapter |
|---|---|---|
| `DocumentCollection` (app records; new in the kernel with this module) | kernel persistence | MongoDB |
| `PasswordHasher` | A | Argon2id (argon2-cffi), run off the event loop |
| `IdentityProvider[Credentials]` → `Authentication(user, method)` | A | password provider; OIDC after the MVP |
| `InvitationNotifier` (send the token by email) | external | none: the token goes back to the inviter |
| `Clock` | A | system clock |

Repositories are concrete classes over `DocumentCollection`; the driver sits behind that
port, so they need no port of their own. Sessions start from an `Authentication`, never
from credentials. An OIDC provider adds a
login route and an external-identity link; authentication, sessions and `can` stay as they
are.

## Transports

- **Cookie** (browser): token in an `HttpOnly` cookie with configured `Secure` and
  `SameSite`. Unsafe methods also need header `X-CSRF-Token`, an HMAC of the session token
  that the server recomputes, so nothing extra is stored. The login response and
  `GET /accounts/sessions/current` return it.
- **Bearer** (API clients): `Authorization: Bearer <token>`, no CSRF header.

A session works only on the transport it was started for. Tokens are 32 random bytes,
URL-safe, prefixed `dmws_` (sessions) or `dmwi_` (invitations) so secret scanners spot them.

## Invariants

1. No token, password or setup token is stored or logged; only SHA-256 (tokens) or
   Argon2id (passwords) digests are stored.
2. Emails are unique after normalisation (trimmed, lowercased).
3. At most one stored-pending invitation per email, and none for an email with an account.
4. An invitation is accepted at most once; a session ends at most once.
5. The first administrator is set up at most once per database: one insert, guarded by a
   partial unique index on the first-administrator flag.
6. Every project has at least one project administrator after any A operation that
   changes members (checked, then written; see Quality).
7. A curator is a member of the project; removing a member removes their assignments.
   Reviewing also needs a membership, so a stale assignment grants nothing.
8. A disabled user has no active session.
9. Indexes exist before the first read or write of A.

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
    active --> revoked: revoke (user disabled)
    active --> expired: expire (observed)
  }
  state "Account" as U {
    [*] --> active
    active --> disabled: disable
    disabled --> active: enable
  }
```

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
| `session_cookie.name` | `dmw_session` | cookie token |
| `session_cookie.secure` | `true` | set `false` only for plain-HTTP local use |
| `session_cookie.same_site` | `strict` | `strict`, `lax` |
| `password_hashing.time_cost` | 2 | ≥ 1 |
| `password_hashing.memory_cost_kibibytes` | 19456 (19 MiB) | ≥ 8192 |
| `password_hashing.parallelism` | 1 | ≥ 1 |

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
check, and cookie versus bearer transport.

## Open points

- **Q-29** Curation scope rules: additive scopes; administrators are not implicit curators;
  do scopes need "outputs of Workflow X"?
- Password change and reset are not built. Without email, a forgotten password needs an
  administrator, who can only disable the account. Proposal: own-password change and an
  administrator-issued reset token, as for invitations, before the first real users.
- Login throttling is not built. Proposal: per-email and per-address back-off before a
  server install is reachable from outside.
- Sessions have an absolute lifetime, no idle timeout and no refresh.
- Only administrators create projects. Easy to open to every user later.
- When MongoDB runs as a replica set, acceptance and project creation can use
  transactions instead of an ordered sequence.

## Carry-over

None. v1's `legacy/dmw/datamodel-workflow/src/datamodel_workflow/auth.py` was read for
ideas only: hashed refresh tokens with a TTL index, and a CSRF token next to the cookie.
