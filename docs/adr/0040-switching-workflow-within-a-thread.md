# ADR-0040: Switching Workflow within a Thread, fed by the outputs so far

- Status: proposed; built provisionally, awaiting acceptance. The orchestrator chose the
  options below on 29 Oct (D1 to D5) from his decision F126. Johannes accepted Decision 8,
  the withdrawal of a waiting request, on 29 Oct.
- Date: 2026-10-29
- Decider: Johannes
- Requirements: F126 ([his words](../sources/johannes-intent-2026-10-27-frontend.md#switching-workflow-at-any-step-with-the-outputs-so-far-as-inputs-f126-29-oct)),
  F28, F99 and W-7 (B), F105, F123; ADR-0032 (typed inputs and outputs); threads.md T-3, T-7, T-10.

## Context

His decision F126, "really important": at any step a person can "deviate from the selected
workflow by choosing a different workflow with the respective input artefacts that we have at
that step as outputs from the previous steps", and the Thread "shows which workflows are
compatible, and which inputs are missing and which outputs are currently produced". F105 asks for
"the same agent thread".

What was built before: a fork onto another *version of the same* Workflow (T-10), and
`workflow_event: started`, which attached a Workflow to a free Thread only. A Thread kept its
outputs by step key and never cleared them, so a new Workflow sharing a step key would have read
the old Workflow's output as its own wire.

## Options

The record:

1. **Widen `workflow_event: started` (chosen).** A switch is the same fact as an attach, "a
   Workflow starts on this Thread", while another was followed. One entry kind; the Thread, its
   history and its agent session go on.
2. **A new entry kind `workflow_switched`, with epochs.** A second way to start a Workflow in a
   Thread; the epoch's identity is the `started` entry's number anyway.
3. **A fork onto the other Workflow.** One Workflow per Thread stays true, but the person lands in
   a new Thread (new title, saved until attached, a fresh agent session): against "in your thread"
   and F105.

The presentation: inside the steps card (chosen); chips over the composer after each step (more
guiding, but noisy, against P-C); an item in the step's Change menu only (hidden, and the outputs
don't show).

## Decision

1. **The entry.** `workflow_event: started` gains optional fields, left out when empty, so older
   entries keep their bytes and digests:
   - `from_workflow`: the Workflow left; absent on a free Thread;
   - `after_step`: its furthest step that was done or skipped;
   - `carried`: `{destination, entry, part}` for each output made so far that fills an input
     of the Workflow started;
   - `input_values`: values given, by destination, as a start's;
   - `supersedes`: the waiting human request the switch withdraws (RF-03, as a rerun's).
2. **The fold.** The left Workflow's latest step outputs move aside (`earlier_outputs`), so
   the new Workflow's steps never read them under a key they share. The carried outputs
   fill its slots (`carried`); a branch onto another version of it drops them, as it drops
   the start's values (T-10). Progress restarts on the new Workflow: its first step is due
   and nothing runs by itself, as at a fork (T-7). The Workflows left are kept in order, each
   with the step it was left after (`departures`); the view reads them to word the switches and
   to name the steps of earlier entries. A switch that names a Workflow
   other than the one followed, or an output not made, is `thread_log_invalid`.
3. **The match has one owner** (`content/process/declarations/fitting.py`). F123's
   `started_from` becomes `begins_with`: what an eligible Workflow's first step must take one
   of. A start passes its documents; a switch passes the outputs made so far, or the start's
   documents while nothing was made. An output may be any of the types its step version
   declares for the part, narrowed to its value kind, and an input takes it only if it takes
   each (D7). The start and the switch share `prepare` (`PrepareIntent.made`, `carried`).
4. **The carry** (`input_sources.carry_candidates`). Each slot of the *first* step that
   nothing else fills (no run value, no wire to the Workflow's own steps, no default) takes
   the newest output it takes, unless the person chose another fitting one. It is planned
   and run as `carried_output`. A later step's slot is not carried; it is asked when the
   step is due (W-7 B). The walk showed why: with text outputs, a later step's text input
   "Audience" took the notes, and the person couldn't type an audience over a carried value.
   An optional slot is not carried either (15 Dec, built provisionally, awaiting acceptance):
   it may stay empty, so an output that only has its type is a guess; a walk filled an
   optional comment with the findings made before.
5. **Missing.** A required input with no source after the carry, the bindings, the defaults and
   the Workflow's own earlier steps. "Missing now" (the first step) is given in the switch and
   holds it, as F101 holds a start. "Needed later" is asked at its step (W-7 B).
6. **Refusals.** An open turn (`thread_busy`). A batch item's Thread follows its batch's
   Workflow, so a switch there is refused (`invalid_value`, rule `batch_item`), and the view
   says why.
7. **The view.** "Switch Workflow…" in the steps card opens the start's chooser inline, listing
   the compatible Workflows, each with "Uses / Missing now / Needed later". Choosing one shows
   its inputs as the start does, with the carried outputs filled in, and moves the focus to them
   (F98); its card then words the person's choices, and the sentence by Switch says what still
   holds it. Where several outputs fit an input, each choice names its step, entry and how it
   begins. "Outputs so far" folds at
   the card's foot. The log says "Switched from A to B after ‹step›". A free Thread gets the
   same switch as "Choose a Workflow…".
8. **A waiting request is withdrawn** (Johannes, 29 Oct, about 13:00: "accept all the
   recommendations yes", on the orchestrator's list that named this one;
   [his words](../sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening)).
   A switch while a person step waits withdraws its request (RF-03, `supersedes`), and the
   switch warns of it before the person switches. Any approvals a multi-reviewer step had
   collected so far (ADR-0026-D2) go with it: they stay in the history but settle nothing.
   A switch doesn't wait for a review that is partly approved.

## Consequences

- No stored data changes shape. `started` was written only on free Threads before, where
  nothing moves aside, so old logs fold as before (a fold test proves it).
- A Thread may follow several Workflows over its life. Lists and the run page show the current
  one; the earlier ones show as a line each in the steps card and in the log.
- Follow-ups: switching inside a batch item's Thread; a fork onto another Workflow could take
  the same `carried` record; an agent tool that lists the compatible Workflows.
