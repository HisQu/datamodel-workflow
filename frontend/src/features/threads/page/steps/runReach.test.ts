import { describe, expect, it } from "vitest";
import type { StepPlan } from "../../../../api/content/stepPlans";
import type { StepProgressState } from "../../../../api/threads/threadDecoders";
import type { StepKind } from "../../../workflows/graph/stepKind";
import { runReach } from "./runReach";

// Spec: decisions-frontend.md F100. "Run all" runs the whole Workflow; "Run to here" once all
// inputs are set, defaults chosen, and no person's step or input lies before the step.

const KINDS: Readonly<Record<string, StepKind>> = {
  annotate: "agent",
  review: "person",
  slice: "tool",
  plan: "agent",
  propose: "agent",
  check: "tool",
};

function plan(stepKey: string, missing = false): StepPlan {
  return {
    stepKey,
    name: stepKey,
    stepKind: KINDS[stepKey] === "person" ? "human" : "agent",
    ready: !missing,
    waitsFor: [],
    reasons: missing ? [{ code: "missing_input", input: "labels", accepts: [] }] : [],
    inputs: [],
    asked: [],
    prompt: null,
    llmRequirements: null,
    needsPerson: KINDS[stepKey] === "person" || missing,
    usesLlm: KINDS[stepKey] !== "person",
  };
}

/** Steps that start only when someone starts them; the rest start by themselves. */
const ON_REQUEST: ReadonlySet<string> = new Set(["assess"]);

function reach(
  progress: Record<string, StepProgressState>,
  currentKey: string,
  missing: readonly string[] = [],
  state: "ready" | "needsInput" | "running" = "ready",
  skips: Readonly<Record<string, readonly string[]>> = {},
) {
  return runReach({
    progress,
    current: { stepKey: currentKey, position: Object.keys(progress).indexOf(currentKey) + 1, state },
    kindOf: (stepKey) => KINDS[stepKey] ?? null,
    startOf: (stepKey) => (ON_REQUEST.has(stepKey) ? "on_request" : "automatic"),
    plans: new Map(Object.keys(progress).map((stepKey) => [stepKey, plan(stepKey, missing.includes(stepKey))])),
    skips,
  });
}

describe("runReach", () => {
  it("runs to no step past a person's step, and Run all to the last one", () => {
    const result = reach(
      { annotate: "due", slice: "not_due", review: "not_due", plan: "not_due", propose: "not_due" },
      "annotate",
    );
    // The run reaches the review, which waits for its person; nothing is offered past it.
    expect([...result.runTo]).toEqual(["slice", "review"]);
    expect(result.runAll).toBe("propose");
  });

  it("offers nothing past a step that lacks an input", () => {
    const result = reach({ annotate: "due", slice: "not_due", plan: "not_due", propose: "not_due" }, "annotate", [
      "plan",
    ]);
    expect([...result.runTo]).toEqual(["slice"]);
    expect(result.runAll).toBeNull();
  });

  it("offers nothing while the current step itself needs an input", () => {
    // "Needs input" is the current step's plan naming a missing input.
    const result = reach({ annotate: "due", slice: "not_due" }, "annotate", ["annotate"], "needsInput");
    expect(result.runTo.size).toBe(0);
    expect(result.runAll).toBeNull();
  });

  it("offers the steps after a running step, so the rest can run on when it is done", () => {
    const result = reach(
      { annotate: "in_progress", slice: "not_due", plan: "not_due" },
      "annotate",
      ["annotate"],
      "running",
    );
    expect([...result.runTo]).toEqual(["slice", "plan"]);
  });

  it("runs to any step before a person's step, also one an automatic step follows", () => {
    const result = reach({ annotate: "due", propose: "not_due", check: "not_due", plan: "not_due" }, "annotate");
    // The server stops the run at Propose; Check then waits to be run.
    expect([...result.runTo]).toEqual(["propose", "check", "plan"]);
  });

  it("leaves out the steps already done after a rerun's current step", () => {
    const result = reach({ annotate: "due", slice: "done", plan: "not_due" }, "annotate");
    expect([...result.runTo]).toEqual(["plan"]);
  });

  it("runs all to the last step that starts by itself, not to an optional one after it (PC-4)", () => {
    const result = reach({ propose: "due", check: "not_due", assess: "not_due" }, "propose");
    expect(result.runAll).toBe("check");
  });

  it("holds nothing back for an optional step the run skips, even one lacking an input (PC-4)", () => {
    const progress: Record<string, StepProgressState> = { slice: "due", assess: "not_due", propose: "not_due" };
    const result = reach(progress, "slice", ["assess"], "ready", { propose: ["assess"] });
    expect([...result.runTo]).toEqual(["propose"]);
    expect(result.runAll).toBe("propose");
  });

  it("runs past a current optional step lacking an input when the run skips it (Sol S2)", () => {
    const progress: Record<string, StepProgressState> = { assess: "due", propose: "not_due" };
    const result = reach(progress, "assess", ["assess"], "needsInput", { propose: ["assess"] });
    expect([...result.runTo]).toEqual(["propose"]);
    expect(reach(progress, "assess", ["assess"], "needsInput").runTo.size).toBe(0);
  });
});
