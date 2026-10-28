import { expect, it } from "vitest";
import { processTerm } from "../../../../api/content/processTerms";
import type { WorkflowSummary } from "../../../../api/content/workflowsApi";
import { documentActivity, presentationWorkflowOf } from "./presentationWorkflow";

const HTML_PAGE = { type: processTerm("HtmlPage"), many: false, segmentType: null, holds: [] };

const workflow = (reference: string, purpose: WorkflowSummary["purpose"]): WorkflowSummary => ({
  reference, name: "Fictional", description: "", stepCount: 1, readsSourceVersion: false, runsInProject: true, outputTypes: [HTML_PAGE], purpose, library: null, fromBasis: false, partOf: [],
});

it("finds the project's presentation by its purpose, not another Workflow that renders HTML", () => {
  // Spec: F84 K-07: Documents owns the slot, the project its Workflow; review R3: only
  // that Workflow's pages are shown, whatever else renders HTML.
  const report = workflow("fictional-report@aaa", null);
  const presentation = workflow("fictional-presentation@bbb", "present_documents");
  expect(presentationWorkflowOf([report, presentation])).toBe(presentation);
  expect(presentationWorkflowOf([report])).toBeNull();
});

it("follows the newest move of a Thread about the document, on any of its versions", () => {
  // Spec: review S3: Documents reads its page again when a render or acceptance there moved.
  const thread = (subject: string | null, lastEntryAt: string) => ({ subject, lastEntryAt });
  const threads = [
    thread("d1@aaa", "2026-10-28T10:00:00Z"),
    thread("d1@bbb#head", "2026-10-28T11:00:00Z"),
    thread("d10@aaa", "2026-10-28T12:00:00Z"),
    thread(null, "2026-10-28T13:00:00Z"),
  ];
  expect(documentActivity(threads, "d1")).toBe("2026-10-28T11:00:00Z");
  expect(documentActivity(threads, "d2")).toBeNull();
  expect(documentActivity(null, "d1")).toBeNull();
});
