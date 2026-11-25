import { describe, expect, it } from "vitest";
import { literalType } from "../../../../api/content/processTerms";
import { OPEN_DOMAIN, type PlannedInput, type StepPlan } from "../../../../api/content/stepPlans";
import { stepInputs } from "./stepInputs";

const TEXT = { type: literalType("string"), many: false, segmentType: null, holds: [] };
const missingNotes: PlannedInput = { name: "notes", label: "Notes", description: "", accepts: [TEXT], required: true, source: "missing", value: null, default: null, wiredFrom: null, made: null, takesValue: true, takesItem: false, lineages: [], itemKinds: [], asksPerson: true, asksEntry: false, domain: OPEN_DOMAIN };
const optionalTone: PlannedInput = { ...missingNotes, name: "tone", label: "Tone", required: false, asksPerson: false };
const base: StepPlan = {
  stepKey: "draft",
  name: "Draft",
  stepKind: "agent",
  ready: false,
  waitsFor: [],
  reasons: [{ code: "missing_input", input: "notes", accepts: [TEXT] }, { code: "invalid_value", input: "tone", accepts: [TEXT] }],
  inputs: [missingNotes, optionalTone],
  asked: [],
  prompt: "Draft from {notes}.",
  llmRequirements: null,
  needsPerson: true,
  usesLlm: true,
};

describe("stepInputs (F56)", () => {
  it("asks what the plan says a person gives, folds the rest, and says only the reasons the question does not", () => {
    const split = stepInputs(base, base);
    expect(split.asked.map((input) => input.name)).toEqual(["notes"]);
    expect(split.folded.map((input) => input.name)).toEqual(["tone"]);
    // The prompt is filled; an optional input nothing fills is not.
    expect(split.filledCount).toBe(1);
    expect(split.otherReasons.map((reason) => reason.code)).toEqual(["invalid_value"]);
  });

  it("keeps an answered input where it was asked while the person types, with the plan's new value", () => {
    const typed: PlannedInput = { ...missingNotes, source: "run_value", value: "Fictional notes.", asksPerson: false };
    const answered: StepPlan = { ...base, ready: true, reasons: [], inputs: [typed, optionalTone] };
    const split = stepInputs(base, answered);
    expect(split.asked).toEqual([typed]);
    expect(split.folded.map((input) => input.name)).toEqual(["tone"]);
  });

  it("asks Which entry? for the input the plan says a person picks the entry for, and answers its missing_context (F-2)", () => {
    const units: PlannedInput = { ...missingNotes, name: "units", label: "Units", takesValue: false, asksPerson: false, asksEntry: true };
    const corpus: PlannedInput = { ...units, name: "corpus", label: "Corpus", asksEntry: false };
    const plan: StepPlan = { ...base, reasons: [{ code: "missing_context", input: "units", accepts: [TEXT] }, { code: "missing_context", input: "corpus", accepts: [TEXT] }], inputs: [units, corpus] };
    const split = stepInputs(plan, plan);
    expect(split.entry?.name).toBe("units");
    expect(split.asked).toEqual([]);
    expect(split.folded.map((input) => input.name)).toEqual(["corpus"]);
    expect(split.otherReasons.map((reason) => reason.input)).toEqual(["corpus"]);
  });
});
