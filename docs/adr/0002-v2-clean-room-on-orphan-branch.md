# ADR-0002: v2 as a clean-room redesign on an orphan branch

- Status: accepted
- Date: 2026-10-12
- Deciders: Johannes

## Context

The v1 refactor (PR #183, `refactor/datamodel-workflow`) grew to +189,743 / −32,328
lines across 1,142 files. It kept compatibility paths, aliases and tests for behaviour
that never shipped, and its plan was extended several times while it was being built
(see [v1 retrospective](../carry-over/v1-retrospective.md)). Refactoring it in place
would carry these forward.

## Options

1. **Continue PR #183** and clean it up. Keeps working code, but inherits its structure
   and review burden.
2. **New repository.** Clean history, but loses issue/PR context and the team's
   familiar remote.
3. **Orphan branch `v2` in HisQu/datamodel-workflow.** Clean history in the same repo.
   Feature branches `v2/<feature>` merge into `v2` by PR.

## Decision

Option 3. Design first (requirements → architecture → components), then decide per
component what to carry over from v1 through an explicit matrix. Nothing is carried over
by default.

## Consequences

- v1 stays runnable and deployed on `dev`/`main` until v2 replaces it.
- v2 has no compatibility obligations to v1 APIs or storage formats unless a requirement
  states one. Migrating existing data is a requirement to decide, not an assumption.
- The branch exists only locally until Johannes decides to push it.
