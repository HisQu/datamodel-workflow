# Portable seed evidence (Q-138, Q-139)

Built provisionally, awaiting acceptance (ADR-0027). This is the internal seed
subset authorized on 2026-10-25, not an instance savepoint implementation.

## Manifest and unchanged bytes

New exports write `dmw-seed/2`. Unversioned manifests are the original `/1`;
the loader validates `/1` and upgrades its envelope explicitly in memory before
reading `/2`. Unknown formats fail before items load. No item, recording, pin or
historical Git object is upgraded or repinned by this migration.

The two existing manifests were regenerated with
`uv run --directory server python -m dmw.seeding.manifest_command seed/<project>`.
All existing item, recording and segmentation files retain their original bytes.

## Corpus source evidence

`corpus_source` names an optional descriptor. A prepared document file may supply
its own `<documents>.source.json` instead. It records repository, exact source
commit, tool item reference, converter implementation label, explicit selected
keys or `all`, payload SHA-256, normalized segmentation SHA-256 and per-fact checks.
Preparer checks are retained separately from server checks. They are internal
evidence, not signed attestations.

The server checks the complete payload digest, selected keys, text, metadata,
input segments, segmentation and the exact merged tool version. Verification uses
the same bounded import planner as loading, batch by batch, against one expected
corpus version. Only then does a provenance-only corpus proposal go through the
normal merge path, carrying `source_version`. Failed or interrupted uploads do not
establish a source baseline. The final request transfers the payload once more;
it does not rewrite or re-import all documents in one unbounded planning operation.

The server does not execute the converter again. A tool wrapper pin is not proof
of its package implementation or a historical execution environment. A claim of
`all` is the preparer's source-scope claim; the server checks that it covers the
current corpus, not that it enumerates the upstream repository's entire source.
These limitations are retained in the verification notes. They must not be
described as a verified historical source-to-output derivation.

A later source connection can use the evidence only when its repository identity
matches, its Git repository contains the commit, the preparer checked that commit
without a contradictory check, and the successful source import is exactly the
corpus's current version. The original provenance is retained; the connection
holds the resolved hosted source ID. A sample reports `imported A (sample of N)`,
stays `update_available`, and its next full import starts with `old=None`.

Legacy external documents without matching evidence remain loadable without
borrowing another sample's source claim. Preparation without a Git revision
leaves the source sidecar explicitly empty. The command reports missing evidence.

### RG A

The descriptor was regenerated from the exact local Git blobs at
`RG_data b5b325e810ce45c02a770bd26ef4c4d36f752cfa`, using the current converter
`1.2.0`, the deterministic RG 1–9 sample and all keys named by the existing saved
runs. It contains 361 keys.

- Repository: `https://github.com/HisQu/RG_data.git`.
- Wrapper: `01a15f71-83d3-7424-aef1-aba9d04678f6@544c579026660d9a7235aac3102e1c9c93a2b01f`.
- Payload: `sha256:7a89ef007b9e2cd33785e846fb1b120f587008f085505391d01b0ba6bfdc5835`.
- Normalized segmentation: `sha256:0ae98bbfdf793e1f775f480c5b6ea821d67c963a7fa304f13af00789827e0d5f` (with its regest citations and part names, 26 Nov; before: `sha256:7d3be43b…` with its key form `3/58`, 29 Oct; before that: `sha256:4bc6e2d4…`).

This proves a present reconstruction and the selected bytes. It does not prove
which bytes, package build or environment a historical rehearsal used. The
wrapper's `dmw-rg==0.1.0` dependency is separate from converter label `1.2.0`.

Regenerate with `python -m dmw_rg.seed_source` from `tools/rg`, using the server
environment, `--rg-data`, `--commit`, `--work-directory`, `--converter-item`,
`--include-keys-from` and `--seed-directory`. The tool reads Git objects without
changing the source checkout and removes its temporary extracted corpus.
`just seed-rg` and `just seed-rg-full` prepare fresh evidence for their actual input.
The preparer marks the commit verified only when the commit's complete volume
inventory (`git ls-tree`) equals the conversion's input volumes and every committed
volume's SHA-256 equals the one the conversion manifest recorded while reading it.
Files edited for the conversion and restored afterwards do not count. Otherwise the commit stays unverified and the selection lists its
keys, never `all`.

