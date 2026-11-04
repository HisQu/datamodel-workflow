import { describe, expect, it } from "vitest";
import type { WorkflowSummary } from "../../api/content/workflowsApi";
import { heldWorkflow } from "./heldName";

function listed(name: string, library: string | null): WorkflowSummary {
  return {
    reference: `${name}@1`,
    name,
    description: "",
    stepCount: 1,
    readsSourceVersion: false,
    runsInProject: true,
    abstract: false,
    inputs: [],
    purpose: null,
    library,
    fromBasis: library !== null,
    partOf: [],
    kindClass: "",
    kindOf: null,
    theme: null,
    searchText: name,
  };
}

describe("heldWorkflow", () => {
  // Spec: workflow-names WN-4 and WN-1. A save under a name a current Workflow holds is its next
  // version (the project's own) or the project's version of it (a library's), the name compared
  // as the server compares it: without regard to case and runs of spaces.
  const own = listed("Check the monks", null);
  const library = listed("Extract instance data", "fictional-library");
  const offered = [own, library];

  it("finds the Workflow a save continues, whatever the case and spacing, and none for another name", () => {
    expect(heldWorkflow(offered, "check  the MONKS ")).toBe(own);
    expect(heldWorkflow(offered, "Extract instance data")).toBe(library);
    expect(heldWorkflow(offered, "Check the nuns")).toBeNull();
    expect(heldWorkflow(offered, "   ")).toBeNull();
  });
});
