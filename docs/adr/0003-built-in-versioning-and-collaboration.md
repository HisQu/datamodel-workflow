# ADR-0003: Built-in Git-based versioning with DMW's own reviews, issues and comments

- Status: accepted
- Date: 2026-10-19
- Deciders: Johannes
- Requirements: none written yet. Source: [Q-8](../open-questions.md#q-8--source-of-truth-for-the-data-model),
  [Q-21](../open-questions.md#q-21--what-one-review-covers),
  [Q-22](../open-questions.md#q-22--reviewing-linked-version-changes-together), and
  [Johannes's statements](../sources/johannes-intent-2026-10-19.md).

## Context

Anything the users put under versioning can need a review: steps, Workflows, the
ontology, few-shot examples, label lists. Linked changes that come up together are
reviewed together. Reviews work like Git pull requests: merge, send back, or scrap.
DMW must run fully locally, and GitHub must not be the only place versions live.
Teams also need issues and comments, and these must be able to point at DMW items such
as Thread entries, ontology classes and documents.

## Options

1. **GitHub as the store, as in v1.** Familiar, but needs a hosted service, cannot run
   locally, and its issues cannot point at DMW items.
2. **Embed a Git host (Forgejo or Gitea).** Free, and it brings pull requests and issues.
   But its comments attach only to repositories, files and lines. It adds a second user
   and permission system and a second UI to hide.
3. **Build a thin layer in DMW.** Use one Git repository per project on DMW's disk,
   driven through a Git library, for commits, branches, diffs, merges, logs and tags.
   Keep issues, comments and reviews in DMW's own database, able to point at any item.

## Decision

Option 3, accepted by Johannes on 2026-10-19 ("So yes we take it"). The Git features
DMW needs are few, and DMW has its own UI for them.

- One Git repository per project holds every versioned item as text.
- A proposal is a branch. A merge is a merge commit. A change set is one branch that
  touches several items.
- DMW is the only place reviews happen. Review records, issues and comments live in
  DMW and point at commits, branches or any other DMW item.
- Permissions and curators come from DMW's projects.
- Mirroring to an external Git host (Forgejo/Gitea, GitLab, GitHub) is optional, for
  publication and ODK checks. Changes pushed there from outside come back into DMW as
  a proposal branch for review.

## Consequences

- DMW runs locally with no extra service, and the version history is plain Git that
  any tool can read.
- One versioning and review mechanism serves every kind of versioned item.
- DMW must build diff and merge for Turtle that compares triples rather than text
  lines, so reviewers see meaningful changes and merge conflicts are found at the
  triple level. This is the main new work.
- Threads, users, memories, comments, review records and the call log are not in Git.
  Extracted data lives in the RDF stores.
- Which Git library to use, and the exact mirror and import rules, are open for the
  component specification.
