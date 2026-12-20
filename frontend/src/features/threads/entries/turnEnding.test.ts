import { describe, expect, it } from "vitest";
import type { ThreadEntry } from "../../../api/threads/liveMessages";
import { failedAttemptOf, incompleteReasonOf } from "./turnEnding";

function finished(number: number, payload: Record<string, unknown>): ThreadEntry {
  return { number, payload: { request_entry: 4, ...payload } } as unknown as ThreadEntry;
}

// Spec: F133 (Johannes, 25 Nov 14:16): a turn that stops short says so; it never looks finished.
describe("a completed turn's answer", () => {
  it("is incomplete when the agent stopped at a limit or the LLM refused", () => {
    expect(incompleteReasonOf({ outcome: "completed", stop_reason: "max_tokens" })).toBe("max_tokens");
    expect(incompleteReasonOf({ outcome: "completed", stop_reason: "max_turn_requests" })).toBe("max_turn_requests");
    expect(incompleteReasonOf({ outcome: "completed", stop_reason: "refusal" })).toBe("refusal");
    // Spec: threads.md T-3b: the time limit ended the turn and its last checked draft was handed in.
    // says the time limit ended a turn whose checked draft was handed in.
    expect(incompleteReasonOf({ outcome: "completed", stop_reason: "time_limit" })).toBe("time_limit");
    // is whole when the agent ended its turn, and a failed or stopped turn is not called incomplete.
    expect(incompleteReasonOf({ outcome: "completed", stop_reason: "end_turn" })).toBeNull();
    expect(incompleteReasonOf({ outcome: "completed", stop_reason: null })).toBeNull();
    expect(incompleteReasonOf({ outcome: "cancelled", stop_reason: "cancelled" })).toBeNull();
  });
});

// Spec: threads.md T-7 (module C's `output_missing`) and F133: a failed step says why its latest attempt failed, not
// "its problem is in the log" when that attempt recorded none.
describe("a failed step's latest attempt", () => {
  it("finished without the step's result, and says so with the limit it stopped at", () => {
    expect(
      failedAttemptOf(
        [finished(5, { kind: "turn_finished", outcome: "completed", stop_reason: "max_turn_requests" })],
        4,
      ),
    ).toEqual({ kind: "noOutput", incomplete: "max_turn_requests" });
    expect(
      failedAttemptOf([finished(5, { kind: "turn_finished", outcome: "completed", stop_reason: "end_turn" })], 4),
    ).toEqual({ kind: "noOutput", incomplete: null });
    expect(
      failedAttemptOf([finished(5, { kind: "tool_turn_finished", outcome: "completed", output_entries: [] })], 4),
    ).toEqual({ kind: "noOutput", incomplete: null });
    // was stopped, or recorded its problem.
    expect(
      failedAttemptOf([finished(5, { kind: "turn_finished", outcome: "cancelled", stop_reason: null })], 4),
    ).toEqual({ kind: "stopped" });
    expect(failedAttemptOf([finished(5, { kind: "turn_finished", outcome: "failed", stop_reason: null })], 4)).toEqual({
      kind: "problem",
    });
    // is unknown while its result is not in the log held, or when it answers another request.
    expect(failedAttemptOf([], 4)).toBeNull();
    expect(
      failedAttemptOf(
        [finished(5, { kind: "turn_finished", outcome: "completed", stop_reason: "max_tokens", request_entry: 3 })],
        4,
      ),
    ).toBeNull();
    expect(
      failedAttemptOf([finished(5, { kind: "turn_finished", outcome: "completed", stop_reason: "max_tokens" })], null),
    ).toBeNull();
  });
});
