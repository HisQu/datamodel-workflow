import { describe, expect, it } from "vitest";
import type { WorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import type { ItemEdit } from "../../../api/content/changeSetsApi";
import {
  carrying,
  carrySession,
  openedSession,
  placementsOf,
  type CarrySession,
  type CarrySessionEvent,
} from "./carriedCopies";

// Fictional versions: a library step, its copies, a project step, and a library Workflow that also runs the step.
const LIBRARY_STEP = "11111111-1111-4111-8111-111111111111@aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
const COPY = "22222222-2222-4222-8222-222222222222@bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
const COPY_AGAIN = "22222222-2222-4222-8222-222222222222@cccccccccccccccccccccccccccccccccccccccc";
const OTHER_COPY = "66666666-6666-4666-8666-666666666666@cccccccccccccccccccccccccccccccccccccccc";
const OWN_STEP = "33333333-3333-4333-8333-333333333333@dddddddddddddddddddddddddddddddddddddddd";
const OWN_STEP_NEXT = "33333333-3333-4333-8333-333333333333@eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee";
const LIBRARY_FLOW = "55555555-5555-4555-8555-555555555555@ffffffffffffffffffffffffffffffffffffffff";

function workflow(...uses: WorkflowContent["steps"]): WorkflowContent {
  return {
    kind: "workflow",
    name: "Fictional process",
    description: "",
    structure: { kind: "sequence" },
    steps: uses,
    exports: {},
    derived_from: null,
  };
}
const directly = (step: string) =>
  ({ key: "direct", step, role: "main", start: "automatic", input_bindings: {} }) as const;
const inner = { key: "inner", workflow: LIBRARY_FLOW, role: "main" } as const;

function saved(draft: WorkflowContent): ItemEdit {
  return { operation: "replace", item_id: "44444444-4444-4444-8444-444444444444", content: draft, based_on: null };
}

function after(session: CarrySession, ...events: CarrySessionEvent[]): CarrySession {
  return events.reduce(carrySession, session);
}

describe("the carry session (WD-1+3 D-8b)", () => {
  it("sends the Workflow's save with each copy the drawer made, by its source, at the copy's latest version, and the placements last submitted", () => {
    const draft = workflow(directly(COPY_AGAIN), inner);
    const session = after(
      openedSession(workflow(directly(LIBRARY_STEP), inner)),
      { type: "stepSaved", edited: LIBRARY_STEP, saved: COPY },
      { type: "stepSaved", edited: COPY, saved: COPY_AGAIN },
      { type: "stepSaved", edited: OWN_STEP, saved: OWN_STEP_NEXT },
    );

    expect(carrying(saved(draft), session)).toEqual({
      operation: "carry",
      edit: saved(draft),
      copies: [{ source: LIBRARY_STEP, version: COPY_AGAIN }],
      submitted: { direct: LIBRARY_STEP, inner: LIBRARY_FLOW },
    });
    expect(carrying(saved(draft), openedSession(draft))).toEqual(saved(draft));
  });

  // Sol 4b r5 S5: a placement added, saved and discarded must not continue in that save's copy.
  it("starts again as opened on Discard, so a placement added after it isn't continued in a discarded save's copy", () => {
    const opened = workflow(directly(LIBRARY_STEP));
    const added = workflow(directly(COPY), inner);
    const session = after(
      openedSession(opened),
      { type: "stepSaved", edited: LIBRARY_STEP, saved: COPY },
      { type: "workflowSaved", submitted: placementsOf(added) },
      { type: "discarded", opened },
      { type: "stepSaved", edited: LIBRARY_STEP, saved: OTHER_COPY },
    );

    expect(carrying(saved(workflow(directly(OTHER_COPY), inner)), session)).toMatchObject({
      copies: [{ source: LIBRARY_STEP, version: OTHER_COPY }],
      submitted: { direct: LIBRARY_STEP },
    });
  });
});
