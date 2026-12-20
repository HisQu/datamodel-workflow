import { describe, expect, it } from "vitest";
import type { EntryPayload } from "../../../api/threads/liveMessages";
import { checkOutput, entry, message, toolFinished, toolRequested } from "./logFixtures";
import { toolCall } from "./toolCallFixtures";
import { entriesOfBlock, logView, otherPersonsAgent, toolCallGroupStats, type LogBlock } from "./logBlocks";

const shape = (blocks: readonly LogBlock[]) =>
  blocks.map((block) =>
    block.kind === "entry" ? block.entry.number : entriesOfBlock(block).map((held) => held.number),
  );

describe("the log's blocks", () => {
  it("makes one block of a tool step's request, outputs and result", () => {
    const view = logView([
      message(1),
      toolRequested(2, "t1"),
      checkOutput(3, "t1", ["pass"]),
      checkOutput(4, "t1", ["pass"]),
      toolFinished(5, "t1"),
      message(6),
    ]);
    expect(shape(view.blocks)).toEqual([1, [2, 3, 4, 5], 6]);
    // keeps a running step open for what arrives next.
    {
      const view = logView([toolRequested(2, "t1"), checkOutput(3, "t1", ["pass"])]);
      expect(view.blocks).toMatchObject([{ kind: "toolStep", finished: null }]);
      expect(shape(view.blocks)).toEqual([[2, 3]]);
    }
    // starts a new block for a step that runs again.
    {
      const view = logView([
        toolRequested(2, "t1"),
        toolFinished(3, "t1"),
        toolRequested(4, "t2"),
        toolFinished(5, "t2"),
      ]);
      expect(shape(view.blocks)).toEqual([
        [2, 3],
        [4, 5],
      ]);
    }
  });

  it("keeps log order: an entry between a step's entries ends its block", () => {
    const view = logView([toolRequested(2, "t1"), message(3), checkOutput(4, "t1", ["pass"]), toolFinished(5, "t1")]);
    expect(shape(view.blocks)).toEqual([[2], 3, 4, 5]);
  });

  // Spec: an import's merge step merges while it runs, so the merge's outcome notice lands inside its entries (14 Dec walk);
  // it follows the step's block instead of splitting it.
  it("shows an outcome notice that lands inside a step's entries after its block", () => {
    const notice = entry(4, {
      kind: "outcome_notice",
      change_set_id: "c1",
      outcome: "merge",
      by: "ada",
      reason: "",
      merged_head: "h",
    } as unknown as EntryPayload);
    const view = logView([
      toolRequested(2, "t1"),
      checkOutput(3, "t1", ["pass"]),
      notice,
      checkOutput(5, "t1", ["pass"]),
      toolFinished(6, "t1"),
      message(7),
    ]);
    expect(shape(view.blocks)).toEqual([[2, 3, 5, 6], 4, 7]);
  });

  it("doesn't take another turn's output or result into a block", () => {
    const view = logView([toolRequested(2, "t1"), checkOutput(3, "t2", ["pass"]), toolFinished(4, "t2")]);
    expect(shape(view.blocks)).toEqual([[2], 3, 4]);
  });

  it("leaves an agent turn's entries as they are, and knows each turn's step", () => {
    const agentRequest = entry(2, {
      kind: "turn_requested",
      turn_id: "a1",
      step_key: "annotate",
      step: "annotate@v2",
    } as unknown as EntryPayload);
    const agentOutput = entry(3, {
      kind: "step_output",
      turn_id: "a1",
      part: "notes",
      output: { output_kind: "value", value_kind: "text", value: "Fictional", digest: "d" },
    });
    const view = logView([agentRequest, agentOutput, toolRequested(4, "t1", "check")]);
    expect(shape(view.blocks)).toEqual([2, 3, [4]]);
    expect(view.turnSteps.get("a1")).toEqual({ stepKey: "annotate", step: "annotate@v2" });
    expect(view.turnSteps.get("t1")).toEqual({ stepKey: "check", step: "check-step@v1" });
    // names no step for a reply turn's output.
    {
      const reply = entry(2, {
        kind: "turn_requested",
        turn_id: "r1",
        step_key: null,
        step: null,
      } as unknown as EntryPayload);
      expect(logView([reply]).turnSteps.has("r1")).toBe(false);
    }
  });

  it("knows whose request each agent turn answered, and names another person's agent only (F70, R2)", () => {
    const reply = entry(2, {
      kind: "turn_requested",
      turn_id: "r1",
      step_key: null,
      step: null,
      requested_by: "ada",
    } as unknown as EntryPayload);
    const view = logView([reply, toolRequested(3, "t1")]);
    const turn = view.agentTurns.get("r1") ?? null;
    expect(turn).toEqual({ requestedBy: "ada" });
    expect(view.agentTurns.has("t1")).toBe(false);
    expect(otherPersonsAgent(turn, "boris")).toBe("ada");
    expect(otherPersonsAgent(turn, "ada")).toBeNull();
    expect(otherPersonsAgent({ requestedBy: null }, "ada")).toBeNull();
  });
});

describe("consecutive agent tool calls", () => {
  it("groups only adjacent calls of the same turn", () => {
    expect(
      shape(logView([toolCall(1), toolCall(2), message(3), toolCall(4), toolCall(5, { turn_id: "turn-2" })]).blocks),
    ).toEqual([[1, 2], 3, [4], [5]]);
  });

  it("keeps memory cards separate and ends the group", () => {
    const memory = toolCall(2, {
      tool: "save_memory",
      result_summary: { state: "active" },
      arguments: { scope: "project", title: "Fictional memory" },
    });
    expect(shape(logView([toolCall(1), memory, toolCall(3)]).blocks)).toEqual([[1], 2, [3]]);
  });

  it("uses the first start and latest end, including overlapping calls", () => {
    expect(
      toolCallGroupStats([
        toolCall(1, { duration_milliseconds: 5000 }),
        toolCall(2, { started_at: "2026-10-20T09:04:01Z", duration_milliseconds: 100, outcome: "tool_error" }),
      ]),
    ).toEqual({ milliseconds: 5000, count: 2, failed: 1 });
    expect(toolCallGroupStats([])).toEqual({ milliseconds: 0, count: 0, failed: 0 });
  });
});

describe("the reviewed results an answer is compared with", () => {
  // A fictional review request and a plain one.
  const set = { output_kind: "annotations", document: "doc@v1", label_list: "labels@v1", annotations: [] } as const;
  const request = (response: Record<string, string>): EntryPayload => ({
    kind: "human_step_requested",
    step: "step@v1",
    step_key: "review",
    instructions: "Check.",
    response,
    inputs: [{ slot: "annotations", part: "result", from_entry: 3, text: "", value: { ...set, annotations: [] } }],
  });

  it("holds a review request's reviewed input by its entry number, and nothing for other steps", () => {
    const view = logView([
      entry(4, request({ kind: "review_output", input: "annotations" })),
      entry(5, request({ kind: "text" })),
    ]);
    expect([...view.reviewed.keys()]).toEqual([4]);
    expect(view.reviewed.get(4)).toEqual(set);
  });
});
