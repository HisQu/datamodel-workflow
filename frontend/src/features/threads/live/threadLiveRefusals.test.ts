import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { EntriesPage } from "../../../api/threads/threadDecoders";
import type { Refusal } from "../../../api/http/refusedRequests";
import { UiErrorException } from "../../../errors/uiError";
import { asksForReach } from "../../../projects/reachQuestion";
import { message } from "../entries/logFixtures";
import { fakeSockets, liveError, type FakeSocket } from "./liveSocketDouble";
import { ThreadLiveClient } from "./threadLiveClient";

/**
 * Spec: web-app.md WA-15, threads.md T-15: what the live connection tells the window when the server refuses what it
 * follows, and how soon it connects again after the server closed it for lost access (4403). Fictional data.
 */

let told: Refusal[];
let made: FakeSocket[];
let live: ThreadLiveClient;
let reads: () => Promise<EntriesPage>;

beforeEach(() => {
  vi.useFakeTimers();
  told = [];
  // A refill that never ends.
  reads = () => new Promise<EntriesPage>(() => undefined);
  const sockets = fakeSockets();
  made = sockets.made;
  live = new ThreadLiveClient({
    socketUrl: () => "ws://dmw.example.invalid/live",
    readEntries: () => reads(),
    onSessionEnded: () => undefined,
    onRefused: (refused) => told.push(refused),
    createSocket: sockets.createSocket,
  });
});
afterEach(() => {
  live.dispose();
  vi.useRealTimers();
});

const says = (data: string) => made.at(-1)?.fire("message", { data });
const refusesRun = () => says(liveError({ thread_id: "run-1" }, "resource_not_found", 404));

it.each<[string, () => void, boolean[]]>([
  ["a followed project", () => says(liveError({ project_id: "project" }, "resource_not_found", 404)), [true]],
  ["a watched Run", refusesRun, [true]],
  [
    "a Run being read over HTTP",
    () => {
      says(JSON.stringify({ type: "resync_required", thread_id: "run-1", last_entry_number: 900 }));
      refusesRun();
    },
    [true],
  ],
  [
    "one subscription too many",
    () => says(liveError({ project_id: "project" }, "content_limit_exceeded", 413)),
    [false],
  ],
  ["lost access, by closing", () => made.at(-1)?.fire("close", { code: 4403 }), [true]],
  ["nothing: the connection drops", () => made.at(-1)?.fire("close"), []],
])("tells the window of a refusal: %s", (_refused, happens, asks) => {
  live.watchProject("project", 50);
  live.watch("run-1", 0);
  made[0]?.fire("open");
  happens();
  expect(told.map(asksForReach)).toEqual(asks);
});

it("tells the window of the refusal of a Run and a project nobody follows any more", () => {
  live.watch("run-2", 0);
  const leave = [live.watch("run-1", 0), live.watchProject("project", 50)];
  made[0]?.fire("open");
  for (const unwatch of leave) unwatch();
  refusesRun();
  says(liveError({ project_id: "project" }, "resource_not_found", 404));
  expect(told.map(asksForReach)).toEqual([true, true]);
});

it("connects again by itself after lost access, never sooner than 5 s, however often the check fails", () => {
  live.watchProject("project", 50);
  const [started, openedAt] = [Date.now(), [] as number[]];
  while (Date.now() - started < 60_000) {
    if (made.length > openedAt.length) {
      openedAt.push(Date.now() - started);
      made.at(-1)?.fire("open");
      made.at(-1)?.fire("close", { code: 4403 });
    }
    vi.advanceTimersByTime(100);
  }
  expect(openedAt).toEqual(Array.from({ length: 12 }, (_, index) => index * 5000));
});

it("connects at once when asked, and follows again what is still watched", () => {
  live.watchProject("project", 50);
  made[0]?.fire("open");
  made[0]?.fire("close", { code: 4403 });
  // Another page opened meanwhile waits with the rest.
  live.watch("run-1", 0);
  expect(made).toHaveLength(1);
  live.retryNow();
  expect(made).toHaveLength(2);
  made[1]?.fire("open");
  expect(made[1]?.sent.map(({ type }) => type)).toEqual(["subscribe", "subscribe_project"]);
});

it("drops the error of a refused Run once it is followed again", () => {
  live.watch("run-1", 0);
  made[0]?.fire("open");
  says(liveError({ thread_id: "run-1" }, "content_limit_exceeded", 413));
  expect(live.thread("run-1")?.entries).toMatchObject({ delivery: "failed", error: { kind: "problem" } });
  made[0]?.fire("close");
  live.retryNow();
  made[1]?.fire("open");
  says(JSON.stringify({ type: "entries", thread_id: "run-1", entries: [] }));
  expect(live.thread("run-1")?.entries).toMatchObject({ delivery: "following", error: null });
});

it("keeps the error of reading earlier entries while the Run is followed again, until they are read", async () => {
  live.watch("run-1", 1);
  made[0]?.fire("open");
  says(liveError({ thread_id: "run-1" }, "content_limit_exceeded", 413));
  reads = () => Promise.reject(new UiErrorException({ kind: "serverTimedOut" }));
  await live.loadEarlier("run-1");
  made[0]?.fire("close");
  live.retryNow();
  made[1]?.fire("open");
  says(JSON.stringify({ type: "entries", thread_id: "run-1", entries: [] }));
  const timedOut = { kind: "serverTimedOut" };
  expect(live.thread("run-1")?.entries).toMatchObject({ delivery: "following", error: null, earlierError: timedOut });
  reads = () => Promise.resolve({ entries: [message(1)], lastEntryNumber: 1 });
  await live.loadEarlier("run-1");
  expect(live.thread("run-1")?.entries).toMatchObject({ log: { base: 0 }, earlierError: null });
});
