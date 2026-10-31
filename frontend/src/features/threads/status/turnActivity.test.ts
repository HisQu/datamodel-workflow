import { describe, expect, it } from "vitest";
import { formatElapsed, turnActivityKey } from "./turnActivity";

describe("turnActivityKey", () => {
  it("never says the agent works on a running tool step (F67)", () => {
    expect(turnActivityKey({ executor: "tool", state: "running", displayState: "running", modelBytes: null })).toBe("threads.turnActivity.toolRunning");
    expect(turnActivityKey({ executor: "agent", state: "running", displayState: "running", modelBytes: null })).toBe("threads.turnStates.running");
  });

  it("words the other states alike for both, a turn being written as waiting", () => {
    expect(turnActivityKey({ executor: "tool", state: "dispatched", displayState: "running", modelBytes: null })).toBe("threads.turnStates.dispatched");
    expect(turnActivityKey({ executor: "agent", state: null, displayState: "queued", modelBytes: null })).toBe("threads.turnStates.queued");
  });

  // Spec: TR-B1-01, X-2 and taste r1 T1-2 (WD-4 L-2a): what the turn waits for is module C's one statement, never Running.
  it("says what C says the turn waits for: its tool's approval, the host's PC to reconnect, or a free slot", () => {
    expect(turnActivityKey({ executor: "tool", state: "queued", displayState: "approval", modelBytes: null })).toBe("threads.turnActivity.awaitingApproval");
    expect(turnActivityKey({ executor: "agent", state: "dispatched", displayState: "offline", modelBytes: null })).toBe("threads.turnActivity.hostOffline");
    expect(turnActivityKey({ executor: "agent", state: "dispatched", displayState: "slot", modelBytes: null })).toBe("threads.turnActivity.waitingForSlot");
    expect(turnActivityKey({ executor: "tool", state: "queued", displayState: "slot", modelBytes: null })).toBe("threads.turnActivity.waitingForSlot");
  });

  it("says a tool step downloads its embedding model until the download is over (V-4)", () => {
    const running = { executor: "tool", state: "running", displayState: "running" } as const;
    expect(turnActivityKey({ ...running, modelBytes: 230_000_000 })).toBe("threads.turnActivity.fetchingModel");
    expect(turnActivityKey({ ...running, modelBytes: null })).toBe("threads.turnActivity.toolRunning");
  });
});

describe("formatElapsed", () => {
  it("reads like a clock, hours only once they count", () => {
    expect(formatElapsed(42_000)).toBe("0:42");
    expect(formatElapsed(725_000)).toBe("12:05");
    expect(formatElapsed(3_729_000)).toBe("1:02:09");
    expect(formatElapsed(-500)).toBe("0:00");
  });
});
