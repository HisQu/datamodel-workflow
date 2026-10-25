# ADR-0024: DMW identity for companion applications through OIDC

- Status: accepted by Johannes 2026-10-21 ([verbatim](../sources/johannes-intent-2026-10-21.md#adr-0024-and-adr-0025-same-morning-verbatim))
- Date: 2026-10-21
- Decider: Johannes
- Requirements: FR-ACCESS-1, FR-ACCESS-2, FR-ACCESS-3, FR-DATA-5; Q-117.
- Informed by: [R4 digest and evidence](../research/2026-10-21-r4-r5/README.md),
  [accounts, module A](../components/accounts.md),
  [ResearchSpace trial RS-5](../research/researchspace-trial.md#rs-5--login).

## Context

Johannes requires ResearchSpace users to authenticate through DMW and every edit to
name a DMW account ([Q-117](../sources/johannes-intent-2026-10-20.md#mvp-3-decisions-q-113-to-q-121-same-day-verbatim)).
DMW already owns verified and approved accounts, Argon2id credentials, browser/API
sessions, invitations, project membership and curators. An external login must not
bypass those states or create another permission authority.

The deployment has limited RAM, a few hundred users, and no Java service beyond
ResearchSpace. German university/community federation may matter later. R4 recommends
a separate OP, preferably already operated by a research institution. None is confirmed
available to DMW. R4 supplies no comparable memory benchmark. Its unnamed Java client
was not tested. RS-5 establishes OIDC configuration in ResearchSpace v4.1.0's source,
including `preferred_username` for the local username, but no live login round trip.

This ADR proposes the implementation choice. It does not accept it or claim it is built.
R4 source numbers below refer to the [report](../research/2026-10-21-r4-r5/r4-shared-login-research-report.md).

## Options and constraints

| Option | Fit to DMW | Disposition |
|---|---|---|
| DMW implements an OP with Authlib or idpy-oidc | Reuses A and needs no separate OP process. DMW owns protocol assembly, codes, keys, clients, claims, conformance and incident response (R4 S55–S57, P1). | Do not make a new protocol server part of the research domain. |
| Separate full identity service, both apps as clients | R4's default pattern. Can centralize MFA/federation but needs migration/linking of existing DMW users and another operated account service (R4 S11, S15, S72). | Prefer an institution-operated service when one is available and compatible; no dependency on obtaining one for MVP 3. |
| Hydra protocol engine with DMW login/consent | Reuses A as the account authority. Hydra is Go; Kratos is not required with an existing user backend. Adds protocol persistence and an integration boundary (R4 S23, S25). | Recommended composition for MVP 3. Measure full cost; no claim it is the lowest-RAM provider. |
| Authenticating proxy and headers | Adds a gate but needs a supported backend identity mapping, no direct bypass, stripped headers and session revocation. RS-5 documents OIDC rather than a verified trusted-header mode (R4 S37, S60–S64). | Reject as the identity mechanism. The QLever token proxy has a separate job. |
| DFN/NFDI/community federation | Appropriate future upstream to A, with explicit issuer/subject linking. Guest users, affiliation changes and attribute release remain concerns (R4 S67–S71, P2). | Add behind A's incoming `IdentityProvider` port later; preserve DMW account IDs. |

For local providers: Keycloak adds Java and does not meet the stated constraint.
authentik adds server/worker/database operation; its 2 GB host requirement is not measured
RSS. ZITADEL also needs its selected database/login stack. Authelia's file/LDAP account
source, Rauthy's directory and Pocket ID's passkey model do not directly reuse A's
existing login. Dex is a broker, not an already verified DMW account adapter. Kanidm,
Casdoor and Canaille likewise need account integration; Canaille's package/docs versions
disagree in R4. Their language or small footprint claims alone do not decide the choice
(R4 §2; S12, S16, S19–S23, S27, S32, S38, S44, S47, S50, S52–S54).

## Proposed decision

Use **self-hosted Ory Hydra as the OIDC engine, with module A providing login and
consent using DMW's existing accounts and sessions**. Do not introduce Kratos or migrate
passwords. DMW need not become an OIDC relying party merely to reuse its own login.
This deliberately adapts R4's separate-provider recommendation to DMW's account authority.

Hydra documents delegation to an existing login UI and user backend; this is the narrow
additional documentation check for this ADR, not an end-to-end compatibility finding
([Ory login/consent flow](https://www.ory.com/docs/oauth2-oidc/custom-login-consent/flow),
accessed 2026-10-21; supplements R4 S23). We still own the secure bridge and operations.

1. ResearchSpace redirects to Hydra with Authorization Code flow. Register exact
   callback/logout URLs and a confidential client. Require S256 PKCE; test support in
   the pinned ResearchSpace/pac4j client instead of silently downgrading (R4 S2).
2. Hydra delegates login to A. A retrieves and validates the challenge server-side,
   requires an active approved DMW session and the permitted registered client, and
   supplies the account's private stable identity. Recheck account state even on a
   remembered Hydra login. Never accept a browser-supplied user ID as the subject.
3. The consent bridge releases only approved scopes/claims. For a first-party client,
   release policy can avoid repeated consent prompts, but account state and client
   checks still run. DMW's session cookie stays on DMW; do not share it with companion apps.
4. ResearchSpace validates the OIDC response and establishes its own session with an
   opaque username. Only an authenticated, mapped human can submit a proposal through
   [ADR-0025](0025-write-back-from-companion-apps.md). Machine credentials alone never
   identify that human.
5. A authorizes each proposal using current account state and project membership.
   ResearchSpace role claims grant only the UI capabilities needed for proposals;
   they never grant DMW review/merge authority. Reject unmapped actors and inactive users.

The OP issuer is a stable installation-owned HTTPS URL. Hydra's administration interface
is private to the bridge/operators. Use pinned releases, persistent supported SQL
storage, protected signing keys/client credentials, key rotation and tested backups.
Select the supported database during the integration spike; SQLite/ephemeral development
storage is not an assumed production solution. Count that database in RAM and operations.
The local demo uses explicit local issuer/redirect configuration and fictional users.

## Subject identifiers and attribution

Module A owns a connected-application registry and durable subject bindings:

- `app_id`: stable installation-local application ID; separate registration per app.
- `user_id`: existing DMW account ID, retained across login methods and institutions.
- `app_subject`: random opaque identifier, persisted once per `(app_id, user_id)`, never
  recycled, never an email/name/affiliation or an unsalted hash of one.
- `issuer`, `oidc_sub`: the exact emitted external identity, uniquely bound to that
  app/account; plus the companion's local actor key, link status, actor, time and reason.

Use **pairwise subjects with a distinct sector per companion app**. Configure Hydra's
supported pairwise identifier mapping so the emitted subject corresponds to A's durable
binding. Verify this on the pinned release; client IDs alone do not define distinct
OIDC sectors. Hydra's supported subject-override behavior is documented in its
[login request schema](https://github.com/ory/hydra-client-python/blob/master/docs/AcceptOAuth2LoginRequest.md)
(accessed 2026-10-21); it is conditional on pairwise configuration. Do not quietly fall
back to a shared public subject if this integration fails.

**As built (Q-131, accepted by Johannes 2026-10-25):** Hydra refuses pairwise subjects for a
client with JWT access tokens, which ResearchSpace needs. Module A therefore allocates its own
random per-app pseudonym and hands it to Hydra as the login subject; the client stays
`public`. The outcome is the one this section asks for: distinct per app, no personal data,
A the only resolver. See [accounts.md](../components/accounts.md).

Release `preferred_username = app_subject` for ResearchSpace's local user IRI, as well
as the verified issuer-qualified subject binding. `preferred_username` is a configured
compatibility claim, **not** the OIDC identity key. Register the resulting ResearchSpace
actor IRI from the trusted server mapping; do not resolve arbitrary posted usernames.
Later apps can have different usernames and subjects for the same DMW account (R4 S1).

DMW proposals resolve that binding to A's `user_id`. Canonical PROV uses the existing
`{base}/users/{user}` IRI. Keep the external mapping restricted to A; published graph
records contain opaque actor IDs, no names/emails, identity tokens or credentials.
Inspect ResearchSpace profile/export endpoints too. These identifiers are pseudonymous
to DMW, which can resolve them; do not call them “no personal data” (R4 §5, S65–S66).

## Account linking, removal and recovery

New companion accounts are provisioned only for an active approved DMW account, with a
unique binding and minimum role. Creating a ResearchSpace account never grants DMW
membership. Link existing companion users after proof of both accounts or a recorded
administrator-assisted procedure. Matching emails are candidates, not proof. Preserve
old actor keys/history and an alias mapping when needed; queue duplicates for resolution
rather than merge automatically (R4 S11, S76, P3). No production user inventory is part
of this docs change.

Disabling a DMW account immediately denies new bridge logins and proposal submissions,
ends A's sessions and revokes its scoped credentials under A's existing rules. Also
revoke Hydra login/consent/refresh state and ResearchSpace sessions through verified
supported mechanisms. Proposed target: existing companion access ends within **five
minutes**, with proposal writes denied immediately at A. This bound is provisional and
must be tested, including cached tabs and restart; failed remote revocation is recorded
and retried. A stale role claim never authorizes a write. Removing project membership
denies proposals in that project without erasing historical attribution.

Do not claim single logout from clearing one cookie. Distinguish local logout, all-app
logout and administrator disable; test RP/back-channel support before promising it
(R4 S5–S6). If a ResearchSpace session cannot be ended within the target, require
revalidation at its authenticated ingress or treat that deployment as failing M3-8.
Do not assume SCIM support (R4 S7–S8).

Keep tombstones and non-reassigned actor links for earlier proposals under the approved
retention policy. A later account re-enable does not revive revoked tokens. Preserve a
controlled, logged local recovery administrator path, unavailable as routine historian
login or as the author of human proposals. Hide local login **and** disable ordinary
local human credentials; `enableLocalLogin=false` alone only hides a form (RS-5).

## What M3-8 builds

- **M3-8a:** A's application registry, pairwise subject allocation and unique bindings,
  migration/link records and tombstones. Correct the old “non-personal” wording.
- **M3-8b:** the real pinned Hydra deployment and private persistence/admin boundary;
  DMW login/consent bridge; ResearchSpace OIDC client/claim configuration; current-account
  enforcement in ADR-0025; logout, disable and recovery path. No fabricated issuer,
  manually asserted editor or detection-only adapter satisfies Q-127.
- **Acceptance:** two fictional approved historians log in and make distinct edits in
  real ResearchSpace; each envelope maps to the correct DMW account. A rename/email
  change, session renewal, restart and linking migration preserve attribution. Unknown,
  disabled and nonmember identities cannot submit, including through an already-open tab.
  Exercise wrong issuer/audience, code replay, state/nonce/PKCE and callback rejection;
  test signing-key rotation and restore on the actual selected configuration (R4 S1–S3).
- **RAM evidence:** record versions, hardware, database, metrics and complete-stack idle,
  login/edit burst, refresh, recovery and restart peaks with ResearchSpace/QLever running.
  Record swap/OOM and latency. Fit must be demonstrated against the deployment's actual
  available memory; do not infer it from registered-user count or developer claims.

## Consequences and acceptance questions

We retain one DMW account/permission authority and gain an outward protocol boundary
usable by later apps. We add a security-sensitive bridge, SQL persistence and another
service to upgrade/back up. The previous 1–3 day M3-8b estimate is unverified for this
scope. Failure of interoperability or memory tests requires a recorded revised proposal,
not fallback attribution to an importing curator.

Johannes must accept the Hydra composition and the provisional five-minute companion
revocation target. This ADR proposes moving outward OIDC into MVP 3; accounts.md still
describes only a later incoming identity-provider adapter and needs reconciliation after
acceptance. Future DFN/NFDI login enters A through that adapter with proof-based linking;
it does not replace durable DMW authorship or automatically grant project access.
