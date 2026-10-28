import { expect, it } from "vitest";
import { processTerm } from "../../../../api/content/processTerms";
import type { WorkflowSummary } from "../../../../api/content/workflowsApi";
import { presentationWorkflowOf } from "./presentationWorkflow";

const HTML_PAGE = { type: processTerm("HtmlPage"), many: false, segmentType: null, holds: [] };

const workflow = (reference: string, purpose: WorkflowSummary["purpose"]): WorkflowSummary => ({
  reference, name: "Fictional", description: "", stepCount: 1, readsSourceVersion: false, runsInProject: true, outputTypes: [HTML_PAGE], purpose,
});

it("finds the project's presentation by its purpose, not another Workflow that renders HTML", () => {
  // Spec: F84 K-07: Documents owns the slot, the project its Workflow; review R3: only
  // that Workflow's pages are shown, whatever else renders HTML.
  const report = workflow("fictional-report@aaa", null);
  const presentation = workflow("fictional-presentation@bbb", "present_documents");
  expect(presentationWorkflowOf([report, presentation])).toBe(presentation);
  expect(presentationWorkflowOf([report])).toBeNull();
});
