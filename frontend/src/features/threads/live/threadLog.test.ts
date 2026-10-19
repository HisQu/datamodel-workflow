import { describe, expect, it } from "vitest";
import type { ThreadEntry } from "../../../api/threads/liveMessages";
import { appendEntries, emptyThreadLog, lastNumberOf, prependEntries, resumeAfter } from "./threadLog";

const THREAD = "0192f0c6-0000-7000-8000-00000000000a";

function message(number: number, text = `Fictional note ${String(number)}`): ThreadEntry {
  return {
    thread_id: THREAD,
    number,
    at: "2026-10-19T12:00:00Z",
    author: { kind: "user", user_id: "0192f0c6-0000-7000-8000-0000000000b1" },
    payload: { kind: "message", text, mentions: [], addresses_agent: false },
  };
}

const numbers = (entries: readonly ThreadEntry[]) => entries.map((entry) => entry.number);

describe("thread log", () => {
  it("appends entries in log order and resumes after the last one", () => {
    const first = appendEntries(emptyThreadLog(THREAD, 0), [message(1), message(2)]);
    const second = appendEntries(first.log, [message(3)]);

    expect(numbers(second.log.entries)).toEqual([1, 2, 3]);
    expect(resumeAfter(second.log)).toBe(3);
    expect(second.violations).toEqual([]);
    expect(second.needsRefill).toBe(false);
  });

  it("starts after a base, as a resumed or tail-only subscription does", () => {
    const update = appendEntries(emptyThreadLog(THREAD, 41), [message(42)]);

    expect(lastNumberOf(update.log)).toBe(42);
    expect(numbers(update.log.entries)).toEqual([42]);
  });

  it("skips a repeated entry and reports it", () => {
    const held = appendEntries(emptyThreadLog(THREAD, 0), [message(1), message(2)]).log;
    const update = appendEntries(held, [message(2), message(3)]);

    expect(numbers(update.log.entries)).toEqual([1, 2, 3]);
    expect(update.violations).toEqual([{ kind: "repeat", receivedNumber: 2, sameContent: true }]);
    expect(update.log.violations).toHaveLength(1);
  });

  it("notices a repeat with other content", () => {
    const held = appendEntries(emptyThreadLog(THREAD, 0), [message(1)]).log;
    const update = appendEntries(held, [message(1, "Changed afterwards")]);

    expect(update.violations).toEqual([{ kind: "repeat", receivedNumber: 1, sameContent: false }]);
    expect(update.log.entries[0]?.payload).toEqual(message(1).payload);
  });

  it("stops at a gap, keeps what fits, and asks for a refill", () => {
    const update = appendEntries(emptyThreadLog(THREAD, 0), [message(1), message(3), message(4)]);

    expect(numbers(update.log.entries)).toEqual([1]);
    expect(update.violations).toEqual([{ kind: "gap", expectedNumber: 2, receivedNumber: 3 }]);
    expect(update.needsRefill).toBe(true);
    // The refill reads after the last entry held, and the log continues without a hole.
    const refilled = appendEntries(update.log, [message(2), message(3), message(4)]);
    expect(numbers(refilled.log.entries)).toEqual([1, 2, 3, 4]);
  });

  it("prepends an earlier page that ends right before the first entry held", () => {
    const tail = appendEntries(emptyThreadLog(THREAD, 3), [message(4), message(5)]).log;
    const update = prependEntries(tail, [message(1), message(2), message(3)]);

    expect(update.log.base).toBe(0);
    expect(numbers(update.log.entries)).toEqual([1, 2, 3, 4, 5]);
    expect(update.violations).toEqual([]);
  });

  it("refuses an earlier page that does not end at the base", () => {
    const tail = appendEntries(emptyThreadLog(THREAD, 3), [message(4)]).log;
    const update = prependEntries(tail, [message(1), message(2)]);

    expect(update.log.base).toBe(3);
    expect(update.violations).toEqual([{ kind: "misplacedPage", expectedLastNumber: 3, receivedLastNumber: 2 }]);
  });

  it("keeps only the contiguous end of an earlier page with a hole", () => {
    const tail = appendEntries(emptyThreadLog(THREAD, 3), [message(4)]).log;
    const update = prependEntries(tail, [message(1), message(3)]);

    expect(update.log.base).toBe(2);
    expect(numbers(update.log.entries)).toEqual([3, 4]);
    expect(update.violations).toEqual([{ kind: "gap", expectedNumber: 2, receivedNumber: 1 }]);
  });

  it("rejects a negative base", () => {
    expect(() => emptyThreadLog(THREAD, -1)).toThrow(RangeError);
  });
});
