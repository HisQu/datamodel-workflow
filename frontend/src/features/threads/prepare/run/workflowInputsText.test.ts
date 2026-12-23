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
    name: `input${String(index)}`,
    destination: `step.input${String(index)}`,
    label,
    required: index === 0,
    binding: null,
    accepts: [{ type: "http://www.w3.org/2001/XMLSchema#string", many: false, segmentType: null, holds: [] }],
  }));
  const t = i18n.getFixedT(language);
  expect(workflowInputsText(inputs, t)).toBe(expected);
  expect(workflowInputsText([], t)).toBeNull();
});

// Spec: the hand-over of 14 Dec, item C ("Nimmt Subject und Frage."): the input that fills the
// Run's subject reads as the Run's document, in the step form's words.
it.each([
  ["en", "Takes Document of the Run and Question."],
  ["de", "Nimmt Dokument des Durchlaufs und Question."],
] as const)("names the Run's document in %s", (language, expected) => {
  const inputs: readonly WorkflowInputSummary[] = [
    {
      name: "subject",
      destination: "read.subject",
      label: "Subject",
      required: true,
      binding: "subject",
      accepts: [{ type: "https://w3id.org/hisqu/dmw/process#Document", many: false, segmentType: null, holds: [] }],
    },
    {
      name: "question",
      destination: "read.question",
      label: "Question",
      required: true,
      binding: null,
      accepts: [{ type: "http://www.w3.org/2001/XMLSchema#string", many: false, segmentType: null, holds: [] }],
    },
  ];
  expect(workflowInputsText(inputs, i18n.getFixedT(language))).toBe(expected);
});
