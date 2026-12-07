import { expect, it } from "vitest";
import type { WorkflowInputSummary } from "../../../../api/content/workflowsApi";
import i18n from "../../../../i18n";
import { workflowInputsText } from "./workflowInputsText";

// Spec: F123 / 29 Oct papercuts: chooser inputs use their human labels, without datatype words.
it.each([
  ["en", ["Notes", "Audience"], "Takes Notes and Audience (optional)."],
  ["de", ["Notizen", "Zielgruppe"], "Nimmt Notizen und Zielgruppe (optional)."],
] as const)("names inputs in %s without String or an IRI", (language, labels, expected) => {
  const inputs: readonly WorkflowInputSummary[] = labels.map((label, index) => ({
    name: `input${String(index)}`, destination: `step.input${String(index)}`, label, required: index === 0,
    accepts: [{ type: "http://www.w3.org/2001/XMLSchema#string", many: false, segmentType: null, holds: [] }],
  }));
  const t = i18n.getFixedT(language);
  expect(workflowInputsText(inputs, t)).toBe(expected);
  expect(workflowInputsText([], t)).toBeNull();
});
