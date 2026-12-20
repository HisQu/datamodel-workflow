import { describe, expect, it } from "vitest";
import type { ProcessCatalogue, StepSummary, WorkflowDefinition } from "../../../api/content/processDefinitions";
import { emptyProjectBlocker, importToolsOf, recheckAfter } from "./importSetup";

const converter = { reference: "converter@1", name: "convert_text_documents", outputs: {}, modelUse: null };
const inner: WorkflowDefinition = {
  reference: "inner@1",
  name: "Convert",
  description: "",
  exports: {},
  steps: [{ kind: "step", key: "convert", role: "main", step: "convert@1", start: "automatic", inputBindings: {} }],
};
const outer: WorkflowDefinition = {
  reference: "outer@1",
  name: "Import with a check",
  description: "",
  exports: {},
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

describe("an empty project's import", () => {
  // Spec: #215: a project without items says why it has no import process schema yet: the DMW
  // library still installing, its installation failed, or the project has no bindings yet.
  it("tells the library's installation, its failure and missing bindings apart", () => {
    expect(emptyProjectBlocker("loading")).toBe("libraryInstalling");
    expect(emptyProjectBlocker("failed")).toBe("libraryFailed");
    expect(emptyProjectBlocker("installed")).toBe("noContentYet");
  });

  // Spec: #215: an open form recovers by itself once the library is installed and the server
  // has given the project its content; only a failed installation waits for the server's next start.
  it("looks again while the project can still gain content without a restart", () => {
    expect(recheckAfter({ empty: "libraryInstalling", candidates: [] })).toBeGreaterThan(0);
    expect(recheckAfter({ empty: "noContentYet", candidates: [] })).toBeGreaterThan(0);
    expect(recheckAfter({ empty: "libraryFailed", candidates: [] })).toBeNull();
    expect(recheckAfter({ empty: null, candidates: [] })).toBeNull();
  });
});
