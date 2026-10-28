import { describe, expect, it } from "vitest";
import type { ThreadEntry } from "../../api/threads/liveMessages";
import { memoryUnderReview } from "./memoryUnderReview";

const MEMORY = "01a15d66-5dbb-777c-925f-79bdd2ffe997";

// A fictional Thread of "Review memories": entry 4 asks a person to review one memory.
const reviewRequest = {
  number: 4,
  payload: {
    kind: "human_step_requested",
    step_key: "review",
    instructions: "",
    response: { kind: "review_memory", input: "memory" },
    inputs: [{ slot: "memory", from_entry: 2, text: MEMORY }],
  },
} as unknown as ThreadEntry;

describe("the memory a Thread's waiting review step decides (OW-07)", () => {
  it("is the reviewed memory while the step waits in a Thread not closed", () => {
    expect(memoryUnderReview([reviewRequest], 4, false)).toBe(MEMORY);
  });

  it("is none once the step is answered or the Thread is closed, so the card decides again", () => {
    expect(memoryUnderReview([reviewRequest], null, false)).toBeNull();
    expect(memoryUnderReview([reviewRequest], 4, true)).toBeNull();
  });
});
