import { expect, it } from "vitest";
import type { WorkflowSummary } from "../../api/content/workflowsApi";
import type { HtmlPage } from "../../api/threads/htmlPagesApi";
import { dueRenderKey, type Presentation } from "./presentationWorkflow";

// Spec: IM-DOCUMENTS "There by default": a render is due while the version has no page, or only one older than its
// newest acceptance; the same due state gives the same start key, so the server's start returns the Run it made.
const ITEM = "01a18493-0000-7000-8000-0000000000aa";
const presentation = (page: HtmlPage | null): Presentation => ({ workflow: { reference: `${ITEM}@${"e".repeat(40)}` } as WorkflowSummary, contentVersion: "content@v", readAt: 0, page });
const PAGE = { recordedAt: "2026-11-23T10:00:00Z" } as HtmlPage;

it("is due without a page, under a key of the Workflow item and the newest acceptance", () => {
  expect(dueRenderKey(presentation(null), ["2026-11-20T00:00:00Z", "2026-11-23T09:00:00.5+00:00"])).toBe(`due.${ITEM}.${String(Date.parse("2026-11-23T09:00:00.500Z"))}`);
});

it("is due over a page older than the newest acceptance, and not over a newer one", () => {
  expect(dueRenderKey(presentation(PAGE), ["2026-11-23T11:00:00Z"])).toBe(`due.${ITEM}.${String(Date.parse("2026-11-23T11:00:00Z"))}`);
  expect(dueRenderKey(presentation(PAGE), ["2026-11-23T09:00:00Z"])).toBeNull();
});

it("is not due without accepted results, and keys results accepted before their time was kept by `none`", () => {
  expect(dueRenderKey(presentation(null), [])).toBeNull();
  expect(dueRenderKey(presentation(null), [null])).toBe(`due.${ITEM}.none`);
  expect(dueRenderKey(presentation(PAGE), [null])).toBeNull();
});
