---
name: correct
description: "Find the mistakes agents keep repeating in DMW v2 and make each one impossible: architecture first, then types, then a lint or import-linter contract whose error names the fix, then a test, and written rules (AGENTS.md, ADR, component spec) last. Prove each check fails on a real past mistake. Use for /correct, after Johannes or a reviewer corrects the same mistake twice, or when a rule in AGENTS.md has nothing enforcing it."
---
<!-- DMW adaptation: vendored from michael-denyer/pstack-claude@3cff27a (upstream cursor/plugins/pstack); see ../NOTICE.md. Description narrowed to DMW triggers and enforcers. -->

# Correct

<!-- DMW adaptation: "the operator" is Johannes or whoever is directing the session. -->
Johannes (or whoever directs the session) keeps correcting agents in this repo for the same mistakes. Change the repo so the next agent can't make them.

Assume every contributor is an agent that sees only the files it opened, copies the nearest example, and takes the shortest path that compiles. Design the repo so a change that looks right from one file is right for the whole repo.

<!-- DMW adaptation: DMW's workspace, delegation and decision rules apply by reference; only this skill's own boundaries are listed. -->
## DMW boundaries

- Follow [AGENTS.md](../../../AGENTS.md) for workspace, delegation and decision rules, including who commits and who decides what is hard to reverse.
- Throwaway experiments go in a scratch folder outside the repo, deleted afterwards.

## Find the mistake classes

<!-- DMW adaptation: evidence limited to the repo; chat logs and external services only on request. -->
First, read recent commits and reverts (`git log`), AGENTS.md, `docs/open-questions.md`, ADRs and component specs, and code comments that explain workarounds. Read pull-request review comments, chat logs or external services (Slack, Notion and similar) only when the user asks. Group the mistakes into classes. A class counts once it has happened twice.

## Fix each class at the highest level that works

<!-- DMW adaptation: enforcers named for DMW's stack; written rules follow the top-down doc order. -->
1. **Eliminate it with architecture.** Leave one owner per job ([the shared design lens](../architect/references/design-red-flags.md#one-owner-per-job)). Hide internals so the wrong import fails: an import-linter contract in `server/pyproject.toml` for the Python server, module boundaries and package exports for TypeScript. Delete old ways and dead code an agent would copy.
2. **Enforce it with types so the bad state can't be written.** If bad code still compiles, add a lint rule, import-linter contract or `just check` step whose error names the file, type, or function to use instead. If the pattern is already common, fail only when a change adds more.
3. **Test the behavior.** Fix or delete any test that still passes when the behavior it checks breaks, or that fails when only the internals change.
4. **Write the rule down last, only for judgment calls.** Nothing fails when an agent skips it. Put it in the highest DMW document that owns it, following AGENTS.md's top-down order and decision rules; working rules go to AGENTS.md.

## Fix and prove

Then fix the most frequent classes now, one commit each. Prove each new check fails on a real past mistake. Run the same command locally and in CI (`just check` locally). Exceptions go on the offending line with a reason, an expiry date, and a human's approval.

<!-- DMW adaptation: upstream's rule table in AGENTS.md is dropped; a check states its rule where it lives (AGENTS.md, `ratchet-baselines`). -->
## When Johannes corrects you

Fix the mistake. If it already happened before, or a written rule already covers it, it is a repeat: fix it at the highest level above in the same change, and write a rule only for what no check can catch. A check states its rule in its error and its baseline reasons. Drop a written rule once its mistake can't happen.

**Reply:** each class with its evidence, the level you picked, why a higher level didn't work, and the commits.
