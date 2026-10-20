---
name: architect
description: "Sketch types, signatures, and module structure for a DMW v2 component before code, compare at least two candidate shapes, stop for Johannes's sign-off, then implement against the agreed sketch and record departures as 'As built'. Use for /architect, 'architect this', 'design this', a new component or milestone from architecture §9, or non-trivial work where jumping to code would lock in the wrong shape."
---
<!-- DMW adaptation: vendored from michael-denyer/pstack-claude@3cff27a (upstream cursor/plugins/pstack); see ../NOTICE.md. Description adds the mandatory checkpoint and DMW triggers. Platform-mapping lines for other agent runtimes removed. -->

# Architect

Sketch types, function signatures, class shapes, and module boundaries with `not implemented` bodies and pseudocode. Synthesize across multiple model perspectives, then fill in code against the chosen sketch.

<!-- DMW adaptation: DMW boundaries for every phase of this skill. -->
## DMW boundaries

- Johannes designs; agents give input. Phase C is mandatory. When any step would decide something hard to reverse, stop and present the options with their trade-offs.
- Work top-down: requirements → architecture → component specs → code. A sketch never decides what a higher document leaves open; raise it as a `Q-…` in `docs/open-questions.md`.
- Subagents and candidate runners start with the `t3-agents` MCP `spawn_agent` (or T3's `delegate_task` where that is the harness's tool), never the plain Agent tool. Pass AGENTS.md's rules in each handoff.
- Candidates are drafted in scratch folders outside the repo, one per runner. Never create a separate git checkout or a candidate branch. Delete the scratch folders when done.
- Never commit, push or open a pull request yourself. Propose commits to the parent agent or the user. No AI attribution.
- Read chat logs or external services (Slack, Notion and similar) only when the user asks.

## Start

Open a todolist with one entry per phase before starting.

1. Ground
2. Sketch
3. Agree
4. Implement
5. Scrap

## Phase A: Ground the problem

<!-- DMW adaptation: pstack's `how` and `why` skills are not vendored; grounding uses DMW's own documents and v1 evidence. -->
Build a real mental model of every system the new code touches. Read the requirement rows (`docs/requirements.md`), the architecture section, the ADRs and the component spec that own this work, then the code. Naming a file isn't grounding. Write down how the touched subsystems work: their data, their owners, and their boundaries. If the design redefines ownership or layering, also find out why the existing shape is what it is (git history, ADRs) so the rationale becomes a constraint, not a guess.

Check `../legacy/` (read-only), the branches in `docs/carry-over/v1-branches.md` and the carry-over matrix for a working component that already does the job. If one exists, the first design question is reuse versus rebuild, and it goes to Johannes in Phase C.

Skip Phase A only when the work is genuinely greenfield with no surrounding system to integrate.

## Phase B: Sketch

<!-- DMW adaptation: pstack's `arena` skill and model sheet replaced by parallel runners through t3-agents, each in its own scratch folder. -->
Start at least two candidate runners through `spawn_agent`, on different models where available. Give each the design-sketch task, the Phase A grounding, [`references/runner-prompt.md`](references/runner-prompt.md) as its prompt, and its own scratch folder outside the repo. Then compare the candidates and synthesize one design.

Design it twice. Require at least two structurally distinct candidates before synthesis, even when the first looks sufficient. Whole-shape alternatives, not point fixes inside one shape.

Screen every candidate against [`references/design-red-flags.md`](references/design-red-flags.md) before synthesis. Assume the next contributor is an agent that sees only the files it opened, copies the nearest example, and takes the shortest path that compiles. Prefer the design where a change that looks right from one file is right for the whole repo.

Compare viable candidates on interface depth. Prefer the design that hides more complexity behind a smaller, simpler public surface. A rich interface can keep call chains short by concentrating capability instead of scattering it across layers.

Record which candidate became the base, what was taken from the others, and what was rejected and why. That fills the rationale's "Synthesis decision" section.

## Phase C: Agree (mandatory)

