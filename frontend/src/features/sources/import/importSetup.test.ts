import { describe, expect, it } from "vitest";
import type { ProcessCatalogue, StepSummary, WorkflowDefinition } from "../../../api/content/processDefinitions";
import { importToolsOf } from "./importSetup";

const converter = { reference: "converter@1", name: "convert_text_documents", outputs: {}, modelUse: null };
const inner: WorkflowDefinition = {
  reference: "inner@1", name: "Convert", description: "", exports: {},
  steps: [{ kind: "step", key: "convert", role: "main", step: "convert@1", start: "automatic", inputBindings: {} }],
};
const outer: WorkflowDefinition = {
  reference: "outer@1", name: "Import with a check", description: "", exports: {},
  steps: [{ kind: "workflow", key: "inner", role: "main", workflow: "inner@1", inputBindings: {}, definitions: {} }],
};

describe("importToolsOf", () => {
  // Spec: F16: the form names the tool an import Workflow runs, also inside a sub-workflow (P-13).
  it("finds the tool of a step inside a sub-workflow, once", () => {
    const catalogue = {
      workflows: new Map([["inner@1", inner]]),
      steps: new Map([["convert@1", { reference: "convert@1", tool: "converter@1" } as unknown as StepSummary]]),
      tools: new Map([["converter@1", converter]]),
    } as unknown as ProcessCatalogue;

    expect(importToolsOf(outer, catalogue)).toEqual([converter]);
  });
});
