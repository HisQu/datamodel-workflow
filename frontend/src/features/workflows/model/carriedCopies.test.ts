import { describe, expect, it } from "vitest";
import type { ItemEdit } from "../../../api/content/changeSetsApi";
import { carrying, NO_CARRIED_COPIES, withSavedStep } from "./carriedCopies";

// Fictional versions: a library step, its copy saved twice in the drawer, and a project step.
const LIBRARY_STEP = "11111111-1111-4111-8111-111111111111@aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
const COPY = "22222222-2222-4222-8222-222222222222@bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
const COPY_AGAIN = "22222222-2222-4222-8222-222222222222@cccccccccccccccccccccccccccccccccccccccc";
const OWN_STEP = "33333333-3333-4333-8333-333333333333@dddddddddddddddddddddddddddddddddddddddd";
const OWN_STEP_NEXT = "33333333-3333-4333-8333-333333333333@eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee";
/** The Workflow version the editor opened. */
const OPENED = "44444444-4444-4444-8444-444444444444@ffffffffffffffffffffffffffffffffffffffff";

describe("carried copies (WD-1+3 D-8b)", () => {
  it("sends the Workflow's save with each copy the drawer made, by its source, at the copy's latest version", () => {
    const saved: ItemEdit = {
      operation: "replace",
      item_id: "44444444-4444-4444-8444-444444444444",
      content: { kind: "workflow", name: "Fictional process", description: "", structure: { kind: "sequence" }, steps: [], exports: {}, derived_from: null },
      based_on: null,
    };
    let copies = withSavedStep(NO_CARRIED_COPIES, LIBRARY_STEP, COPY);
    copies = withSavedStep(copies, COPY, COPY_AGAIN);
    copies = withSavedStep(copies, OWN_STEP, OWN_STEP_NEXT);

    expect(carrying(saved, copies, OPENED)).toEqual({ operation: "carry", edit: saved, copies: [{ source: LIBRARY_STEP, version: COPY_AGAIN }], opened: OPENED });
    expect(carrying(saved, NO_CARRIED_COPIES, OPENED)).toBe(saved);
  });
});