<!-- DMW adaptation: upstream makes this checkpoint opt-in; in DMW it is mandatory because Johannes designs. -->
Always stop here. Present the synthesized design to Johannes (or the parent agent, which passes it on): the usage sketch, the shape, the alternatives with their trade-offs, any reuse-versus-rebuild option, and the open questions. Wait for sign-off before writing implementation code.

<!-- DMW adaptation: rationale lands in DMW documents with stable IDs. -->
Put the rationale where DMW keeps it, in plain English with stable IDs:

<!-- DMW: seven proposed ADRs were built before acceptance (audit AUD-49). -->
- a hard-to-reverse decision → a *Proposed* ADR in `docs/adr/` (from `0000-template.md`); Johannes accepts it. Phase D builds on it only after acceptance, or as "built provisionally, awaiting acceptance" (AGENTS.md, Decisions);
- the component's shape, contracts and usage → its spec in `docs/components/`;
- anything Johannes must decide → a `Q-…` entry in `docs/open-questions.md`.

The agreed sketch can be proposed as its own commit, as a "scaffold first" step. Planned and scoped breakage during fill-in is fine.

If Johannes pushes back on the shape (here or later), treat that as Phase A evidence. Re-ground and re-run Phase B before writing more code.

## Phase D: Implement against the sketch

Replace `not implemented` bodies with code, pseudocode with logic. The agreed sketch is the contract. Deviations from it are signal to surface, not friction to absorb silently. If a function needs a parameter the sketch didn't anticipate, ask whether the sketch was wrong, the requirement was missed, or the implementation is overreaching.

<!-- DMW adaptation: accepted deviations are recorded as "As built" sections in the owning DMW document. -->
Before closing each implementation unit or handing its contract to the next worker, compare accepted deviations with the agreed behavior contracts, interfaces, and responsibility assignments. Once Johannes (or the review process Johannes named) accepts a change, record it in an **As built** section of the component spec, or of the ADR when the decision itself moved, and update the affected contracts there. Record the acceptance source. A change from raising an error to returning a refusal must update the outcome contract before the next unit begins.

For a local deviation that leaves the shared contract intact, record the decision and why the design still holds; a local variable rename need not rewrite the architecture. Keep unaccepted changes and unresolved disagreements visible as open questions. Do not call the unit reconciled while the next worker would receive contradictory instructions, or edit the specification merely to justify what was implemented. Use the existing component spec rather than a parallel record per unit. Repeated structural deviations still trigger Phase E.

## Phase E: Scrap when the architecture is wrong

If implementation keeps producing friction the sketch can't absorb, throw the sketch out. Don't bolt fixes onto a wrong design; redesign from first principles and fix root causes.

The signal is a *pattern*, not single instances. Tells:

- The same shape of workaround appearing repeatedly across unrelated code.
- Multiple unrelated edge cases that all need special-case branches.
- Types that need escape hatches (`any`, casts, optional fields always set in practice) to compile.
- The "we need a lock" reflex when the sketch said the state wasn't shared.
- Callers having to know the abstraction's internal rules to use it.
- Two or more independent Phase D deviations of the same shape across the implementation.

Use judgment. A few edge cases don't condemn an architecture. Some problems are legitimately complex. Complexity in the data is not complexity in the design.

<!-- DMW adaptation: scrapping a design agreed with Johannes goes back through Phase C. -->
When you scrap:

1. Re-ground (Phase A) over what's been built.
2. Redesign as if the new constraints had been day-one assumptions.
3. Subtract before adding. The new sketch should be smaller than the old one before it grows.
4. Return to Phase B, then Phase C: a new shape needs Johannes's sign-off again.

## Outputs

The caller's usage is written first and the type sketch derived from it. One file with new types and signatures for small changes. Module map plus type definitions for larger work. Keep files under about 500 lines and grouped by concern (AGENTS.md). The rationale ships alongside, shaped per [`references/rationale-template.md`](references/rationale-template.md), and lands in the DMW documents named in Phase C.

<!-- DMW adaptation: upstream "Models" and "Reasoning effort" sections (pstack-models.md override sheet) removed. -->
