import { describe, expect, it, vi } from "vitest";
import type { EntriesPage } from "../../../api/threads/threadDecoders";
import { ThreadLiveClient } from "./threadLiveClient";

// Spec: WD-4 (Sol code review c1, C1-03): the run graph follows a Run from its last entry; the Run
// view opened beside it shares the same log and still gets the recent history it asks for.
function client(readEntries: (threadId: string, after: number, limit: number) => Promise<EntriesPage>): ThreadLiveClient {
  // A socket that never opens: these watchers read history over HTTP only.
  const socket = { readyState: 0, addEventListener: () => undefined, close: () => undefined, send: () => undefined } as unknown as WebSocket;
  return new ThreadLiveClient({ socketUrl: "ws://dmw.example.invalid/live", readEntries, onSessionEnded: () => undefined, createSocket: () => socket });
}

describe("a second watcher of a Run", () => {
  it("has the earlier entries it starts after read in, once", async () => {
    const readEntries = vi.fn(() => Promise.resolve<EntriesPage>({ entries: [], lastEntryNumber: 40 }));
    const live = client(readEntries);
    live.watch("run-1", 40);
    expect(readEntries).not.toHaveBeenCalled();

    live.watch("run-1", 10);
    await Promise.resolve();

    expect(readEntries).toHaveBeenCalledExactlyOnceWith("run-1", 10, 30);
  });

  it("reads nothing for a watcher that wants no earlier entry than the log holds", () => {
    const readEntries = vi.fn(() => Promise.resolve<EntriesPage>({ entries: [], lastEntryNumber: 40 }));
    const live = client(readEntries);
    live.watch("run-1", 10);
    live.watch("run-1", 40);
    expect(readEntries).not.toHaveBeenCalled();
  });
});
