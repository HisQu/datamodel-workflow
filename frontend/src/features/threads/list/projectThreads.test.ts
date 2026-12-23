import { describe, expect, it } from "vitest";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import {
  receivedPlacementsChange,
  receivedThreadLine,
  receivedThreadList,
  receivedThreadUnlisted,
  shownThreads,
  subscribingProjectList,
} from "./projectThreads";

const PROJECT = "0192f0c6-0000-7000-8000-0000000000p1";

function line(
  threadId: string,
  lastEntryNumber: number,
  lastEntryAt: string,
  changes: Partial<ThreadSummary> = {},
): ThreadSummary {
  return {
    threadId,
    projectId: PROJECT,
    title: `Fictional Thread ${threadId}`,
    parent: null,
    state: "live",
    host: "0192f0c6-0000-7000-8000-0000000000a1",
    lastEntryNumber,
    lastEntryAt,
    attachedConnector: null,
    projection: {
      revision: lastEntryNumber,
      through_entry: lastEntryNumber,
      display_status: "done",
      waited_on_status: "done",
    },
    canSettle: true,
    canSnooze: true,
    createdAt: "2026-10-01T09:00:00Z",
    latestTurnRequestedAt: null,
    latestTurnFinishedAt: null,
    latestPersonWrittenAt: null,
    ...changes,
  };
}

const OLDER = line("a", 4, "2026-10-19T10:00:00Z");
const NEWER = line("b", 9, "2026-10-19T11:00:00Z");

describe("a followed project's Thread list", () => {
  it("takes the list the server sends on subscribing, most recently active first", () => {
    const list = receivedThreadList(subscribingProjectList(PROJECT), [OLDER, NEWER]);
    expect(list.delivery).toBe("following");
    expect(list.threads?.map((thread) => thread.threadId)).toEqual(["b", "a"]);
  });

  it("replaces a changed line and moves it up; adds a new Thread", () => {
    const list = receivedThreadList(subscribingProjectList(PROJECT), [OLDER, NEWER]);
    const working = line("a", 6, "2026-10-19T12:00:00Z", {
      projection: { revision: 6, through_entry: 6, display_status: "working", waited_on_status: "working" },
    });
    const changed = receivedThreadLine(list, working);
    expect(changed.threads?.map((thread) => thread.threadId)).toEqual(["a", "b"]);
    expect(changed.threads?.[0]?.projection.display_status).toBe("working");
    const started = receivedThreadLine(changed, line("c", 1, "2026-10-19T12:30:00Z"));
    expect(started.threads?.map((thread) => thread.threadId)).toEqual(["c", "a", "b"]);
  });

  it("orders lines by module C's revision, which moves without an entry too (W-22, X15)", () => {
    const list = receivedThreadList(subscribingProjectList(PROJECT), [NEWER]);
    const approval = line("b", 9, "2026-10-19T11:00:00Z", {
      projection: { revision: 10, through_entry: 9, display_status: "approval", waited_on_status: "approval" },
    });
    const waits = receivedThreadLine(list, approval);
    expect(waits.threads?.[0]?.projection.display_status).toBe("approval");
    expect(receivedThreadLine(waits, NEWER)).toBe(waits);
  });

  it("ignores a line older than the one held, and lines before the list", () => {
    const list = receivedThreadList(subscribingProjectList(PROJECT), [NEWER]);
    expect(receivedThreadLine(list, line("b", 8, "2026-10-19T10:59:00Z"))).toBe(list);
    const waiting = subscribingProjectList(PROJECT);
    expect(receivedThreadLine(waiting, NEWER)).toBe(waiting);
  });

  // Spec: F158 part 3's erasure; Johannes, 3 Nov 23:45: a Run removed in the app leaves every list that held it at once.
  it("drops a removed Run's line, and changes nothing it didn't hold", () => {
    const list = receivedThreadList(subscribingProjectList(PROJECT), [OLDER, NEWER]);
    expect(receivedThreadUnlisted(list, "b").threads?.map((thread) => thread.threadId)).toEqual(["a"]);
    expect(receivedThreadUnlisted(list, "z")).toBe(list);
    const waiting = subscribingProjectList(PROJECT);
    expect(receivedThreadUnlisted(waiting, "b")).toBe(waiting);
  });

  it("keeps the held list while subscribing again, and resumes with the server's list", () => {
    const list = receivedThreadList(subscribingProjectList(PROJECT), [OLDER]);
    const reconnecting = subscribingProjectList(PROJECT, list);
    expect(reconnecting.threads).toEqual([OLDER]);
    expect(reconnecting.delivery).toBe("subscribing");
    const resumed = receivedThreadList(reconnecting, [line("a", 7, "2026-10-19T12:00:00Z"), NEWER]);
    expect(resumed.threads?.map((thread) => [thread.threadId, thread.lastEntryNumber])).toEqual([
      ["a", 7],
      ["b", 9],
    ]);
  });

  it("shows the followed list only while it is current, else the list read over HTTP", () => {
    const read = [OLDER];
    const followed = receivedThreadList(subscribingProjectList(PROJECT), [NEWER]);
    expect(shownThreads(read, followed)).toEqual([NEWER]);
    expect(shownThreads(read, subscribingProjectList(PROJECT, followed))).toBe(read);
    expect(shownThreads(read, { ...followed, delivery: "failed" })).toBe(read);
    expect(shownThreads(null, undefined)).toBeNull();
  });

  // Spec: F44, Sol S5: the person's placements are read again on each notice, and after each list, as a reconnect may have missed one.
  it("counts placement notices, and each list on (re)subscribing", () => {
    const following = receivedThreadList(subscribingProjectList(PROJECT), [OLDER]);
    const noticed = receivedPlacementsChange(receivedThreadLine(following, NEWER));
    const resubscribed = receivedThreadList(subscribingProjectList(PROJECT, noticed), [OLDER, NEWER]);
    expect([following.placementsChanged, noticed.placementsChanged, resubscribed.placementsChanged]).toEqual([1, 2, 3]);
  });
});
