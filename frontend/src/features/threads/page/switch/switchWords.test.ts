import type { TFunction } from "i18next";
import { expect, it } from "vitest";
import type { DisabledReason, ExposedInput } from "../../../../api/content/stepPlans";
import type { MadeOutput, SwitchWorkflow } from "../../../../api/threads/workflowSwitchApi";
import { inputLabel, stepOfDestination, switchBlocker, switchSummary, switchSummaryLines } from "./switchWords";

// Spec: decisions-frontend.md F126. Each Workflow the Thread can switch to says what it uses of
// the outputs made so far, what its first step still misses (given before switching), and what
// a later step asks for when it is due (W-7 B); only the first step's gaps hold the switch.

const t = ((key: string, values?: Record<string, unknown>) => (values === undefined ? key : `${key}(${Object.values(values).map(String).join("|")})`)) as unknown as TFunction;

const made: MadeOutput[] = [
  { entry: 4, part: "comment", stepKey: "write", stepName: "Write notes", workflow: "draft@1", kind: "text", preview: "Three fictional notes" },
  { entry: 7, part: "result", stepKey: "annotate", stepName: "Annotate", workflow: "draft@1", kind: "annotations", preview: "Two places" },
];

function input(name: string, destination: string, label: string): ExposedInput {
  return {
    name,
    destination,
    label,
    description: "",
    accepts: [],
    required: true,
    source: "missing",
    value: null,
    default: null,
    wiredFrom: null,
    takesValue: true,
    takesItem: false,
    lineages: [],
    itemKinds: [],
    binding: null,
  };
}

function missing(name: string): DisabledReason {
  return { code: "missing_input", input: name, accepts: [] };
}

function workflow(reasons: DisabledReason[]): SwitchWorkflow {
  return {
    reference: "review@1",
    ready: reasons.length === 0,
    reasons,
    inputs: [input("notes", "review.notes", "Notes"), input("guideline", "review.guideline", "Guideline"), input("labels", "publish.labels", "Labels")],
    steps: [
      { stepKey: "review", name: "Review notes", stepKind: "human", ready: true, waitsFor: [], reasons: [], inputs: [], asked: [], prompt: null, llmRequirements: null },
      { stepKey: "publish", name: "Publish", stepKind: "tool", ready: true, waitsFor: [], reasons: [], inputs: [], asked: [], prompt: null, llmRequirements: null },
    ],
    asked: [],
    carried: [{ destination: "review.notes", output: 0, candidates: [0] }],
  };
}

it("says which outputs a Workflow uses, by kind and the step that made them", () => {
  const summary = switchSummary(workflow([]), made, t);
  expect(summary.uses).toHaveLength(1);
  expect(summary.uses[0]).toContain("threads.switch.madeBy");
  expect(summary.uses[0]).toContain("valueKinds.text");
  expect(summary.uses[0]).toContain("Write notes");
  expect(switchSummaryLines(summary, t)).toEqual([`threads.switch.uses(${summary.uses[0] ?? ""})`]);
});

it("tells the first step's missing inputs from those a later step asks for, and only the first hold the switch", () => {
  const summary = switchSummary(workflow([missing("guideline"), missing("labels")]), made, t);
  expect(summary.missingNow).toEqual(["Guideline"]);
  expect(summary.neededLater).toEqual(["Labels"]);
  expect(switchBlocker(summary, t)).toContain("threads.switch.missingNow");

  const later = switchSummary(workflow([missing("labels")]), made, t);
  expect(later.missingNow).toEqual([]);
  expect(switchBlocker(later, t)).toBeNull();
});

it("holds the switch for a value that doesn't fit, in the reason's words", () => {
  const summary = switchSummary(workflow([{ code: "invalid_value", input: "notes", accepts: [] }]), made, t);
  expect(summary.problems).toHaveLength(1);
  expect(switchBlocker(summary, t)).toContain("threads.plan.reasons.invalid_value");
});

it("names an input by its label and a step by its flat key, which may hold dots", () => {
  expect(inputLabel(workflow([]), "publish.labels")).toBe("Labels");
  expect(stepOfDestination("prepare.expand.subject")).toBe("prepare.expand");
});
