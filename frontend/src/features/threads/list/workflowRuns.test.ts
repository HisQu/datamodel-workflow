import { expect, it } from "vitest";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import { runsOfWorkflow } from "./workflowRuns";

const ITEM = "01a15806-0000-7000-8000-000000000001";
const OTHER = "01a15806-0000-7000-8000-000000000002";
const run = (threadId: string, workflow: { reference: string; active: boolean } | null): ThreadSummary => ({
  threadId,
  projectId: "fictional-project",
  title: `Fictional ${threadId}`,
  parent: null,
  state: "live",
  host: "ada",
  createdAt: "2026-10-01T09:00:00Z", latestTurnRequestedAt: null, latestTurnFinishedAt: null, latestPersonWrittenAt: null,
  lastEntryNumber: 3,
  lastEntryAt: "2026-10-01T09:00:00Z",
  attachedConnector: null,
  projection: { revision: 1, through_entry: 1, display_status: "done", ...(workflow === null ? {} : { workflow: { ...workflow, completed: false } }) },
  canSettleOrSnooze: true,
  subject: null,
});

// Spec: #192 ("alle Threads die zu diesem Workflow gehören"): a Workflow's Runs are those that follow it now, at any of its
// versions; a Run that switched away from it, a free Run and another Workflow's Run are not, and the list keeps its order.
it("finds the Runs that follow any version of a Workflow now", () => {
  const runs = [
    run("newer-version", { reference: `${ITEM}@${"b".repeat(40)}`, active: true }),
    run("free", null),
    run("switched-away", { reference: `${ITEM}@${"a".repeat(40)}`, active: false }),
    run("other", { reference: `${OTHER}@${"a".repeat(40)}`, active: true }),
    run("older-version", { reference: `${ITEM}@${"a".repeat(40)}`, active: true }),
  ];
  expect(runsOfWorkflow(runs, `${ITEM}@${"a".repeat(40)}`).map((found) => found.threadId)).toEqual(["newer-version", "older-version"]);
});
