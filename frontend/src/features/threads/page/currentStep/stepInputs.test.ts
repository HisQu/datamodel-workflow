import { expect, it } from "vitest";
import type { StepSummary } from "../../../../api/content/processDefinitions";
import { inputsOfStep, missingInputs } from "./stepInputs";
import type { StepInWorkflow } from "./stepUses";

function agentStep(inputBindings: StepInWorkflow["use"]["inputBindings"], reads: StepSummary["selectorReads"]): StepInWorkflow {
  const definition = {
    kind: "agent",
    name: "Review claims",
    description: "",
    inputs: { claims: { accepts: ["annotations"], required: true }, notes: { accepts: ["text"], required: false } },
  } as unknown as StepSummary["definition"];
  return {
    use: { kind: "step", key: "review", role: "main", step: "review@1", start: "automatic", inputBindings },
    step: { reference: "review@1", name: "Review claims", description: "", kind: "agent", tool: null, selectorReads: reads, proposes: null, definition },
    inWorkflow: "workflow@1",
  };
}

const SUBJECT_READ = { input: "document", selector: { kind: "subject_text" }, targets: [] } as unknown as StepSummary["selectorReads"][number];

it("names where each input comes from: an earlier result, the document, or nothing", () => {
  const inputs = inputsOfStep(agentStep({ claims: { fromStep: "extract", part: "annotations" } }, [SUBJECT_READ]), true);
  expect(inputs.map((input) => [input.name, input.source.kind])).toEqual([["claims", "result"], ["notes", "notSet"], ["document", "document"]]);
  expect(missingInputs(inputs)).toEqual([]);
});

it("finds the required inputs nothing fills: an unwired slot, and a document the Thread lacks", () => {
  const inputs = inputsOfStep(agentStep({}, [SUBJECT_READ]), false);
  expect(missingInputs(inputs).map((input) => input.name)).toEqual(["claims", "document"]);
});
