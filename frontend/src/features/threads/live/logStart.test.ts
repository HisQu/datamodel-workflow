import { describe, expect, it } from "vitest";
import type { ThreadEntry } from "../../../api/threads/liveMessages";
import type { LiveConnectionState } from "./liveConnection";
import { logStartOf } from "./logStart";
import type { LiveThreadEntries } from "./liveThread";
import { appendEntries, emptyThreadLog } from "./threadLog";

// Spec: usability round 4, P1 (4 Nov): a Run's log said "Loading entries…" for good while its live socket could not
// open: a web origin the server refuses answers each try with HTTP 403, which the browser sees as 1006, and the
// client tries again and again. The log shows entries once they come, says it is loading while the socket opens
// or is open, and once a try has failed says that no live connection reaches the server (threads.md T-15).

const waiting = (
  delivery: LiveThreadEntries["delivery"] = "subscribing",
  numbers: readonly number[] = [],
): LiveThreadEntries => ({
  log: appendEntries(
    emptyThreadLog("run-1", 0),
    numbers.map((number) => ({ number }) as ThreadEntry),
  ).log,
  delivery,
  error: null,
  loadingEarlier: false,
});

const open: LiveConnectionState = { status: "open" };
const firstTry: LiveConnectionState = { status: "connecting", failures: 0 };
const failedTries: readonly LiveConnectionState[] = [
  { status: "waitingToRetry", failures: 3, retryInMilliseconds: 4000 },
  { status: "connecting", failures: 3 },
  { status: "refused" },
  { status: "sessionEnded" },
];

describe("what a Run's log shows before its first entries", () => {
  it("says no live connection reaches the server once a try failed, instead of loading for good", () => {
    for (const connection of failedTries) {
      expect(logStartOf(waiting(), connection)).toBe("noConnection");
    }
    // says it is loading while the socket opens for the first time or is open and the answer is due.
    expect(logStartOf(undefined, firstTry)).toBe("loading");
    expect(logStartOf(waiting(), firstTry)).toBe("loading");
    expect(logStartOf(waiting(), open)).toBe("loading");
  });

  it("shows the log once entries came or the server answered, whatever the socket does since", () => {
    for (const connection of [open, firstTry, ...failedTries]) {
      expect(logStartOf(waiting("subscribing", [1, 2]), connection)).toBe("started");
      expect(logStartOf(waiting("following"), connection)).toBe("started");
      expect(logStartOf(waiting("failed"), connection)).toBe("started");
    }
  });
});
