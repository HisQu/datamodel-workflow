import type { PreparedWorkflow } from "../../../api/content/stepPlans";

/**
 * A fictional Workflow prepared for a start, as `prepareStart` answers: complete, so a test's
 * mock can't leave out what the start plan reads, and ready, with one agent step at `stepKey`
 * that takes and asks for nothing.
 */
export function preparedWorkflow(stepKey: string): PreparedWorkflow {
  return {
    reference: "wf@1",
    ready: true,
    reasons: [],
    inputs: [],
    steps: [
      {
        stepKey,
        name: "Fictional step",
        stepKind: "agent",
        ready: true,
        waitsFor: [],
        reasons: [],
        inputs: [],
        asked: [],
        prompt: null,
        llmRequirements: null,
        needsPerson: false,
        usesLlm: true,
      },
    ],
    asked: [],
  };
}
