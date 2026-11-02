# ADR-0042: A project checkpoint is its own Git as one repository, downloaded as a Git bundle

- Status: Proposed. Built provisionally, awaiting acceptance.
- Date: 2026-11-02
- Deciders: Johannes
- Requirements: requirements §11 (the checkpoint download; F6, W-54), J-02 (a) [S31]; SC-22.
- Informed by: Johannes's choice of 2 Nov, about 09:10 (`sources/johannes-intent-2026-10-26.md:2356`,
  "Download only (Recommended)"), whose option read: "Anyone who reads a project downloads its
  whole Git as one bundle file, and can mirror it to their own Git when needed. Nothing for you
  to set up. The automatic push mirror comes later, when someone needs it." His F6 words of
  26 Oct: "We need the save checkpoint for a proejct anyways … so we can make that to disk for
  now, users then just doing the sync by hand for now" (`sources/johannes-intent-2026-10-26-frontend.md:138`).
  The design was sketched by two independent runners and synthesized (architect skill).

## Context

A project's Git is several bare repositories: its content, its corpora, its sources and its
workspace (`content/versioning/repository_layout.py`). Each has its own refs, including DMW's
never-moved archive refs (`refs/dmw/change-sets/<id>/merged|scrapped`, `refs/dmw/start`). A
reader can already clone each one from DMW's Git host (`read_repository`). Nothing gives the
whole project at once, so a copy by hand means one clone per repository and no record of which
is which. The settings page said "Not available yet" (F6).

This is not ADR-0027's savepoint: that one is an encrypted copy of a whole instance, its
database included, for its administrator. A checkpoint holds Git only.

## Options

1. **One repository, one bundle (chosen).** Every repository's refs under its kind and ID,
   with a manifest; downloaded as one `git bundle`. One file; `git clone --mirror` restores it;
   the same layout can later be pushed as a mirror.
2. **A ZIP of one bundle per repository, with a manifest.** Keeps original ref names, but adds a
   container format, and a later push mirror would need a second layout.
3. **A ZIP of the bare repositories.** Carries DMW's sidecar files, is not Git-native, and a hand
   sync becomes one push per repository.

## Decision

**D1 · What a checkpoint holds.** Every repository whose collection belongs to the project, of
every kind, archived ones included, each read once (one repository after another; Git objects
never change, so every object a ref names stays readable). Another project's repositories,
library projects included, are not in it. Git only: reviews, members and Threads stay in the
database.

**D2 · The layout, `dmw-checkpoint/1`** (`content/git_host/checkpoints/layout.py`):

| In a repository of kind K with ID I | In the checkpoint |
|---|---|
| `refs/heads/<b>` | `refs/heads/K/I/<b>` |
| any other ref `refs/<rest>` (DMW's archive refs, `refs/dmw/start`, tags) | `refs/tags/K/I/<rest>` |
| `refs/dmw/mirror/…` (a pull mirror's tracking refs), `refs/namespaces/…` (a push's intake) | left out |
| — | `refs/heads/dmw-checkpoint`: one commit holding `checkpoint.json`; HEAD names it |

IDs, not names: a rename moves nothing, and two repositories' `main` never meet (SC-22).

**D3 · The manifest, `checkpoint.json`.** The format, the project's ID and name, the time, the
main branch's name, what is left out, and per repository its ID, kind, name, whether it is
archived, its two restore refspecs and each kept ref with its checkpoint name and object.

**D4 · The download.** `GET /api/projects/{id}/checkpoint` returns one Git bundle named
`<project name in plain ASCII>-checkpoint-<YYYY-MM-DD>.bundle`. It is built without copying
objects: a staging repository borrows the project's objects (alternates, as the mirror
quarantine does), `git update-ref --stdin` sets the refs in one transaction, and
`git bundle create --all` writes the file, both under the hosting request deadline
(`[content.hosting] request_timeout_seconds`). One checkpoint is written at a time. Its folder
goes on any failure, after the file is sent, or with the next checkpoint once a day old.
Restoring by hand: `git clone --mirror <file>`, then `git push --mirror` to one's own Git; one
repository alone with `git fetch --no-tags <file> <its two restore refspecs>` (without
`--no-tags`, Git also follows the checkpoint's tags that point at what it fetched).

**D5 · Who.** Whoever may read the project's repositories (`read_repository`). The checkpoint
holds nothing that cloning each repository does not already give.

## Consequences

- People get the whole project in one step and keep their own copy in sync by hand, as
  Johannes asked; the server needs no outside credentials.
- The checkpoint's branch names on someone's own Git are long (kind and ID).
- The layout is outward-facing: changing it later means a `dmw-checkpoint/2`.
- **Later, when someone needs it** (requirements §11, "Designed in, built after the MVP"): the
  push-only copy to the owner's account would push this same repository. It needs the GitHub
  App's settings changed and an amendment to ADR-0035; neither is built.
- Not built: a size cap beyond the deadline; a checkpoint of the database (ADR-0027).
