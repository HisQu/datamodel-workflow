import { describe, expect, it } from "vitest";
import { literalType } from "../../../../api/content/processTerms";
import type { PlannedInput, StepPlan } from "../../../../api/content/stepPlans";
import { stepInputs } from "./stepInputs";

const TEXT = { type: literalType("string"), many: false, segmentType: null, holds: [] };
const missingNotes: PlannedInput = { name: "notes", label: "Notes", description: "", accepts: [TEXT], required: true, source: "missing", value: null, default: null, wiredFrom: null, made: null, takesValue: true, takesItem: false, lineages: [], itemKinds: [] };
const optionalTone: PlannedInput = { ...missingNotes, name: "tone", label: "Tone", required: false };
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
};

describe("stepInputs (F56)", () => {
  it("asks what nothing fills, folds the rest, and says only the reasons the question does not", () => {
    const split = stepInputs(base, base);
    expect(split.asked.map((input) => input.name)).toEqual(["notes"]);
    expect(split.folded.map((input) => input.name)).toEqual(["tone"]);
    // The prompt is filled; an optional input nothing fills is not.
    expect(split.filledCount).toBe(1);
    expect(split.otherReasons.map((reason) => reason.code)).toEqual(["invalid_value"]);
  });

  it("keeps an answered input where it was asked while the person types, with the plan's new value", () => {
    const answered: StepPlan = { ...base, ready: true, reasons: [], inputs: [{ ...missingNotes, source: "run_value", value: "Fictional notes." }, optionalTone] };
    const split = stepInputs(base, answered);
    expect(split.asked).toEqual([{ ...missingNotes, source: "run_value", value: "Fictional notes." }]);
    expect(split.folded.map((input) => input.name)).toEqual(["tone"]);
  });
});
