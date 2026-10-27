import { expect, it } from "vitest";
import type { WorkflowSummary } from "../../../api/content/workflowsApi";
import { REGEST_WORKFLOW_ITEM, regestWorkflowOf } from "./regestWorkflow";

const HTML_PAGE = { type: "https://w3id.org/hisqu/dmw/process#HtmlPage", many: false, segmentType: null, holds: [] };

const workflow = (reference: string): WorkflowSummary => ({
  reference, name: "Fictional", description: "", stepCount: 1, readsSourceVersion: false, runsInProject: true, outputTypes: [HTML_PAGE], purpose: null,
});

it("finds Render the regests, not another Workflow that renders HTML", () => {
  // Spec: review R3: the tab shows regest pages only, whatever else renders HTML.
  const report = workflow("01a17ce3-0000-7000-8000-000000000001@aaa");
  const regests = workflow(`${REGEST_WORKFLOW_ITEM}@bbb`);
  expect(regestWorkflowOf([report, regests])).toBe(regests);
  expect(regestWorkflowOf([report])).toBeNull();
});
