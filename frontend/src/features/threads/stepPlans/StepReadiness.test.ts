import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import type { AskedInput, StepPlan } from "../../../api/content/stepPlans";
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
  takesValue: true,
  takesItem: false,
  lineages: [],
  itemKinds: [],
  asksPerson: true,
  asksEntry: false,
  stepKey: "extract",
  destination: "extract.notes",
};
const waiting: StepPlan = { stepKey: "summarise", name: "Summarise", stepKind: "agent", ready: false, waitsFor: ["extract"], reasons: [], inputs: [], asked: [asked], prompt: null, llmRequirements: null, needsPerson: false, usesLlm: true };
const plans = new Map<string, StepPlan>([["summarise", waiting]]);

function markup(mode: "editors" | "reference"): string {
  return renderToStaticMarkup(createElement(StepReadiness, { plan: waiting, plans, stepName: (key: string) => key, values: {}, onChange: () => undefined, asked: mode }));
}

describe("what a step asks for on behalf of the step it waits for", () => {
  it("points to that step's own field where both are on one form: one editor per input (OW-04)", () => {
    const reference = markup("reference");
    expect(reference).toContain("threads.plan.askedAt");
    expect(reference).not.toMatch(/<(input|textarea|select)\b/);
  });

  it("is edited here where the step waited for is not shown", () => {
    expect(markup("editors")).toContain("threads.plan.askedFor");
  });
});
