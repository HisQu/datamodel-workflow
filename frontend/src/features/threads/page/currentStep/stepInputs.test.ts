import { expect, it } from "vitest";
import type { OutputPartReference, StepSummary } from "../../../../api/content/processDefinitions";
import type { StepProgressState } from "../../../../api/threads/threadDecoders";
import { inputsOfStep, missingInputs } from "./stepInputs";
import type { StepInWorkflow } from "./stepUses";

/** "review" inside the sub-workflow step "prepare": its progress key is `prepare.review`. */
function agentStep(bindings: Readonly<Record<string, OutputPartReference>>, reads: StepSummary["selectorReads"]): StepInWorkflow {
  const definition = {
    kind: "agent",
    name: "Review claims",
    description: "",
    inputs: { claims: { accepts: ["annotations"], required: true }, notes: { accepts: ["text"], required: false } },
  } as unknown as StepSummary["definition"];
  return {
    kind: "step",
    stepKey: "review",
    progressKey: "prepare.review",
    inWorkflow: "sub-workflow@1",
    start: "automatic",
    bindings,
    producers: Object.fromEntries(Object.entries(bindings).map(([slot, bound]) => [slot, { fromStep: `prepare.${bound.fromStep}`, part: bound.part }])),
    step: { reference: "review@1", name: "Review claims", description: "", kind: "agent", tool: null, selectorReads: reads, proposes: null, definition },
  } as unknown as StepInWorkflow;
}

const SUBJECT_READ = { input: "document", selector: { kind: "subject_text" }, targets: [] } as unknown as StepSummary["selectorReads"][number];
const facts = (threadHasSubject: boolean, progress: Record<string, StepProgressState> = {}) => ({ threadHasSubject, progressOf: (key: string) => progress[key] });

it("names where each input comes from: an earlier result (by its progress key), the document, or nothing", () => {
  const inputs = inputsOfStep(agentStep({ claims: { fromStep: "extract", part: "annotations" } }, [SUBJECT_READ]), facts(true, { "prepare.extract": "done" }));
  expect(inputs.map((input) => [input.name, input.source])).toEqual([
    ["claims", { kind: "result", fromStep: "prepare.extract", part: "annotations" }],
    ["notes", { kind: "notSet" }],
    ["document", { kind: "document" }],
  ]);
  expect(missingInputs(inputs)).toEqual([]);
});

it("finds the required inputs nothing fills: an unwired slot, and a document the Thread lacks", () => {
  const inputs = inputsOfStep(agentStep({}, [SUBJECT_READ]), facts(false));
  expect(missingInputs(inputs).map((input) => input.name)).toEqual(["claims", "document"]);
});

it("counts a slot wired to a skipped step as missing: a skip makes no output", () => {
  const inputs = inputsOfStep(agentStep({ claims: { fromStep: "extract", part: "annotations" } }, []), facts(true, { "prepare.extract": "skipped" }));
  expect(missingInputs(inputs).map((input) => input.name)).toEqual(["claims"]);
});
