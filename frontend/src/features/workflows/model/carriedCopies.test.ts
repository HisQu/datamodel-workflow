import { describe, expect, it } from "vitest";
import type { WorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import type { ItemEdit } from "../../../api/content/changeSetsApi";
import { carrying, NO_CARRIED_COPIES, placementsOf, withSavedStep } from "./carriedCopies";

// Fictional versions: a library step, its copy saved twice in the drawer, a project step, and a library Workflow.
const LIBRARY_STEP = "11111111-1111-4111-8111-111111111111@aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
const COPY = "22222222-2222-4222-8222-222222222222@bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
const COPY_AGAIN = "22222222-2222-4222-8222-222222222222@cccccccccccccccccccccccccccccccccccccccc";
const OWN_STEP = "33333333-3333-4333-8333-333333333333@dddddddddddddddddddddddddddddddddddddddd";
const OWN_STEP_NEXT = "33333333-3333-4333-8333-333333333333@eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee";
const LIBRARY_FLOW = "55555555-5555-4555-8555-555555555555@ffffffffffffffffffffffffffffffffffffffff";

const DRAFT: WorkflowContent = {
  kind: "workflow",
  name: "Fictional process",
  description: "",
  structure: { kind: "sequence" },
  steps: [
    { key: "direct", step: COPY_AGAIN, role: "main", start: "automatic", input_bindings: {} },
    { key: "inner", workflow: LIBRARY_FLOW, role: "main" },
  ],
  exports: {},
  derived_from: null,
};

describe("carried copies (WD-1+3 D-8b)", () => {
  it("sends the Workflow's save with each copy the drawer made, by its source, at the copy's latest version, and the placements last submitted", () => {
    const saved: ItemEdit = { operation: "replace", item_id: "44444444-4444-4444-8444-444444444444", content: DRAFT, based_on: null };
    let copies = withSavedStep(NO_CARRIED_COPIES, LIBRARY_STEP, COPY);
    copies = withSavedStep(copies, COPY, COPY_AGAIN);
    copies = withSavedStep(copies, OWN_STEP, OWN_STEP_NEXT);
    const submitted = placementsOf(DRAFT);

    expect(submitted).toEqual({ direct: COPY_AGAIN, inner: LIBRARY_FLOW });
    expect(carrying(saved, copies, submitted)).toEqual({ operation: "carry", edit: saved, copies: [{ source: LIBRARY_STEP, version: COPY_AGAIN }], submitted });
    expect(carrying(saved, NO_CARRIED_COPIES, submitted)).toBe(saved);
  });
});
