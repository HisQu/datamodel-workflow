import { expect, it } from "vitest";
import type { StepSummary, StepUse, SubWorkflowUse, WorkflowDefinition } from "../../../api/content/processDefinitions";
import type { LoadedProcess } from "../../workflows/data/processCatalogue";
import { agentStepSummary } from "../../workflows/model/processFixtures";
import { nameOfStep, NO_STEP_NAMES, stepNamesOf } from "./stepNames";

const stepUse = (key: string, step: string): StepUse => ({
  kind: "step",
  key,
  role: "main",
  step,
  start: "automatic",
  inputBindings: {},
});
const subWorkflow = (key: string, workflow: string): SubWorkflowUse => ({
  kind: "workflow",
  key,
  role: "main",
  workflow,
  inputBindings: {},
  definitions: {},
});
const workflow = (reference: string, name: string, steps: WorkflowDefinition["steps"]): WorkflowDefinition => ({
  reference,
  name,
  description: "",
  steps,
  exports: {},
});
const step = (reference: string, name: string): StepSummary => ({ ...agentStepSummary(reference), name });

const inner = workflow("prepare@1", "Prepare the document", [stepUse("expand", "expand@1")]);
const root = workflow("modelling@1", "Modelling mode", [
  subWorkflow("prepare_subject", "prepare@1"),
  stepUse("review_annotations", "review@2"),
]);
const process: LoadedProcess = {
  workflow: root,
  catalogue: {
    workflows: new Map([
      ["modelling@1", root],
      ["prepare@1", inner],
    ]),
    steps: new Map([
      ["expand@1", step("expand@1", "Expand the entry")],
      ["review@2", step("review@2", "Review the annotations")],
    ]),
    tools: new Map(),
    dmwToolTitles: new Map(),
    artifacts: new Map(),
    namedItems: new Map(),
    itemCounts: null,
    declaredProducers: new Map(),
    selectorValueKinds: new Map(),
    versions: new Map(),
    bindings: null,
  },
};

it("names steps by progress key, into sub-workflows", () => {
  const names = stepNamesOf(process);
  expect(nameOfStep(names, "review_annotations")).toBe("Review the annotations");
  expect(nameOfStep(names, "prepare_subject")).toBe("Prepare the document");
  expect(nameOfStep(names, "prepare_subject.expand")).toBe("Expand the entry");
  // prefers the step's exact version, and falls back to the key.
  {
    const names = stepNamesOf(process);
    expect(nameOfStep(names, "renamed_key", "review@2")).toBe("Review the annotations");
    expect(nameOfStep(names, "unknown_step")).toBe("unknown_step");
    expect(nameOfStep(NO_STEP_NAMES, "review_annotations", "review@2")).toBe("review_annotations");
  }
});

// Spec: usability round 6 (4 Nov 21:30 brief, item 2): a German reader saw step code names ("review", "Personenschritt
// review"); a step is named by its title in the reader's language, its translation where it has one, else its own.
it("names a step in the reader's language where its definition is translated", () => {
  const translated = step("review@2", "Review the annotations");
  const german = {
    ...translated,
    definition: {
      ...translated.definition,
      translations: { de: { name: "Die Annotationen prüfen", description: "" } },
    },
  } as StepSummary;
  const inGerman: LoadedProcess = {
    ...process,
    catalogue: { ...process.catalogue, steps: new Map([...process.catalogue.steps, ["review@2", german]]) },
  };

  expect(nameOfStep(stepNamesOf(inGerman, "de-DE"), "review_annotations")).toBe("Die Annotationen prüfen");
  expect(nameOfStep(stepNamesOf(inGerman, "de"), "renamed_key", "review@2")).toBe("Die Annotationen prüfen");
  expect(nameOfStep(stepNamesOf(inGerman, "en"), "review_annotations")).toBe("Review the annotations");
});
