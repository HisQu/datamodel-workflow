# ADR-0047: A step can be skipped only when no later step needs what it delivers

- Status: taken by the orchestrator on Johannes's delegation of 19 Nov 15:27; he may reverse
- Date: 2026-11-15 (draft), 2026-11-19 (taken)
- Deciders: Johannes (delegated to the orchestrator)
- Requirements: FR-WF-4, NFR-7. Detail: [threads.md](../components/threads.md) (step states,
  `due → skipped`, `failed → skipped`; "As built: skipping a waiting human step"). Issue #192,
  a tester's comment asking for a confirmation before Skip.

## Context

Johannes, 13 Nov 20:12, after hearing that "Skip" is offered on any step that is due or has failed:

> That sounds like a conceptual error, this is probably best designed only with optional steps
> How can we guarantee inputs that previous steps deliver otherwise

As built (read, not run): any due or failed step can be skipped. A later step whose required input was never
produced then does not run; it shows "needs input" until a person gives it. So a skip can quietly stop the Run
further down, and the person learns it only there. Batch runs also use "skip" for a person's review step that is
answered at the end, which is a different thing under the same name.

FR-WF-4 says a person can always leave the Workflow path. That stays true without Skip: a person can leave the
path, run any step ad hoc, or switch the Workflow (ADR-0040).

## Options

1. **A confirmation before Skip** (the tester's request). Keeps the fault and adds a click.
2. **Skip only where nothing later needs the step (taken).** The server decides it from the process schema.
3. **Skip anywhere, and later steps get an empty input.** Guarantees nothing; a step that requires an input
   would run on nothing.
4. **Remove Skip.** A step that runs only on request could then never be passed over; the Run could not complete.

## Decision

1. **Skip is offered only on a step whose outputs no later step requires.** That is a step that runs only on
   request, or one whose outputs feed optional inputs only. The server works it out from the process schema and
   refuses any other skip; the screen does not offer it.
   Built so far: the refusal covers due and waiting steps. A failed step can still be skipped until D2 is built,
   because Skip is today the only way to move a Run past a step that cannot succeed; D2's package removes the exception.
2. **A required step gets "Give its result yourself" instead.** The person supplies the step's output. It is typed
   and checked like the step's own output and recorded as given by that person. Later steps then have their
   inputs, and the log says where they came from.
3. **A review answered at the end is a deferral, with its own name.** A batch run that leaves a person's review
   for the end defers it; the review still happens, and it is no longer shown as skipped.
4. **Earlier Runs keep their history.** A Run that already holds a skipped required step shows it as recorded and
   keeps today's "needs input" on the later step. Nothing stored is rewritten.

## Consequences

- No confirmation dialog is needed: a skip that is offered can no longer break a later step, and a skipped step
  can still be run later.
- The state rules in `threads.md` gain the refusal and the deferral; `dmw-process.ttl` moves in the same commit
  (the ontology moves with DMW).
- Whether a deferral needs a new stored value or can be written with today's values is not checked; if it needs
  one, that is a stored-format change and comes back to Johannes before it is built.
- "Give its result yourself" reuses the existing ad hoc run with explicit inputs where it fits; not checked how
  much of it exists for outputs.
- Size guess: 200 to 350 net source lines, server and web app, plus tests. Deploy only.

## As built (19 Nov 2026)

- D1: module B's plan says which later inputs only a step's output fills (`step_needs.needed_steps`); module C
  refuses the skip (`step_output_needed`), the Run view leaves Skip out, and a run to a step runs such a step on
  the way. The process graph states it per placement (`dmwp:skippable`).
- D2: not built; its own package, with its stored event shown to Johannes first.
- D3: needs no stored value. A batch's deferral writes today's `skipped` event; a review passed over that a later
  step accepting knowledge data takes up shows as "Deferred" (`deferred`), worked out from the process schema and
  the log. Acceptance takes up every review of the result's chain that was passed over. Known limit: a batch unit
  Run whose review the parent Run's vita review takes up (E4) still shows it as "Skipped", as its own process
  schema has no step that takes it up.
  A review passed over hands on, unreviewed, what it reviewed as its result (`value_sources.handed_on`), so no
  step needs it; an agent or tool step only that fills waits to be run (cut 1b, the orchestrator, 19 Nov).
- D4: nothing stored is rewritten. An earlier Run's skipped review before an acceptance step now reads "Deferred",
  which is true of it: its acceptance takes the review up.
  Its passed-over review hands on too: its acceptance step asks the curator at the server's next start, and
  nothing automatic starts there (the orchestrator, 19 Nov 18:23; a departure from "keeps what it shows").