## Historical reviews and accounts

New history exports retain source authors, state transitions, review decisions,
reviewer display names and emails, timestamps, original reviewed heads, coverage,
comments, acknowledgements and release notes. Old recordings have unknown history;
the loader does not invent missing reviews. Original heads remain external
references; they are not rewritten to replay heads or counted as local approvals.

A recorded change set that was sent back is replayed open, then sent back by a
local `request_changes` decision. That decision is recorded under the seeding
operator's name, carrying the historical send-back reason as its comment. It is
a local decision, not imported evidence: the original reviewer stays in the
imported history only.

Portable actor/email history export and restore require an installation admin.
A non-admin owner can still record saved runs and export history; their
recordings leave review history unknown, as old recordings do. The normal review
display shows restored external evidence apart from local decisions and curator
coverage. Administrators see actor emails and how each actor maps to an account
here; other project readers see display names only.

Each replay revision is a keyed write: the proposal and every later commit carry
a key, and the change set keeps its last keyed write with the head that write left
and who wrote it (`last_keyed_commit`, a small additive field; its `author` is absent
on records kept before 8 Dec). Reseeding resumes an open or sent-back replay from its
next revision only while its head is still that head and the seeding account wrote
it: a key is anyone's to give, so a keyed write by someone else, or one without an
author, is treated as a commit someone made after the replay's last write. A
completed replay is left at its head. A replay someone committed to after its last
write, or one an earlier seeding wrote without keys, is left as it is, gets no
historical reviews, and the seeding report names it. Seeding merges, scraps or
sends back a replay only at the head its own last write left; a commit made before
that decision leaves the replay unfinished and reported the same way. A key keeps
the head its own write left, never one committed while the server checks that write;
when the response shows another head, the replay stops there, also reported. File contents
are not used to guess progress: they cannot tell an interruption from a later edit.

Restoration creates no password, session, invitation token, verification mail or
other secret. Unknown actors become passwordless pending invited members without
project memberships or curator powers. Administrators see them as `invited` in
the user list. A sign-up never claims one: signing up with its email mails a
password-reset link to that address instead, and confirming the link proves the
email before it sets the password and clears `invited`. An invitation is accepted
into the same account ID only while the placeholder still awaits verification;
that account must then verify its email. A placeholder whose email was proven is
never claimed. Existing credentials and restrictive states survive.

Each account has a credential generation. A claim and a reset start the next one,
in the same write that sets the credential; a rehash of the same password does not. Every verification
and reset link carries the generation it was issued at. The proof, the next state
and a reset's password are one conditional write that requires that generation, so
a proof never passes to a credential set after its link was issued. Links issued
before generations existed count as issued at the initial one. A proof write that
keeps losing to other changes gives up after three attempts with
`email_link_conflict`; the link is used only after a successful proof, so it can
be tried again. A login starts its session only while the account is still at the
generation whose password it checked; a reset meanwhile refuses it like a wrong password.

Existing emails are never duplicated. Verified ownership on both sides can match
an existing account. Other existing emails remain unmatched external attribution;
read-time resolution matches them automatically after the needed proof exists.
Repeated references to an email cannot bypass a missing source proof. Address
matching uses normalized spelling, without provider-specific alias assumptions.

### Email proof and truthful backfill

Active does not mean verified. First-admin setup proves possession of the setup
token, not email ownership. `APPROVE_UNVERIFIED` can activate an account where mail
is disabled. Invitation tokens are returned to the inviter; invitation acceptance
itself does not prove the invitee's email.

Explicit email proof is recorded on successful verification/reset links. Existing
self-verification transitions from `pending_verification` to `pending_approval`
or `active`, with the account itself as actor, backfill that proof. First-admin
creation and administrator approval without verification do not. Old password
resets of already active accounts recorded no state transition, so their proof
cannot be reconstructed; those accounts remain unmatched until fresh proof.

## Left for ADR-0027

Encryption, consistent cross-store snapshots, connectors, operational secrets,
deletion/retention duties and general instance migration remain out of scope.
Acceptance must settle the external-evidence policy and a complete savepoint
migration/identity contract. Imported seed history never satisfies local approval
rules merely because it was restored.

