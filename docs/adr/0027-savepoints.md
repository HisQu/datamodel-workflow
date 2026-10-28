# ADR-0027: Savepoints preserve an administrator's DMW instance

- Status: Accepted 2026-10-26 (Johannes, on D13: "that sounds also reasonable so i am signing this off",
  [verbatim](../sources/johannes-intent-2026-10-26.md)); the open points of §9 are accepted with the
  recommendations listed in D13. Not yet built.
- Date: 2026-10-25; for Johannes's review on 2026-10-26
- Decider: Johannes
- Requirements: FR-ACCESS-1 to FR-ACCESS-3, FR-VERSION-1 to FR-VERSION-8,
  NFR-6, NFR-16 ([requirements](../requirements.md)); proposed extension for
  instance snapshots and restore, not a claim of an existing requirement.
- Source: [Johannes's evening statements and closing consent note][Intent], and
  [his night decisions on savepoints and seeds][NightIntent].
- Decided tonight: passphrase protection and the simpler seed-first scope.
  These decisions do not accept the whole ADR.
- Addresses: [Q-138][Q138], [Q-139][Q139]. Builds on [ADR-0010], [ADR-0022]
  and [ADR-0024]. Nothing is implemented or accepted by this ADR.

## 1. Context and evidence

Johannes describes a savepoint as a snapshot of the current DMW state. The admin
who saved it owns it and restores it on instances that admin manages. He wants
user accounts, personal data and review history preserved ([evening intent][Intent]).
The closing consent concerns tools made during rehearsal and keeping rehearsal
data separate. It is not a decision on savepoint keys or shared seed disclosure.

Johannes subsequently decided ([night statements, verbatim][NightIntent]):

> i choose the passphrase for savepoints, that gets kinda like a bundled key with a keychain
> -> not sure if there is any way to send that to the e-mail without sending it as clear text, somethign the DMW
> itself can decrypt any time but not be useful otherwise?

> You got me, it sounds hard, we should just do the 'simpler version' for the seeds for now, but make sure that they
> are already built towards the savepoint format and we answer the hard questions after tmr demo. For now we only
> use the software internally so it should be safe to make the seeding robust that way to use those mechnaisms where
> applicable, and maybe if you come up with good industry standard solutions that aren't hard to implement, feel
> free to already go ahead.

Today's seed is a different product:

- [seed_export.py][SeedExport] exports selected merged item bytes at a model
  version, item/change-set provenance and optional selected history. It removes
  installation-specific library bindings so the loader can bind loaded libraries.
- [change_set_history.py][SeedHistory] and [saved_runs.py][SavedRuns] replay changes
  and recorded runs. They are not an instance database image. The
  [compatibility report][Compatibility] and Q-138 establish that exported seed
  provenance lacks authors, reviewers and approval decisions. A replayed merge
  does not prove review.
- Source connections are stored in `dmw-connections.json` beside source
  repositories, including `last_imported`, request state and the event cursor
  ([connection_records.py][Connections]). The [source-connection service][SourceService]
  advances the baseline from the merged import's source provenance. A JSON Lines
  seed import has no such binding. Hence “imported none” in Q-139.
- Accounts and reviews are database records ([account storage][AccountStorage],
  [review decisions][ReviewStorage]). Versioned content is in repositories
  ([repository layout][RepoLayout]). Hosted sources/workspaces also have ref-event
  logs and host state on disk ([ref events][RefEvents], [host mirror state][Mirror]).
  Exporting only MongoDB or only Git cannot preserve this combined state.

These findings establish the gaps in the seed path. They do not establish a
tested full-instance backup or cross-version restore path.

## 2. Proposed decision and contents

**ADR-0027-D1. Add an encrypted, administrator-owned savepoint.** It captures the
logical instance at one coordinated boundary. Preserve original IDs, exact Git
objects, pinned versions and historical actors. Restoring must not manufacture
review decisions or assign all past work to the importing admin.

Use a versioned manifest, proposed ID `dmw-savepoint/1`. Inside the encrypted
archive record the savepoint ID, origin instance ID, saving admin ID/email,
capture time, DMW build/schema versions, repository refs/object checksums, included
stores, exclusions and recovery requirements. The outer file reveals only what
the format needs to open it. Validate paths and digests before installing data.

| Store | Proposed contents and restore treatment |
|---|---|
| Database | All DMW domain records: projects, memberships, permissions, accounts and password hashes, histories, Threads/logs, saved runs, batches, reviews, authors, approvals, checks, source/import metadata and knowledge/publication records. Preserve private and personal state inside the encrypted archive. |
| Git repositories | Project content, corpora, hosted sources and workspaces; required objects, all durable branches and archived change-set refs. Include DMW connection, host-state and ref-event files. A Git bundle alone is insufficient for these side files. |
| Source connections | Exact source commit last imported, converter/Workflow pins, corpus scope, pending requests and cursor. Retain referenced source objects. Verify every baseline against the captured import evidence and repositories. |
| Other authoritative server files | Inventory and include required blobs/files referenced by database or repository records. A missing required blob fails capture; a cache must be explicitly declared rebuildable. This inventory remains implementation work. |
| Account keychains | Preserve their ciphertext, wrapped identities and metadata. The admin's savepoint key does not replace each user's recovery secret ([ADR-0010]). |
| Authentication/runtime state | Capture consistently if present in the database, but invalidate browser/API/MCP sessions, reset/invitation tokens and active dispatch on activation. Preserve their historical records where needed. Never replay a paid call or outbound action on startup. |
| External systems and PCs | Exclude ResearchSpace/Hydra/QLever/NRESE databases, connector private keys, agent sessions, unacknowledged PC work and rebuildable local caches. Preserve DMW receipts/references, while marking external targets unverified until reconnected. This is a DMW savepoint, not a backup of all companion systems. |

The savepoint is private to its saving admin. Require installation-admin authority
to save or restore. New instances cannot bypass ownership checks just because
someone can upload an archive. Keep an audit of save, failed/successful restore and
activation, without logging archive contents or secrets.

## 3. Passphrase protection is decided; recovery details remain proposed

**ADR-0027-D2. Use the admin's passphrase, as Johannes decided tonight.** Email sign-in proves
control of an account. An email address is public identity data, not an encryption
secret. Today's password hashes and verification tokens do not provide a portable
decryption key ([credentials][Credentials], [registration][Registration]).

Propose an age-style envelope: a random data key encrypts the archive; the admin's
passphrase wraps that key through a memory-hard KDF and authenticated encryption.
The wrapped key, salt and bounded KDF parameters travel with the savepoint. The
admin supplies the passphrase on a fresh instance; the old server is unnecessary.
Do not store a readable passphrase or data key with the archive. Use a maintained,
reviewed format/library; [ADR-0010]'s age/scrypt design is precedent, not an already
implemented savepoint library. The exact envelope and server library need review.
The [age format's scrypt recipient](https://c2sp.org/age@v1.0.0#the-scrypt-recipient-type)
wraps a random file key; its passphrase stanza must stand alone (checked 2026-10-25).

Offer an optional generated recovery code, shown once for the admin to keep offline.
It would unlock a separate wrapping of the data key. This is proposed, not decided.
The implementation must check how its chosen format supports that extra wrapper;
do not assume an ordinary age passphrase file also accepts recovery recipients.
“Shown once” is a UI rule: an offline archive cannot enforce single-use recovery or
revoke a code on all old copies. Lost passphrase and recovery code mean lost data.

Email is not a safe channel for a passphrase, recovery code or bundled key that
alone unlocks the savepoint. Sending a wrapped data key is harmless only while its
independent unlocking secret stays elsewhere. A DMW-held key would not survive
the server/key-store loss that the savepoint is meant to recover from, unless it
has its own external backup. That moves the recovery problem; it does not solve it.
If Johannes wants email involved, consider a reviewed 2-of-2 recovery design: one
random share sent by email and the other kept by the admin. Both are required;
losing either loses that recovery route. This is a later option, not tonight's work.
The archive key and the server API-route vault KEK remain different keys.

For a running target, require an active admin session and fresh email proof matching
the encrypted saving-owner record, plus the passphrase or recovery code. For an empty installation,
the local operator first configures mail and starts a restricted restore session.
The passphrase opens an isolated staging area; the owner proves the saved email before
activation. Do not bootstrap an unrestricted admin session from an uploaded claim.
If the old email is unavailable, refuse automatic ownership matching. A separate
owner-recovery policy needs Johannes's decision; possession of a key is not email
verification. Do not expose the decrypted staging data through the web app.

## 4. Restore and account matching

**ADR-0027-D3. Restore offline into staging, then activate once validated.**

```mermaid
flowchart TD
  S[Admin requests savepoint] --> Q[Short write pause and safe boundary]
  Q --> C[Capture refs, side files and database snapshot boundary]
  C --> B[Retain objects; resume writes; export snapshot and exact refs]
  B --> E[Manifest, verify and encrypt under passphrase envelope]
  E --> A[Admin keeps archive, passphrase and optional recovery code]
  A --> D[Fresh or account-only target: isolated staging]
  D --> K[Unlock with passphrase and verify saving owner's email]
  K --> M[Version checks, migrations and account mapping]
  M --> V[Validate references, history and restore policy]
  V --> X[Activate; sessions invalid; execution paused]
  X --> R[Admin reconnects services and resumes work]
```

**Empty target.** Restore accounts with original IDs, hashes, roles, account states,
personal data and histories. Preserve original approvals and author references.
The restoring owner must map to the captured admin. Invalidate old authentication
artifacts and require a new login. Pause running work at its last confirmed state.
Reconcile uncertain effects before explicit resume. “State preserved” does not mean
an old session, connector dispatch or pending email becomes valid again.

**Target with users.** Initially support an otherwise empty target that already
has accounts. This is an account-aware restore, not a merge of two populated
instances. Reject project/content collisions before writing. A general instance
merge is outside this proposal and estimate.

Build a preview of an explicit `(origin instance, source user ID) → target user ID`
mapping. Match only a unique normalized email with verified ownership on both
sides. Reuse the target credential and more restrictive account state; do not
overwrite a current password or re-enable a disabled account. Source project
memberships and curator coverage may be restored after the mapping is validated.
Installation-admin roles require explicit reconciliation; they are not inherited
from a colliding source account. Preserve unmatched accounts and their personal
data, but require verification before they can log in on the new target.

This needs more than checking `state == active`. [User and AccountEvent][Users]
allow `APPROVE_UNVERIFIED`, and the [stored user][StoredUsers] has no separate
verified-email flag. Add auditable verification evidence or require fresh proof;
unknown old evidence must not become “verified”. Ambiguous, unverified, changed or
colliding identities block that mapping for admin resolution. Do not apply email
provider-specific alias guesses. The target bootstrap admin must be reconciled with
the captured first-administrator uniqueness rule ([StoredUsers]).

Preserve original actor IDs in historical evidence and immutable Git bytes. Record
origin-qualified aliases for display and authorization resolution; remap mutable
operational references explicitly. Any ID collision without an unambiguous mapping
blocks activation. Designing these resolvers across A/B/C/D is real work. Do not
rewrite Git objects or historical approvals merely to make IDs fit.

For a same-state empty restore, approvals remain recorded decisions at their exact
heads. In an account-aware restore, retain all historical decisions, but count one
toward a current merge only when its verified actor mapping, exact head, coverage
and current governance rules permit it. An unresolved mapping cannot confer power.

This bounded matching rule is specific to an admin restoring their savepoint.
[ADR-0024] and [companion links][CompanionLinks] forbid creating companion identity
links from matching emails alone. Do not automatically rebind OIDC issuer/subjects
when changing deployment. Re-register/revalidate the companion integration.

## 5. Consistent capture: evidence and proposal

**ADR-0027-D4. Make consistency and activation checks part of the format.**

Prefer the standard immutable-object plus database-snapshot approach when its
preconditions hold. Capture MongoDB at a single timestamp and bundle each Git
repository at exactly the refs recorded by that snapshot. Retain all required
objects until capture finishes. Moving live refs would not matter if every required
head and all authoritative side state were represented at that same timestamp.

MongoDB supports selected reads at a shared `snapshot`/`atClusterTime`; its snapshot
history window limits long reads. A replica-set member can instead be backed up
with `mongodump --oplog` and restored with oplog replay. A one-node replica set is
one deployment option. These are alternative database capture techniques, not
flags that make an ordinary live database-plus-files copy consistent
([MongoDB snapshot reads](https://www.mongodb.com/docs/manual/reference/read-concern-snapshot/),
[consistent dump and replay](https://www.mongodb.com/docs/database-tools/mongodump/mongodump-examples/),
checked 2026-10-25). For an oplog dump, derive the ref manifest from the reconstructed
database boundary, not from unrelated live reads. Full-member dump scope also needs
an isolated DMW database service; do not include other applications' databases.

**The current code does not meet the no-pause precondition.** This is verified for
the hosted source/workspace path, which is enough to rule out a complete savepoint:

- [Collection records][CollectionStorage] store repository identity and ownership,
  not a complete current ref map. Some [change-set records][ChangeSetStorage] have
  commit/merge references; they do not cover all hosted branches.
- [GitRepositoryHost.references][Host] reads heads from the version store.
  `_publish` and `_fetch_mirror` move Git refs without updating a database ref map.
  [Ref-event recovery][RefEvents] uses a JSON Lines log beside the repository.
- [Source connections][Connections], [workspace mounts][Workspaces] and
  [mirror settings][Mirror] are disk files. MongoDB cannot snapshot their state.
- The shipped [Compose configuration][Compose] starts `mongod --auth`, without
  `--replSet`. The [Mongo adapter][Mongo] does not establish a savepoint snapshot
  export. This is code/configuration evidence, not an inspection of a live server.

Propose a **short write pause** across all writers. Drain to safe boundaries,
reconcile database/Git effects, then capture the complete ref map and side files
while establishing one database snapshot boundary. Protect the referenced objects
from pruning. Resume writes, export that snapshot and bundle those exact retained
refs. Use a supported snapshot/replica-set setup and bounded capture lifetime.
If that setup or retained-file/object capture is unavailable, keep writes paused
through the consistent copy instead; do not promise a short pause without measuring
it. A future durable, coordinated database ref/side-state manifest could remove
the pause. Do not add that refactor just for tonight's internal demo.

## 6. Other obstacles: open until savepoints leave internal use

The following are proposals for the later savepoint design. On 25 Oct Johannes deferred
their decisions to "after tmr demo"; that demo was scrapped on 26 Oct ("we scrap the demo
its not ready", [verbatim](../sources/johannes-intent-2026-10-26.md)), so the trigger is his
other condition of that night: they are settled before savepoints leave internal use ("For
now we only use the software internally", [NightIntent]). On 26 Oct, D13 accepted §9's
recommendations (see Status); rows §9 doesn't settle stay proposals. No row is tonight's
implementation brief.

| Obstacle | Proposal; what is still uncertain |
|---|---|
| A crash during capture or restore | Publish an archive only after manifest verification. Restore into separate paths/database; validate refs, blobs, Thread sequences, review heads and source baselines before activation. Use an exclusive installation lock and an activation journal with rollback to the prior target. A half-restored target never serves traffic. |
| Connector pairings and private device keys | A stores public keys; the PC holds its private key ([accounts][Accounts]). Preserve pairing history but disable restored pairings by default. Re-pair devices and explicitly reattach Threads. Do not copy private keys out of PCs. Server-host device keys are vault-encrypted; recreate server hosts after secret provisioning. |
| Instance secrets: API routes, mail, OIDC clients | Preserve route/grant/history metadata and existing vault ciphertext; exclude decrypting KEKs, mail credentials, OIDC client secrets/signing keys and deployment credentials from the default savepoint. Mark integrations unavailable until reprovisioned. [KeyVault] needs an external KEK to open route secrets. Offer a separately encrypted, explicit operator secret bundle later; no raw environment-file copy. Count Hydra's own backup separately. |
| Newer DMW version | Manifest names format, database/schema and DMW versions. Restore the supported source version into staging, apply ordered tested migrations, then validate against the target. Refuse unsupported/newer input and downgrades. Retain the original archive. Old pinned process definitions and tool protocols must remain readable or be flagged unsupported; never silently repin them. A general savepoint migration registry is not established by the seed loader or stored-field defaults. |
| Changed addresses, issuer or IRI base | Keep scholarly IDs, repository IDs and historical IRIs. Explicitly reconfigure deployment URLs and integrations. Do not rewrite content-addressed history to fit a new hostname. A redirect/resolution plan and duplicate-instance behavior need validation before public activation. |
| Personal data and old snapshots | Treat archives as access-controlled personal-data copies. Propose finite retention with expiry, an admin inventory and deletion of expired owned archives. Keep deletion/restriction decisions made after capture in a separate current restore-policy register. Apply them before restored data becomes accessible. An old snapshot must not silently revive deleted accounts/data. Offline copies cannot be remotely erased; record their custodian and disposal duty. The required retention period and applicable obligations need owner review; this ADR does not determine a legal basis. |

The proposed later default is a complete **domain-state** savepoint with documented
operational exclusions. If Johannes requires API/mail/OIDC secrets to work immediately
after restore, that changes the scope. This remains open. NFR-6 currently forbids keys in exports.
Acceptance must clarify an encrypted savepoint's credential/ciphertext handling;
it must not weaken the ban on readable secrets in logs, Threads or shareable seeds.

## 7. Seeds first: the simpler version is decided

**ADR-0027-D5. Build the simpler seed version now, towards the savepoint format.**
This sequencing is Johannes's decision. Package `seed-format` is implementing a
seed-format v2 tonight, according to the orchestrator: a versioned manifest, source
provenance, review-history fields and accounts as invitations. It is the first step,
not a completed savepoint implementation. Its files are not present at this
checkout's base; verify the integrated schema and behavior before claiming support.
Use compatible manifest concepts for capture identity, format version, content
digests and provenance. A seed and savepoint still declare different contents.

A savepoint belongs to its
admin and preserves private instance state. A seed deliberately selects material
for others to load: for example a business-report catalogue, a domain ontology and
basic tools, as Johannes describes. Derive it through an explicit selection and
disclosure preview. It is not a renamed private backup.

The seed v2 contract should keep authorship, review history, exact reviewed heads,
decisions and source provenance for the selected closure. Accounts become
invitations or attributed historical actor records. Include no password hashes,
sessions, private Threads, keychains or operational secrets. A historical reviewer
does not silently become a local account or approving curator. Display imported
history as external evidence. Whether it can ever satisfy local policy remains a
separate acceptance point; recommend explicit local review by default (Q-138).

Keep verified source commit, converter version/digest, selection and corpus import
mapping. Verify them on load, including segmentation and metadata. A partial sample
must retain its partial scope. It cannot claim that the full source was imported.
This pursues Q-139 option 3 for future seeds. It does not repair existing seeds or
justify writing `last_imported` directly. The report's verified-binding option 2
remains a separate path for existing imports; option 1 remains available today
([compatibility report][Compatibility]). Never invent missing authors or approvals.

On acceptance, amend the seed/process-governance specs and Q-138/Q-139 proposals
with these separate contracts. Keep old seed formats readable with explicit missing
history/provenance indicators. No existing seed can be upgraded into a complete
savepoint without the original instance records.

## 8. Consequences, estimates and validation

Private restore becomes possible without losing review or account history. The
admin must keep recovery material and manage archives. Restored work waits for
reconnection and reconciliation. Shared seeds gain provenance without gaining the
private state of their source instance. The same admin managing both instances
helps establish custody; it does not make verification, key recovery or disclosure
automatic.

The complete later scope is estimated below; tonight's seed-format package is
separate and its owner must report its actual delivery. Remaining savepoint choices
are settled before savepoints leave internal use (§6). Internal-only use does not make unbuilt recovery
features available.

Estimate in focused contributor-days, including component tests. No prototype,
data-volume benchmark or recovery exercise was done for this ADR. Totals are effort
and assume a short capture pause with snapshot support, a longer-pause fallback,
and account-only populated targets.

| Component | Days | Main uncertainty |
|---|---:|---|
| Store inventory, manifest, passphrase envelope and recovery lifecycle | 3–5 | Required blob stores and maintained encryption integration |
| Cross-process pause, snapshot export and exact-ref/side-file capture | 4–7 | Replica-set provisioning, safe boundaries and snapshot lifetime |
| Staged empty restore, validation, activation journal and recovery | 4–6 | Effect reconciliation and repository scale |
| Verified email, account mapping and historical actor resolution | 6–10 | No existing verification flag; references across modules |
| Connector/service quarantine and deployment reprovisioning | 2–4 | External integrations and server-host keys |
| Version support matrix and first migration path | 3–6 | Source/target schemas and pinned definitions |
| Seed review/source-provenance export/import and invitations | 4–7 | Selection closure and external identity evidence |
| Admin flow, retention/restore-policy register and operator instructions | 3–5 | Offline archive custody and deletion semantics |
| Failure, corruption, crash and cross-version restore exercises | 4–6 | Representative fictional multi-store fixtures |
| **Total** | **33–56** | Low confidence until inventory and a restore spike |

An optional portable operator-secret bundle adds roughly 2–4 days plus integration
testing; a general merge into a populated instance is not estimated. A narrower
same-version empty restore would omit account matching and seed extensions, but
would not satisfy the whole proposal.

Before release, prove a round trip on fictional accounts, private Threads, exact-head
reviews and a source connection. Check every ID, digest, actor and last imported
commit. Exercise wrong keys, unverified/duplicate emails, disabled users, first-admin
conflicts, interrupted capture/activation, missing repositories, incompatible versions
and a deletion recorded after capture. Prove no session, paid turn, connector action,
mail or publication resumes merely because the instance started.

## 9. Decisions for Johannes on the later implementation

Passphrase protection and the seed-first scope are decided. On 26 Oct, D13 accepted the
recommendations below, with 90 days proposed for expiry (see Status). These questions concern
the later savepoint implementation:

1. **ADR-0027-Q1:** Should passphrase protection offer an offline recovery code shown
   once? **Recommend yes**, with no email-only unlock and a reviewed extra key wrapper.
2. **ADR-0027-Q2:** Should capture use a short write pause while snapshot/ref coverage
   is incomplete? **Recommend yes**, with retained objects and a longer-pause fallback;
   remove the pause only after the database records all required state consistently.
3. **ADR-0027-Q3:** How far should restore into an existing instance go? **Recommend
   account-only targets first**, with fresh verified-email matching and no automatic
   project merge, role elevation or companion-account linking.
4. **ADR-0027-Q4:** Should connectors, instance secrets and supported migrations follow
   the staged-restore proposals? **Recommend yes**, with re-pairing, secrets reprovisioned
   separately and unsupported versions refused.
5. **ADR-0027-Q5:** Should archives expire and later deletion decisions apply before
   restore activation? **Recommend yes**; Johannes must choose retention and custody
   rules after reviewing the applicable personal-data obligations.

[Intent]: ../sources/johannes-intent-2026-10-25.md#evening-rehearsal-open-questions-q-136-to-q-139-videos
[NightIntent]: ../sources/johannes-intent-2026-10-25.md#night-savepoints-and-seeds-adr-0027-process-steps-adr-0026
[Q138]: ../open-questions.md#q-138--review-provenance-of-seeded-items
[Q139]: ../open-questions.md#q-139--binding-an-existing-import-to-its-source-commit
[ADR-0010]: 0010-account-keychain-in-age-format.md
[ADR-0022]: 0022-hosted-workspaces-and-a-source-control-port.md
[ADR-0024]: 0024-identity-for-companion-apps.md
[SeedExport]: ../../server/src/dmw/seeding/seed_export.py
[SeedHistory]: ../../server/src/dmw/seeding/change_set_history.py
[SavedRuns]: ../../server/src/dmw/seeding/saved_runs.py
[Compatibility]: ../demo/mvp3/seed-compatibility.md
[Connections]: ../../server/src/dmw/content/git_host/connection_records.py
[SourceService]: ../../server/src/dmw/content/git_host/source_connections.py
[AccountStorage]: ../../server/src/dmw/accounts/persistence/storage.py
[ReviewStorage]: ../../server/src/dmw/content/persistence/review_decisions_mongo.py
[RepoLayout]: ../../server/src/dmw/content/versioning/repository_layout.py
[RefEvents]: ../../server/src/dmw/content/git_host/ref_events.py
[Mirror]: ../../server/src/dmw/content/git_host/mirror.py
[Credentials]: ../../server/src/dmw/accounts/domain/credentials.py
[Registration]: ../../server/src/dmw/accounts/services/registration.py
[Users]: ../../server/src/dmw/accounts/domain/users.py
[StoredUsers]: ../../server/src/dmw/accounts/persistence/users.py
[CompanionLinks]: ../../server/src/dmw/accounts/domain/companion_links.py
[Accounts]: ../components/accounts.md
[KeyVault]: ../../server/src/dmw/kernel/secret_vault/vault.py
[CollectionStorage]: ../../server/src/dmw/content/persistence/collections_mongo.py
[ChangeSetStorage]: ../../server/src/dmw/content/persistence/change_sets_mongo.py
[Host]: ../../server/src/dmw/content/git_host/host.py
[Workspaces]: ../../server/src/dmw/content/git_host/workspaces.py
[Compose]: ../../compose.yaml
[Mongo]: ../../server/src/dmw/kernel/persistence/mongo.py
