import { describe, expect, it } from "vitest";
import type { EntryPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import { latestEntryOfStep } from "./stepEntries";

const THREAD = "0192f0c6-0000-7000-8000-00000000000a";

function entry(number: number, payload: EntryPayload): ThreadEntry {
  return { thread_id: THREAD, number, at: "2026-10-19T12:00:00Z", author: { kind: "system" }, payload };
}

const ENTRIES: readonly ThreadEntry[] = [
  entry(1, { kind: "workflow_event", event: "started", step_key: null, workflow: "0192f0e2-aaaa-7000-8000-000000000001@c0ffee1" }),
  entry(2, { kind: "workflow_event", event: "skipped", step_key: "prepare_subject.expand", workflow: null }),
  entry(3, { kind: "message", text: "Fictional note", mentions: [], addresses_agent: false }),
  entry(4, { kind: "workflow_event", event: "resumed", step_key: "prepare_subject.expand", workflow: null }),
];

describe("latestEntryOfStep", () => {
  it("finds the newest entry that records the step, by its flattened key", () => {
    expect(latestEntryOfStep(ENTRIES, "prepare_subject.expand")).toBe(4);
  });

  it("is null for a step without an entry among those held", () => {
    expect(latestEntryOfStep(ENTRIES, "annotate")).toBeNull();
  });
});
