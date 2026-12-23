import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { OPEN_DOMAIN, type AskedInput, type StepPlan } from "../../../api/content/stepPlans";
import type { StepDisplayState } from "../../../api/threads/liveMessages";
import StepReadiness from "./StepReadiness";

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../../search", () => ({ LibraryPicker: () => null }));

const TEXT = { type: "text", many: false, segmentType: null, holds: [] };

const asked: AskedInput = {
  name: "notes",
  label: "Interview notes",
  description: "",
  accepts: [TEXT],
  required: true,
  source: "missing",
  value: null,
  default: null,
  wiredFrom: null,
  made: null,
  takesValue: true,
  takesItem: false,
  takesAnnotationSet: false,
  presentations: [],
  itemKinds: [],
  asksPerson: true,
  asksEntry: false,
  domain: OPEN_DOMAIN,
  stepKey: "extract",
  destination: "extract.notes",
};
const waiting: StepPlan = {
  stepKey: "summarise",
  name: "Summarise",
  stepKind: "agent",
  ready: false,
  waitsFor: ["extract"],
  reasons: [],
  inputs: [],
  asked: [asked],
  prompt: null,
  llmRequirements: null,
  needsPerson: false,
  usesLlm: true,
};
const plans = new Map<string, StepPlan>([["summarise", waiting]]);

function markup(mode: "editors" | "reference"): string {
  return renderToStaticMarkup(
    createElement(StepReadiness, {
      plan: waiting,
      plans,
      stepName: (key: string) => key,
      values: {},
      onChange: () => undefined,
      asked: mode,
    }),
  );
}

describe("what a step asks for on behalf of the step it waits for", () => {
  it("points to that step's own field where both are on one form: one editor per input (OW-04)", () => {
    const reference = markup("reference");
    expect(reference).toContain("threads.plan.askedAt");
    expect(reference).not.toMatch(/<(input|textarea|select)\b/);
    // is edited here where the step waited for is not shown.
    expect(markup("editors")).toContain("threads.plan.askedFor");
  });
});

// Spec: TR-B1-02, W-22 P7 (Sol design review r1-F1): a step waited for is named as module C shows it, never "is running" while it waits.
describe("what a step it waits for is doing in the Run", () => {
  const said = (state: StepDisplayState | null) =>
    renderToStaticMarkup(
      createElement(StepReadiness, {
        plan: waiting,
        plans,
        stepName: (key: string) => key,
        values: {},
        onChange: () => undefined,
        stateOf: () => state,
      }),
    );

  it.each([
    ["queued", "threads.plan.producer.queued"],
    ["slot", "threads.plan.producer.waiting"],
    ["input", "threads.plan.producer.input"],
    ["running", "threads.plan.producer.running"],
  ] as const)("says C's %s", (state, word) => {
    expect(said(state)).toContain(word);
  });

  it("leaves the words to the plan where C says no more than it", () => {
    expect(said("upcoming")).toContain("threads.plan.producer.ready");
    expect(said(null)).toContain("threads.plan.producer.ready");
  });
});
