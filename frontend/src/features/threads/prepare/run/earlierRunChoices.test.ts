import { expect, it } from "vitest";
import type { ThreadSummary } from "../../../../api/threads/threadDecoders";
import { earlierRunsOn, EARLIER_RUNS_SHOWN } from "./earlierRunChoices";

const thread = (threadId: string, subject: string | null, lastEntryAt: string): ThreadSummary => ({
  threadId,
  subject,
  lastEntryAt,
  projectId: "project",
  title: threadId,
  parent: null,
  state: "saved",
  host: "host",
  lastEntryNumber: 3,
  attachedConnector: null,
  projection: { revision: 3, through_entry: 3, display_status: "done", waited_on_status: "done" },
  canSettle: true,
  canSnooze: true,
  createdAt: "2026-10-01T09:00:00Z",
  latestTurnRequestedAt: null,
  latestTurnFinishedAt: null,
  latestPersonWrittenAt: null,
});

it("offers the runs on the same document at any version or segment, newest first", () => {
  const threads = [
    thread("old", "letter-1@v1", "2026-10-01T10:00:00Z"),
    thread("segment", "letter-1@v2#part.1", "2026-10-02T10:00:00Z"),
    thread("other", "letter-10@v1", "2026-10-03T10:00:00Z"),
    thread("free", null, "2026-10-04T10:00:00Z"),
  ];
  const subject = { document: { documentId: "letter-1", version: "v2" }, label: "Letter 1" };
  expect(earlierRunsOn(threads, subject).map((run) => run.threadId)).toEqual(["segment", "old"]);
  // offers a bounded number.
  {
    const threads = Array.from({ length: EARLIER_RUNS_SHOWN + 3 }, (_, index) =>
      thread(`t${String(index)}`, "letter-1@v1", `2026-10-${String(10 + index)}T10:00:00Z`),
    );
    expect(
      earlierRunsOn(threads, { document: { documentId: "letter-1", version: "v1" }, label: "Letter 1" }),
    ).toHaveLength(EARLIER_RUNS_SHOWN);
  }
});
