import { expect, it } from "vitest";
import type { WorkflowInputSummary } from "../../../../api/content/workflowsApi";
import { offeredValues } from "./offeredValues";

const input = (name: string): WorkflowInputSummary => ({
  name,
  destination: `import.${name}`,
  label: name,
  accepts: [],
  required: false,
  binding: null,
});
const LINE = "https://example.invalid/harbour/ontology main";

// Spec: the data model page prepares a Run with the import's version filled in; whichever
// Workflow the person picks, only an input of that name takes it (orchestrator, 2 Dec).
it("fills the picked Workflow's input of the offered name and nothing else", () => {
  expect(offeredValues([input("version"), input("note")], { version: LINE })).toEqual({ version: LINE });
  // fills nothing for a Workflow without such an input, or when nothing was offered.
  expect(offeredValues([input("subject")], { version: LINE })).toBeNull();
  expect(offeredValues([input("version")], undefined)).toBeNull();
  expect(offeredValues([input("constructor")], {})).toBeNull();
});
