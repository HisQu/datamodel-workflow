import { describe, expect, it } from "vitest";
import { literalType } from "../../../../api/content/processTerms";
import { OPEN_DOMAIN, type PlannedInput, type StepPlan } from "../../../../api/content/stepPlans";
import { stepInputs } from "./stepInputs";

const TEXT = { type: literalType("string"), many: false, segmentType: null, holds: [] };
const missingNotes: PlannedInput = {
  name: "notes",
  label: "Notes",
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
};
const optionalTone: PlannedInput = { ...missingNotes, name: "tone", label: "Tone", required: false, asksPerson: false };
const base: StepPlan = {
  stepKey: "draft",
  name: "Draft",
  stepKind: "agent",
  ready: false,
  waitsFor: [],
  reasons: [
    { code: "missing_input", input: "notes", accepts: [TEXT] },
    { code: "invalid_value", input: "tone", accepts: [TEXT] },
  ],
  inputs: [missingNotes, optionalTone],
  asked: [],
  prompt: "Draft from {notes}.",
  llmRequirements: null,
  needsPerson: true,
  usesLlm: true,
};

const fitting: StepPlan = { ...base, reasons: base.reasons.filter((reason) => reason.code !== "invalid_value") };

describe("stepInputs (F56)", () => {
  it("asks what the plan says a person gives, folds the rest, and says only the reasons the question does not", () => {
    const split = stepInputs(fitting, fitting);
    expect(split.asked.map((input) => input.name)).toEqual(["notes"]);
    expect(split.folded.map((input) => input.name)).toEqual(["tone"]);
    // The prompt is filled; an optional input nothing fills is not.
    expect(split.filledCount).toBe(1);
    expect(split.otherReasons).toEqual([]);
  });

  // Spec: the #230/#231 review of 25 Nov, P2-03: a value that doesn't fit, such as one an older process schema gave,
  // is corrected in the open, never folded under "Filled automatically"; the reason still says what is wrong.
  it("asks for an input whose value doesn't fit, beside what a person gives", () => {
    const split = stepInputs(base, base);
    expect(split.asked.map((input) => input.name)).toEqual(["notes", "tone"]);
    expect(split.folded).toEqual([]);
    expect(split.otherReasons.map((reason) => reason.code)).toEqual(["invalid_value"]);
  });

  it("keeps an answered input where it was asked while the person types, with the plan's new value", () => {
    const typed: PlannedInput = { ...missingNotes, source: "run_value", value: "Fictional notes.", asksPerson: false };
    const answered: StepPlan = { ...base, ready: true, reasons: [], inputs: [typed, optionalTone] };
    const split = stepInputs(fitting, answered);
    expect(split.asked).toEqual([typed]);
    expect(split.folded.map((input) => input.name)).toEqual(["tone"]);
  });

  // Spec: #230, 28 Nov: after a failed attempt, the value the person picked for this Run shows as theirs, not as filled automatically.
  it("shows a value given for this Run with what a person gives, not folded as filled automatically", () => {
    const picked: PlannedInput = { ...optionalTone, source: "run_value", value: "places" };
    const failed: StepPlan = { ...fitting, inputs: [missingNotes, picked] };
    const split = stepInputs(failed, failed);
    expect(split.asked.map((input) => input.name)).toEqual(["notes", "tone"]);
    expect(split.folded).toEqual([]);
    expect(split.filledCount).toBe(1);
  });

  it("asks Which entry? for the input the plan says a person picks the entry for, and answers its missing_context (F-2)", () => {
    const units: PlannedInput = {
      ...missingNotes,
      name: "units",
      label: "Units",
      takesValue: false,
      asksPerson: false,
      asksEntry: true,
    };
    const corpus: PlannedInput = { ...units, name: "corpus", label: "Corpus", asksEntry: false };
    const plan: StepPlan = {
      ...base,
      reasons: [
        { code: "missing_context", input: "units", accepts: [TEXT] },
        { code: "missing_context", input: "corpus", accepts: [TEXT] },
      ],
      inputs: [units, corpus],
    };
    const split = stepInputs(plan, plan);
    expect(split.entry?.name).toBe("units");
    expect(split.asked).toEqual([]);
    expect(split.folded.map((input) => input.name)).toEqual(["corpus"]);
    expect(split.otherReasons.map((reason) => reason.input)).toEqual(["corpus"]);
  });
});
