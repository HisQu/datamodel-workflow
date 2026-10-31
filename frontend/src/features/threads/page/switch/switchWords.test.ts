import type { TFunction } from "i18next";
import { expect, it } from "vitest";
import type { DisabledReason, ExposedInput, PlannedInput, StepPlan } from "../../../../api/content/stepPlans";
import type { MadeOutput, SwitchWorkflow } from "../../../../api/threads/workflowSwitchApi";
import { inputLabel, madeChoiceText, stepOfDestination, switchBlocker, switchSummary, switchSummaryLines } from "./switchWords";

// Spec: decisions-frontend.md F126, ADR-0040 D5. Each Workflow the Thread can switch to says
// what it uses of the outputs made so far, what its first step still misses (given before
// switching), and what a later step asks for when it is due (W-7 B); only the first step's
// gaps and values that don't fit hold the switch. The server's step plans say which is which.

const t = ((key: string, values?: Record<string, unknown>) => (values === undefined ? key : `${key}(${Object.values(values).map(String).join("|")})`)) as unknown as TFunction;

const made: MadeOutput[] = [
  { entry: 4, part: "comment", stepKey: "write", stepName: "Write notes", workflow: "draft@1", kind: "text", value: { name: "comment", kind: "text", entry: 4, text: "Three fictional notes" } },
  { entry: 7, part: "result", stepKey: "annotate", stepName: "Annotate", workflow: "draft@1", kind: "annotations", value: { name: "result", kind: "annotations", entry: 7, count: 2 } },
];

function planned(name: string, label: string): PlannedInput {
  return { name, label, description: "", accepts: [], required: true, source: "missing", value: null, default: null, wiredFrom: null, made: null, takesValue: true, takesItem: false, lineages: [], itemKinds: [] };
}

function exposed(name: string, destination: string, label: string): ExposedInput {
  return { ...planned(name, label), destination, binding: null };
}

function missing(name: string): DisabledReason {
  return { code: "missing_input", input: name, accepts: [] };
}

function plan(stepKey: string, inputs: PlannedInput[], reasons: DisabledReason[]): StepPlan {
  return { stepKey, name: stepKey, stepKind: "human", ready: reasons.length === 0, waitsFor: [], reasons, inputs, asked: [], prompt: null, llmRequirements: null };
}

/** "Review notes": its first step takes notes and a guideline, its second labels. */
function workflow(first: DisabledReason[], later: DisabledReason[], other: DisabledReason[] = []): SwitchWorkflow {
  return {
    reference: "review@1",
    ready: first.length + later.length + other.length === 0,
    reasons: [...first, ...later, ...other],
    inputs: [exposed("notes", "review.notes", "Notes"), exposed("guideline", "review.guideline", "Guideline"), exposed("labels", "publish.labels", "Labels")],
    steps: [plan("review", [planned("notes", "Notes"), planned("guideline", "Guideline")], first), plan("publish", [planned("labels", "Labels")], later)],
    asked: [],
    carried: [{ destination: "review.notes", output: 0, candidates: [0] }],
  };
}

// Spec: WD-4 L-1b: a choice between outputs says what each gave as module C sums it up, the run graph's words.
it("names a choice between outputs by how a text begins or how many a set holds, never a rendering", () => {
  const [notes, places] = made;
  if (notes === undefined || places === undefined) throw new Error("two outputs");
  expect(madeChoiceText(notes, t)).toContain("Three fictional notes");
  expect(madeChoiceText(places, t)).toContain("threads.runGraph.count.annotations(2)");
});

it("says which outputs a Workflow uses, by kind and the step that made them", () => {
  const summary = switchSummary(workflow([], []), made, t);
  expect(summary.uses).toHaveLength(1);
  expect(summary.uses[0]).toContain("threads.switch.madeBy");
  expect(summary.uses[0]).toContain("valueKinds.text");
  expect(summary.uses[0]).toContain("Write notes");
  expect(switchSummaryLines(summary, t)).toEqual([`threads.switch.uses(${summary.uses[0] ?? ""})`]);
});

it("tells the first step's missing inputs from a later step's, by the server's step plans, and only the first hold the switch", () => {
  const summary = switchSummary(workflow([missing("guideline")], [missing("labels")]), made, t);
  expect(summary.missingNow).toEqual(["Guideline"]);
  expect(summary.neededLater).toEqual(["Labels"]);
  expect(switchBlocker(summary, t)).toContain("threads.switch.missingNow");

  const later = switchSummary(workflow([], [missing("labels")]), made, t);
  expect(later.missingNow).toEqual([]);
  expect(switchBlocker(later, t)).toBeNull();
});

it("holds the switch for a value that doesn't fit, in the reason's words", () => {
  const summary = switchSummary(workflow([], [], [{ code: "invalid_value", input: "notes", accepts: [] }]), made, t);
  expect(summary.problems).toHaveLength(1);
  expect(switchBlocker(summary, t)).toContain("threads.plan.reasons.invalid_value");
});

it("names an input by its label and a step by its flat key, which may hold dots", () => {
  expect(inputLabel(workflow([], []), "publish.labels")).toBe("Labels");
  expect(stepOfDestination("prepare.expand.subject")).toBe("prepare.expand");
});
