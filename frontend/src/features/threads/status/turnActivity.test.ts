import { describe, expect, it } from "vitest";
import { turnActivityKey } from "./turnActivity";

describe("turnActivityKey", () => {
  it("never says the agent works on a running tool step (F67)", () => {
    expect(turnActivityKey({ executor: "tool", state: "running" })).toBe("threads.turnActivity.toolRunning");
    expect(turnActivityKey({ executor: "agent", state: "running" })).toBe("threads.turnStates.running");
  });

  it("words the other states alike for both, a turn being written as waiting", () => {
    expect(turnActivityKey({ executor: "tool", state: "dispatched" })).toBe("threads.turnStates.dispatched");
    expect(turnActivityKey({ executor: "agent", state: null })).toBe("threads.turnStates.queued");
  });
});
