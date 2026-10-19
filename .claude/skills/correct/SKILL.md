---
name: correct
description: "Find the mistakes agents keep repeating in DMW v2 and make each one impossible: architecture first, then types, then a lint or import-linter contract whose error names the fix, then a test, and written rules (AGENTS.md, ADR, component spec) last. Prove each check fails on a real past mistake. Use for /correct, after Johannes or a reviewer corrects the same mistake twice, or when a rule in AGENTS.md has nothing enforcing it."
---
<!-- DMW adaptation: vendored from michael-denyer/pstack-claude@3cff27a (upstream cursor/plugins/pstack); see ../NOTICE.md. Description narrowed to DMW triggers and enforcers. -->

# Correct

<!-- DMW adaptation: "the operator" is Johannes or whoever is directing the session. -->
Johannes (or whoever directs the session) keeps correcting agents in this repo for the same mistakes. Change the repo so the next agent can't make them.

Assume every contributor is an agent that sees only the files it opened, copies the nearest example, and takes the shortest path that compiles. Design the repo so a change that looks right from one file is right for the whole repo.

<!-- DMW adaptation: DMW boundaries for every step of this skill. -->
## DMW boundaries

- Never commit, push or open a pull request yourself. Where this skill says "commit", propose the commit (files, message) to the parent agent or the user. Commit messages carry no AI attribution.
- Work in this checkout. Never create a separate git checkout; throwaway experiments go in a scratch folder outside the repo, deleted afterwards.
- Subagents start with the `t3-agents` MCP `spawn_agent` (or T3's `delegate_task` where that is the harness's tool), never the plain Agent tool. Pass AGENTS.md's rules in each handoff.
- When a fix would decide something hard to reverse (a new dependency, a module boundary, a data shape, a deleted capability), stop and present the options with their trade-offs. Johannes designs; you give input.

## Find the mistake classes

<!-- DMW adaptation: evidence limited to the repo; chat logs and external services only on request. -->
First, read recent commits and reverts (`git log`), AGENTS.md, `docs/open-questions.md`, ADRs and component specs, and code comments that explain workarounds. Read pull-request review comments, chat logs or external services (Slack, Notion and similar) only when the user asks. Group the mistakes into classes. A class counts once it has happened twice.

## Fix each class at the highest level that works

<!-- DMW adaptation: enforcers named for DMW's stack; written rules follow the top-down doc order. -->
1. **Eliminate it with architecture.** Give each piece of state one owner and each task one supported way. Hide internals so the wrong import fails: an import-linter contract in `server/pyproject.toml` for the Python server, module boundaries and package exports for TypeScript. Replace hand-synced lists with one source of truth. Delete old ways and dead code an agent would copy.
2. **Enforce it with types so the bad state can't be written.** If bad code still compiles, add a lint rule, import-linter contract or `just check` step whose error names the file, type, or function to use instead. If the pattern is already common, fail only when a change adds more.
3. **Test the behavior.** Fix or delete any test that still passes when the behavior it checks breaks, or that fails when only the internals change.
4. **Write the rule down last, only for judgment calls.** Nothing fails when an agent skips it. Put it at the highest DMW document that owns it, in top-down order: requirements → architecture (with an ADR when hard to reverse) → component spec (`docs/components/`) → AGENTS.md for working rules. A lower document never decides what a higher one leaves open; raise that as a `Q-…` in `docs/open-questions.md`. Draft ADRs as *Proposed*; Johannes accepts them.

## Fix and prove

<!-- DMW adaptation: commits are proposed, not made. -->
Then fix the most frequent classes now, one proposed commit each. Prove each new check fails on a real past mistake. Run the same command locally and in CI (`just check` locally). Exceptions go on the offending line with a reason, an expiry date, and a human's approval.

## Keep the rule table

Last, keep a table in AGENTS.md that pairs each rule with what enforces it:

| Rule | Enforced by |
| --- | --- |
| *e.g. the API layer never imports the store's internals* | *import-linter contract `api-not-store-internals`* |
| *a judgment call* | *written only: AGENTS.md / ADR-… / component spec* |

When Johannes corrects you, fix the mistake and add the rule. If the rule was already there and nothing enforces it, that's a repeat, so fix it at the highest level in the same change. Drop a rule once its mistake can't happen.

**Reply:** each class with its evidence, the level you picked, why a higher level didn't work, and the commits you propose.
