import { describe, expect, it } from "vitest";
import { formatElapsed, turnActivityKey } from "./turnActivity";

describe("turnActivityKey", () => {
  it("never says the agent works on a running tool step (F67)", () => {
    expect(turnActivityKey({ executor: "tool", state: "running", awaitingApproval: false })).toBe("threads.turnActivity.toolRunning");
    expect(turnActivityKey({ executor: "agent", state: "running", awaitingApproval: false })).toBe("threads.turnStates.running");
  });

  it("words the other states alike for both, a turn being written as waiting", () => {
    expect(turnActivityKey({ executor: "tool", state: "dispatched", awaitingApproval: false })).toBe("threads.turnStates.dispatched");
    expect(turnActivityKey({ executor: "agent", state: null, awaitingApproval: false })).toBe("threads.turnStates.queued");
  });

  it("says a turn waiting for its tool's approval waits, whatever its state (TR-B1-01)", () => {
    expect(turnActivityKey({ executor: "tool", state: "queued", awaitingApproval: true })).toBe("threads.turnActivity.awaitingApproval");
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
