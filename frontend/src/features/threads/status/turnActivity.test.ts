import { describe, expect, it } from "vitest";
import { formatElapsed, turnActivityKey } from "./turnActivity";

describe("turnActivityKey", () => {
  it("never says the agent works on a running tool step (F67)", () => {
    expect(turnActivityKey({ executor: "tool", state: "running", awaitingApproval: false, waitingForSlotSince: null })).toBe("threads.turnActivity.toolRunning");
    expect(turnActivityKey({ executor: "agent", state: "running", awaitingApproval: false, waitingForSlotSince: null })).toBe("threads.turnStates.running");
  });

  it("words the other states alike for both, a turn being written as waiting", () => {
    expect(turnActivityKey({ executor: "tool", state: "dispatched", awaitingApproval: false, waitingForSlotSince: null })).toBe("threads.turnStates.dispatched");
    expect(turnActivityKey({ executor: "agent", state: null, awaitingApproval: false, waitingForSlotSince: null })).toBe("threads.turnStates.queued");
  });

  it("says a turn waiting for its tool's approval waits, whatever its state (TR-B1-01)", () => {
    expect(turnActivityKey({ executor: "tool", state: "queued", awaitingApproval: true, waitingForSlotSince: null })).toBe("threads.turnActivity.awaitingApproval");
  });

  it("says a turn the host's PC has no free slot for waits for one, never that the agent works (X-2)", () => {
    const since = "2026-10-29T14:34:51Z";
    expect(turnActivityKey({ executor: "agent", state: "queued", awaitingApproval: false, waitingForSlotSince: since })).toBe("threads.turnActivity.waitingForAgentSlot");
    expect(turnActivityKey({ executor: "agent", state: "dispatched", awaitingApproval: false, waitingForSlotSince: since })).toBe("threads.turnActivity.waitingForAgentSlot");
    expect(turnActivityKey({ executor: "tool", state: "queued", awaitingApproval: false, waitingForSlotSince: since })).toBe("threads.turnActivity.waitingForToolSlot");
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
