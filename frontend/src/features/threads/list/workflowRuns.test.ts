import { expect, it } from "vitest";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import type { ProjectThreadList } from "./projectThreads";
import { runsOfWorkflow, shownRunsOfWorkflow } from "./workflowRuns";

const ITEM = "01a15806-0000-7000-8000-000000000001";
const OTHER = "01a15806-0000-7000-8000-000000000002";
const run = (
  threadId: string,
  workflow: { reference: string; active: boolean } | null,
  lastEntryAt = "2026-10-01T09:00:00Z",
): ThreadSummary => ({
  threadId,
  projectId: "fictional-project",
  title: `Fictional ${threadId}`,
  parent: null,
  state: "live",
  host: "ada",
  createdAt: "2026-10-01T09:00:00Z",
  latestTurnRequestedAt: null,
  latestTurnFinishedAt: null,
  latestPersonWrittenAt: null,
  lastEntryNumber: 3,
  lastEntryAt,
  attachedConnector: null,
  projection: {
    revision: 1,
    through_entry: 1,
    display_status: "done",
    waited_on_status: "done",
    ...(workflow === null ? {} : { workflow: { ...workflow, completed: false } }),
  },
  canSettle: true,
  canSnooze: true,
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
  expect(runsOfWorkflow(runs, `${ITEM}@${"a".repeat(40)}`).map((found) => found.threadId)).toEqual([
    "newer-version",
    "older-version",
  ]);
});

// Spec: #192: filtered by a Workflow, the sidebar lists that Workflow's Runs as the server reads them, beyond the
// project's newest page, and stays live: the followed list is newer for the Runs it holds, adds a Run just started,
// and drops one that switched away; another Workflow's Run never shows.
it("lists a Workflow's Runs as read, kept current by the followed list", () => {
  const version = `${ITEM}@${"a".repeat(40)}`;
  const read = [
    run("switches-away", { reference: version, active: true }, "2026-10-03T09:00:00Z"),
    run("old", { reference: version, active: true }, "2026-09-01T09:00:00Z"),
  ];
  const followed: ProjectThreadList = {
    projectId: "fictional-project",
    delivery: "following",
    placementsChanged: 0,
    threads: [
      run("just-started", { reference: version, active: true }, "2026-10-05T09:00:00Z"),
      run("switches-away", { reference: version, active: false }, "2026-10-04T09:00:00Z"),
      run("other", { reference: `${OTHER}@${"a".repeat(40)}`, active: true }, "2026-10-04T09:00:00Z"),
    ],
  };
  expect(shownRunsOfWorkflow(read, followed, version, 3)?.map((shown) => shown.threadId)).toEqual([
    "just-started",
    "old",
  ]);
  expect(shownRunsOfWorkflow(read, undefined, version, 3)?.map((shown) => shown.threadId)).toEqual([
    "switches-away",
    "old",
  ]);
  expect(shownRunsOfWorkflow(null, followed, version, 3)).toBeNull();
});

// Spec: #192 (Sol on 7b1777aa8, P2-4): a read Run the followed list no longer holds, though it covers its time, was
// erased or left: it goes; while the followed list holds all the project's Runs, every Run it lacks went.
it("drops a read Run the followed list dropped within the time it covers", () => {
  const version = `${ITEM}@${"a".repeat(40)}`;
  const read = [
    run("erased", { reference: version, active: true }, "2026-10-03T09:00:00Z"),
    run("old", { reference: version, active: true }, "2026-09-01T09:00:00Z"),
  ];
  const threads = [
    run("newest", { reference: version, active: true }, "2026-10-05T09:00:00Z"),
    run("other", null, "2026-10-01T09:00:00Z"),
  ];
  const followed: ProjectThreadList = {
    projectId: "fictional-project",
    delivery: "following",
    placementsChanged: 0,
    threads,
  };
  expect(shownRunsOfWorkflow(read, followed, version, 2)?.map((shown) => shown.threadId)).toEqual(["newest", "old"]);
  expect(shownRunsOfWorkflow(read, followed, version, 3)?.map((shown) => shown.threadId)).toEqual(["newest"]);
});
