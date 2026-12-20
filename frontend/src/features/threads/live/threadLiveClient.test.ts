import { describe, expect, it, vi } from "vitest";
import type { ThreadEntry } from "../../../api/threads/liveMessages";
import type { EntriesPage } from "../../../api/threads/threadDecoders";
import { ThreadLiveClient } from "./threadLiveClient";

// Spec: WD-4 (Sol code reviews c1 C1-03, c2 C2-01, C2-03, C2-04): the run graph follows a Run from its
// last entry; the Run view opened beside it shares the same log and still gets the history it asks
// for, read in pages the server serves whole and that adjoin, also when it asks while a read runs.
const SERVER_PAGE = 200;

/** A server holding entries 1 to `last`: each read gives those after `after`, at most its page (configurable, `ThreadsSettings`). */
function server(last: number, page = SERVER_PAGE) {
  const reads: [number, number][] = [];
  const readEntries = vi.fn((_thread: string, after: number, limit: number): Promise<EntriesPage> => {
    reads.push([after, limit]);
    const count = Math.max(0, Math.min(limit, page, last - after));
    const entries = Array.from({ length: count }, (_, index) => ({ number: after + index + 1 }) as ThreadEntry);
    return Promise.resolve({ entries, lastEntryNumber: last });
  });
  return { reads, readEntries };
}

function client(
  readEntries: (threadId: string, after: number, limit: number) => Promise<EntriesPage>,
): ThreadLiveClient {
  // A socket that never opens: these watchers read history over HTTP only.
  const socket = {
    readyState: 0,
    addEventListener: () => undefined,
    close: () => undefined,
    send: () => undefined,
  } as unknown as WebSocket;
  return new ThreadLiveClient({
    socketUrl: () => "ws://dmw.example.invalid/live",
    readEntries,
    onSessionEnded: () => undefined,
    createSocket: () => socket,
  });
}

const numbers = (live: ThreadLiveClient) =>
  live.thread("run-1")?.entries.log.entries.map((entry) => entry.number) ?? [];

describe("a second watcher of a Run", () => {
  it("gets every entry after its start, in adjoining pages the server serves whole", async () => {
    const { reads, readEntries } = server(1000);
    const live = client(readEntries);
    live.watch("run-1", 1000);

    live.watch("run-1", 750);

    await vi.waitFor(() => {
      expect(live.thread("run-1")?.entries.loadingEarlier).toBe(false);
    });
    expect(live.thread("run-1")?.entries.log.base).toBe(750);
    expect(numbers(live)).toEqual(Array.from({ length: 250 }, (_, index) => 751 + index));
    expect(reads.every(([, limit]) => limit <= SERVER_PAGE)).toBe(true);
    expect(live.thread("run-1")?.entries.log.violations).toEqual([]);
  });

  it("gets them whole from a server whose page is smaller than a read asks for (Sol c3, C3-01)", async () => {
    const { readEntries } = server(1000, 50);
    const live = client(readEntries);
    live.watch("run-1", 1000);

    live.watch("run-1", 750);

    await vi.waitFor(() => {
      expect(live.thread("run-1")?.entries.loadingEarlier).toBe(false);
    });
    expect(numbers(live)).toEqual(Array.from({ length: 250 }, (_, index) => 751 + index));
    expect(live.thread("run-1")?.entries.log.violations).toEqual([]);
  });

  it("keeps an earlier start asked for while another read runs, and reads it in after", async () => {
    const { readEntries } = server(1000);
    const live = client(readEntries);
    live.watch("run-1", 1000);
    void live.loadEarlier("run-1");

    live.watch("run-1", 805);

    await vi.waitFor(() => {
      expect(live.thread("run-1")?.entries.loadingEarlier).toBe(false);
    });
    expect(live.thread("run-1")?.entries.log.base).toBe(805);
  });

  it("reads nothing for a watcher that wants no earlier entry than the log holds", () => {
    const { readEntries } = server(1000);
    const live = client(readEntries);
    live.watch("run-1", 900);
    live.watch("run-1", 1000);
    expect(readEntries).not.toHaveBeenCalled();
  });
});
