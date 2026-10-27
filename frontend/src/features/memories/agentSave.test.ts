import { describe, expect, it } from "vitest";
import type { ToolCallPayload } from "../../api/threads/liveMessages";
import { agentMemorySave } from "./agentSave";

function call(overrides: Partial<ToolCallPayload>): ToolCallPayload {
  return {
    kind: "tool_call",
    turn_id: "turn",
    tool: "save_memory",
    arguments: { title: "Petitioner is a role", scope: "project", sources: ["thread#3"], replaces: null },
    outcome: "ok",
    result_summary: { memory_id: "m1", state: "proposed" },
    references_read: [],
    started_at: "2026-10-21T10:00:00.000",
    duration_milliseconds: 12,
    ...overrides,
  };
}

describe("an agent's saved memory, as the Thread records it", () => {
  it("reads whether it was kept at once or waits for a person", () => {
    expect(agentMemorySave(call({}))).toEqual({ state: "proposed", scope: "project", title: "Petitioner is a role", memoryId: "m1" });
    expect(agentMemorySave(call({ result_summary: { memory_id: "m1", state: "active" } }))?.state).toBe("active");
  });

  it("has no title for a personal memory", () => {
    const saved = agentMemorySave(call({ arguments: { title: null, scope: "personal", sources: [], replaces: null } }));
    expect(saved).toEqual({ state: "proposed", scope: "personal", title: null, memoryId: "m1" });
  });

  it("ignores other tools and saves that failed", () => {
    expect(agentMemorySave(call({ tool: "read_memories" }))).toBeNull();
    expect(agentMemorySave(call({ outcome: "permission_denied", result_summary: {} }))).toBeNull();
  });
});
