---
name: blast-radius
description: "Find what a change could break somewhere else before it ships, beyond the diff, and prove the one fact it's safe because of by running real code in a scratch folder. Before designing, check legacy v1 and other HisQu branches for a working component that already does the job. Use for 'blast radius of X', 'what could this break', reviewing a small DMW diff you don't trust, or a brief that asserts something about existing code ('make X public', 'X already handles Y', 'we need a new X') before you design against that assertion."
---
<!-- DMW adaptation: vendored from michael-denyer/pstack-claude@3cff27a (upstream cursor/plugins/pstack); see ../NOTICE.md. Description adds the reuse check and scratch-folder proofs. -->

# Blast radius

Find what a change breaks somewhere else, before it ships. Use for "blast radius of X", "what could this break", or reviewing a small diff you don't trust yet. Run it before design, not only before shipping, when a brief asserts something about existing code ("make endpoint X public"): the assertion is a hypothesis, and the consumer census is what decides the design.

<!-- DMW adaptation: pstack's `how` and `why` skills are not vendored; their jobs are named instead. -->
It complements two other questions: what the code does, and why it is shaped that way (git history, ADRs, component specs). Blast radius tells you what it breaks somewhere else.

Listing the callers is not the job. The agent can grep those in a second. The job is the breakage grep won't show you.

<!-- DMW adaptation: DMW boundaries for every step of this skill. -->
## DMW boundaries

- Proof scripts run in a scratch folder outside the repo (for example under `%TEMP%`), never inside the checkout and never in a separate git checkout. Delete the scratch folder when done.
- `../legacy/` is read-only. Read it; never commit, clean or run its scripts there.
- Never commit, push or open a pull request yourself; propose them to the parent agent or the user. No AI attribution.
- Subagents start with the `t3-agents` MCP `spawn_agent` (or T3's `delegate_task` where that is the harness's tool), never the plain Agent tool.
- Read chat logs or external services (Slack, Notion and similar) only when the user asks. Use test databases with fictional fixtures only.
- When the result points at a decision that is hard to reverse, stop and present the options with their trade-offs. Johannes designs.

<!-- DMW adaptation: reuse check added before any design. -->
## Check for a working component first

Before designing anything new, look for something that already does the job:

1. `../legacy/` (v1, read-only). Cite it as `legacy/<group>/<repo>/<path>`.
2. The other branches of HisQu/datamodel-workflow, listed in `docs/carry-over/v1-branches.md`, and the rows of `docs/carry-over/carry-over-matrix.md`.
3. Other HisQu components that v2 already reuses through their own repos (for example GTA and the embedding service).

If a working component exists, the result is a reuse-versus-rebuild trade-off for Johannes: what each option costs, what it breaks, and what it locks in. Never rebuild silently. This is the GTA lesson; see `docs/adr/0020-llm-api-access-through-gta.md` once that ADR exists.

## Don't trust your own writeup

A blast-radius writeup that sounds right is worthless. It reads as convincing whether or not it's true. So don't hand back the writeup. Find the one or two facts the whole thing depends on and prove them by running code.

### How sure are you

For each fact the change's safety depends on, get it as far down this list as is cheap, and say where it stopped.

1. You said so. Worthless on its own.
2. You pointed at the line. A real `file:line`, or the library's own source.
3. You showed the bad case can't happen. You walked the failure step by step and it doesn't reach.
4. You ran it. A script or test that calls the real code and fails loud if you're wrong.
5. You reproduced it in the running app.

Step 4 is usually one small script, written in a scratch folder, that imports the same library the app ships and calls the exact function you're worried about.

## Steps

<!-- DMW adaptation: step 1 reads local git history instead of the `why` skill's PR lookup. -->
1. Read the change. The diff, the symbols it adds, changes, and deletes, and what it now does differently, including the part the diff doesn't spell out. Use `git log` and `git show` for its history; read pull-request discussion only when the user asks.
2. Find the one fact it's safe because of. Most changes that look risky are safe because of a single fact, like "this call only drops already-dead cache entries and does nothing else". Find that fact. If it holds, most risky cases are cleared at once. Spend your time here, not on a long list of maybes.
<!-- DMW adaptation: DMW's own seams named (protocol schemas, generated types, connector, graph store). -->
3. Look where grep stops. Read the source of the library you call, and check its pinned version and any local patch. Work out when things run: microtasks, unmount and teardown, async tasks. Follow what a symbol search misses: the JSON an API returns, a DB column, a wire format (`schema/`, the connector protocol and its generated types), another language reading the same bytes (Python server, TypeScript connector and frontend), a feature flag, code three hops downstream.
4. Be honest about each risk. Give it a real chance of happening and a real cost if it does. Keep the risks you confirmed. List the ones you checked and cleared separately. Cite a real `file:line`, a search that finds nothing is still an answer, and never make up a caller or an API.
5. Prove the one fact. Write a script or test in a scratch folder that runs the real code, run it, and paste what happened.
<!-- DMW adaptation: pstack's `arena` skill is not vendored; parallel reviewers start through t3-agents. -->
6. For a big or wide change, ask more than one model the same question through `spawn_agent`, each read-only, and merge the answers. Different models catch different real bugs.

## What to hand back

- **What it does.** What changed, including the part that isn't obvious.
- **Reuse check.** What already exists in `legacy/`, other branches or HisQu components, and the reuse-versus-rebuild options if anything does.
- **The one fact it's safe because of.** State it, say which step you got it to, and show the proof. If you couldn't prove it, write unproven.
- **Risks.** Each names how it breaks, the `file:line`, how likely and how bad, and how to check. Paste the proof for the ones that matter.
- **Cleared.** What you checked and why it's fine.
- **Before you merge.** The cheapest test or repro that catches the real bug, including the script you wrote.

<!-- DMW adaptation: pstack's `unslop` skill replaced by AGENTS.md's writing rules. -->
Write it in plain English with short sentences (AGENTS.md's writing rules), cite real code, and use fictional or sanitized content only.

**Reply:** the writeup above, with the one safety fact either proven or marked unproven, and confirmation that the scratch folder is gone.
