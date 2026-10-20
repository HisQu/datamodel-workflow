import { describe, expect, it } from "vitest";
import type { EntryPayload } from "../../../api/threads/liveMessages";
import { checkOutput, entry, message, toolFinished, toolRequested } from "./logFixtures";
import { entriesOfBlock, logView, type LogBlock } from "./logBlocks";

const shape = (blocks: readonly LogBlock[]) =>
  blocks.map((block) => (block.kind === "entry" ? block.entry.number : entriesOfBlock(block).map((held) => held.number)));

describe("the log's blocks", () => {
  it("makes one block of a tool step's request, outputs and result", () => {
    const view = logView([message(1), toolRequested(2, "t1"), checkOutput(3, "t1", ["pass"]), checkOutput(4, "t1", ["pass"]), toolFinished(5, "t1"), message(6)]);
    expect(shape(view.blocks)).toEqual([1, [2, 3, 4, 5], 6]);
  });

  it("keeps a running step open for what arrives next", () => {
    const view = logView([toolRequested(2, "t1"), checkOutput(3, "t1", ["pass"])]);
    expect(view.blocks).toMatchObject([{ kind: "toolStep", finished: null }]);
    expect(shape(view.blocks)).toEqual([[2, 3]]);
  });

  it("keeps log order: an entry between a step's entries ends its block", () => {
    const view = logView([toolRequested(2, "t1"), message(3), checkOutput(4, "t1", ["pass"]), toolFinished(5, "t1")]);
    expect(shape(view.blocks)).toEqual([[2], 3, 4, 5]);
  });

  it("doesn't take another turn's output or result into a block", () => {
    const view = logView([toolRequested(2, "t1"), checkOutput(3, "t2", ["pass"]), toolFinished(4, "t2")]);
    expect(shape(view.blocks)).toEqual([[2], 3, 4]);
  });

  it("starts a new block for a step that runs again", () => {
    const view = logView([toolRequested(2, "t1"), toolFinished(3, "t1"), toolRequested(4, "t2"), toolFinished(5, "t2")]);
    expect(shape(view.blocks)).toEqual([[2, 3], [4, 5]]);
  });

  it("leaves an agent turn's entries as they are, and knows each turn's step", () => {
    const agentRequest = entry(2, { kind: "turn_requested", turn_id: "a1", step_key: "annotate", step: "annotate@v2" } as unknown as EntryPayload);
    const agentOutput = entry(3, { kind: "step_output", turn_id: "a1", part: "notes", output: { output_kind: "value", value_kind: "text", value: "Fictional", digest: "d" } });
    const view = logView([agentRequest, agentOutput, toolRequested(4, "t1", "check")]);
    expect(shape(view.blocks)).toEqual([2, 3, [4]]);
    expect(view.turnSteps.get("a1")).toEqual({ stepKey: "annotate", step: "annotate@v2" });
    expect(view.turnSteps.get("t1")).toEqual({ stepKey: "check", step: "check-step@v1" });
  });

  it("names no step for a reply turn's output", () => {
    const reply = entry(2, { kind: "turn_requested", turn_id: "r1", step_key: null, step: null } as unknown as EntryPayload);
    expect(logView([reply]).turnSteps.has("r1")).toBe(false);
  });
});
