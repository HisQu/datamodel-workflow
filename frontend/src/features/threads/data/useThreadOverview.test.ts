import { describe, expect, it } from "vitest";
import type { ThreadEntry } from "../../../api/threads/liveMessages";
import type { ThreadOverview } from "../../../api/threads/threadDecoders";
import type { LiveThreadSnapshot } from "../live/threadLiveClient";
import { overviewIsStale } from "./useThreadOverview";

const OVERVIEW = { lastEntryNumber: 4, host: "host-1", attachedConnector: null, state: "saved" } as unknown as ThreadOverview;

function liveWith(entry: Pick<ThreadEntry, "number" | "payload">): LiveThreadSnapshot {
  return { log: { entries: [entry] }, state: null } as unknown as LiveThreadSnapshot;
}

describe("when the Thread's overview is read again", () => {
  it("reads it again after a rename, so the header shows the new title (Sol round 1, S1)", () => {
    const renamed = liveWith({ number: 5, payload: { kind: "title_changed", title: "Sonstwo, second pass", previous_entry: 4 } });
    expect(overviewIsStale(OVERVIEW, renamed)).toBe(true);
  });

  it("reads it again after a message, which may wait for its sender's own agent (R2)", () => {
    const message = liveWith({ number: 5, payload: { kind: "message", text: "Fine.", mentions: [] } });
    expect(overviewIsStale(OVERVIEW, message)).toBe(true);
  });

  it("keeps it for an entry that changes nothing it says, or one it already counts", () => {
    const requested = liveWith({ number: 5, payload: { kind: "turn_requested" } } as unknown as Pick<ThreadEntry, "number" | "payload">);
    const counted = liveWith({ number: 4, payload: { kind: "title_changed", title: "Old", previous_entry: 3 } });
    expect(overviewIsStale(OVERVIEW, requested)).toBe(false);
    expect(overviewIsStale(OVERVIEW, counted)).toBe(false);
  });
});