Open point for ADR-0027 §9 (proposed to its owner; the ADR is not on this
branch): a forged seed restored by an administrator can attribute historical
approvals to a real local account. Matching needs verified email on both sides,
but the source side's `email_verified` is the seed's claim. The effect is display
only: imported evidence grants no approval, membership or curator power.

## Verification and practical limits

Final re-review follow-up (2026-10-26), on the head that merges v2: the disposable
MongoDB used port 27088 with owner label `dmw.owner=seed-format`. The accounts, seeding,
seed, content, source-control and API route tests and the change-set MCP tool tests
passed (1038, two live-Hydra tests skipped), as did the tools/rg tests (52), the web
checks (582 tests) and the connector check (404 tests). A commit during the checks of a
replay's proposal or keyed commit, a resumed keyed proposal with a later commit, and a
commit between a decision's head check and its scrap or send-back each have a regression
test that failed before its fix.

Final review follow-up (2026-10-26): the disposable MongoDB used port 27088 with owner
label `dmw.owner=seed-format`. The accounts, seeding, seed, content, source-control and
API route tests passed (1014, two live-Hydra tests skipped), as did the tools/rg tests
(52). A reset during a login's rehash or session insert, a commit after a replay's last
write (fresh and interrupted) and a volume edited for the conversion then restored each
have a regression test that failed before its fix. Connector and web code were not
touched; their checks were not run.

Second review follow-up (2026-10-26): the disposable MongoDB used port 27087 with
owner label `dmw.owner=seed-format`. The accounts, seeding, seed, content,
source-control and API route tests passed (827, two live-Hydra tests skipped), as did
the tools/rg tests (51) and the web checks (579 tests). The email-proof interleavings,
the completed open replay (untouched and reverted) and the incomplete volume
inventory each have a regression test that failed before its fix.

Credential generations (2026-10-26, same database): 832 server tests passed (two
live-Hydra tests skipped), with the connector check (404 tests) and the web checks
(579 tests). Links issued right before a claim's write and used right after it
(verification and reset) failed on the previous commit and are refused now.

Review follow-up (2026-10-26): the disposable MongoDB used port 27085 with owner
label `dmw.owner=seed-format`. The accounts, seed, seeding, content, source-control,
API route and source-update tests passed (765), with the web check. Each security
and behaviour fix has a regression test that failed before it. The figures below
are from the first build.

The disposable MongoDB used port 27078 with owner label `dmw.owner=seed-format`.
The broad seeding, seed, content, accounts and source-control run passed 719 tests.
Later runs passed 121 seeding/seed tests and 131 account tests, plus focused tests
for the final account changes. The final seeding suite passed 48 tests and the
source-update suite passed four tests. The source-update regression
checks both the request and the resulting tool import's `old` commit for full and
partial baselines. Replay regressions first failed without their fixes and then
passed, including exact final file bytes and an unchanged head on retry.

The real A sample also loaded through the in-process application: 361 documents,
one merged source provenance record, and a later connection reporting A as a
partial sample with an update available. Two compatible saved runs imported;
six were explicitly omitted, as the compatibility report predicts. No historical
review was added to the existing seeds. The sample proof passed its assertions;
its temporary-directory cleanup hit a Windows Git-pack lock. Subsequent explicit
removal was blocked by automatic approval review; the owner was given the path.

312 existing seed files are byte-identical to the assigned base; only the two
existing manifest envelopes changed. All four repin checks, server static/import checks, size,
code-map, core-boundary and generated-output checks passed. The RG tool suite
passed 48 tests. Frontend typecheck, lint, 578 tests, maintainability, translations
and production build passed. Test workers were bounded to four after the existing
live-validator subprocess exceeded its unchanged five-second test budget under
the default concurrent run; the isolated test passed in 812 ms.

Full `just verify`, live ACP turns, a real browser walkthrough and a full 72,070
document seed import were not run for this package. Its source reconstruction
converted the full A input, but only the 361-document sample was loaded in the
real-RG proof. The final source request still transfers the complete payload and
holds it in memory; only validation/planning is batched. Large-archive streaming
belongs to the future savepoint work, and no throughput claim is made here.
