import { describe, expect, it } from "vitest";
import { formatElapsed, turnActivityKey } from "./turnActivity";

describe("turnActivityKey", () => {
  it("never says the agent works on a running tool step (F67)", () => {
    expect(
      turnActivityKey({
        executor: "tool",
        state: "running",
        displayState: "running",
        modelBytes: null,
        runsOnServer: false,
      }),
    ).toBe("threads.turnActivity.toolRunning");
    expect(
      turnActivityKey({
        executor: "agent",
        state: "running",
        displayState: "running",
        modelBytes: null,
        runsOnServer: false,
      }),
    ).toBe("threads.turnStates.running");
  });

  it("words the other states alike for both, a turn being written as waiting", () => {
    expect(
      turnActivityKey({
        executor: "tool",
        state: "dispatched",
        displayState: "running",
        modelBytes: null,
        runsOnServer: false,
      }),
    ).toBe("threads.turnStates.dispatched");
    expect(
      turnActivityKey({
        executor: "agent",
        state: null,
        displayState: "queued",
        modelBytes: null,
        runsOnServer: false,
      }),
    ).toBe("threads.turnStates.queued");
  });

  // Spec: package run-needs-honest (Sol r1): the server runs a built-in tool (P-3) from its claim on, so no DMW
  // Connector is named for it; a tool on the host's PC is still sent there first.
  it("says a built-in tool runs once the server claimed it, never that it was sent to a DMW Connector", () => {
    const claimed = { executor: "tool", state: "dispatched", displayState: "running", modelBytes: null } as const;
    expect(turnActivityKey({ ...claimed, runsOnServer: true })).toBe("threads.turnActivity.toolRunning");
    expect(turnActivityKey({ ...claimed, runsOnServer: false })).toBe("threads.turnStates.dispatched");
  });

  // Spec: TR-B1-01, X-2 and taste r1 T1-2 (WD-4 L-2a): what the turn waits for is module C's one statement, never Running.
  it("says what C says the turn waits for: its tool's approval, the host's PC to reconnect, or a free slot", () => {
    expect(
      turnActivityKey({
        executor: "tool",
        state: "queued",
        displayState: "approval",
        modelBytes: null,
        runsOnServer: false,
      }),
    ).toBe("threads.turnActivity.awaitingApproval");
    expect(
      turnActivityKey({
        executor: "agent",
        state: "dispatched",
        displayState: "offline",
        modelBytes: null,
        runsOnServer: false,
      }),
    ).toBe("threads.turnActivity.hostOffline");
    expect(
      turnActivityKey({
        executor: "agent",
        state: "dispatched",
        displayState: "slot",
        modelBytes: null,
        runsOnServer: false,
      }),
    ).toBe("threads.turnActivity.waitingForSlot");
    expect(
      turnActivityKey({
        executor: "tool",
        state: "queued",
        displayState: "slot",
        modelBytes: null,
        runsOnServer: false,
      }),
    ).toBe("threads.turnActivity.waitingForSlot");
  });

  it("says a tool step downloads its embedding model until the download is over (V-4)", () => {
    const running = { executor: "tool", state: "running", displayState: "running", runsOnServer: false } as const;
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
