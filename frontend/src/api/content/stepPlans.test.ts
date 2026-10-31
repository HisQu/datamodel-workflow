import { describe, expect, it } from "vitest";
import { JsonContractError } from "../http/jsonDecoding";
import { readStepPlan } from "./stepPlans";

// Spec: WD-4 L-1b (the product lead's decision, 31 Oct): a plan's input filled by an earlier step's
// output carries module C's summary, read through the generated validator; the shape has one owner.
const plan = (input: Record<string, unknown>) => ({
  step_key: "review",
  name: "Review",
  step_kind: "human",
  ready: true,
  waits_for: [],
  reasons: [],
  inputs: [{ name: "annotations", label: "Annotations", description: "", accepts: [], required: true, default: null, ...input }],
  asked: [],
  needs_person: true,
  uses_llm: false,
});

describe("a planned input an earlier step filled", () => {
  it("holds what that step made at a glance, never as a value an editor takes", () => {
    const summary = { name: "result", kind: "annotations", entry: 9, count: 3 };
    const [input] = readStepPlan(plan({ value_source: "wired_output", value: summary })).inputs;
    expect(input?.made).toEqual(summary);
    expect(input?.value).toBeNull();
  });

  it("refuses a summary that breaks C's schema", () => {
    expect(() => readStepPlan(plan({ value_source: "carried_output", value: "Annotations of document fictional-1 with label list fictional-2:" }))).toThrow(JsonContractError);
  });

  it("keeps a value another source gives as that value", () => {
    const [input] = readStepPlan(plan({ value_source: "workflow_default", value: "Keep it short." })).inputs;
    expect(input?.value).toBe("Keep it short.");
    expect(input?.made).toBeNull();
  });
});
