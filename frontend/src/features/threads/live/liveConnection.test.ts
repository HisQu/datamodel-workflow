import { describe, expect, it } from "vitest";
import { IllegalStateTransitionError } from "../../../shared/state/stateMachine";
import {
  INITIAL_LIVE_CONNECTION_STATE,
  LIVE_CLOSE_ACCESS_LOST,
  LIVE_CLOSE_SESSION_ENDED,
  retryDelayMilliseconds,
  transitionLiveConnection,
  type LiveConnectionEvent,
  type LiveConnectionState,
} from "./liveConnection";

function run(events: readonly LiveConnectionEvent[], from: LiveConnectionState = INITIAL_LIVE_CONNECTION_STATE) {
  return events.reduce(transitionLiveConnection, from);
}

const NORMAL_CLOSE = 1006;

describe("live connection", () => {
  it("retries a dropped socket soon, then backs off while attempts fail", () => {
    const dropped = run([{ type: "wanted" }, { type: "opened" }, { type: "closed", code: NORMAL_CLOSE }]);
    expect(dropped).toEqual({ status: "waitingToRetry", failures: 0, retryInMilliseconds: 500 });

    const failedTwice = run(
      [
        { type: "retryDue" },
        { type: "closed", code: NORMAL_CLOSE },
        { type: "retryDue" },
        { type: "closed", code: NORMAL_CLOSE },
      ],
      dropped,
    );
    expect(failedTwice).toEqual({ status: "waitingToRetry", failures: 2, retryInMilliseconds: 2000 });
    // opens when something is watched.
    expect(run([{ type: "wanted" }])).toEqual({ status: "connecting", failures: 0 });
    expect(run([{ type: "wanted" }, { type: "opened" }])).toEqual({ status: "open" });
    // caps the delay.
    expect(retryDelayMilliseconds(0)).toBe(500);
    expect(retryDelayMilliseconds(3)).toBe(4000);
    expect(retryDelayMilliseconds(20)).toBe(30_000);
  });

  it("stops retrying when the session ended", () => {
    const opened = run([{ type: "wanted" }, { type: "opened" }]);
    expect(run([{ type: "closed", code: LIVE_CLOSE_SESSION_ENDED }], opened)).toEqual({ status: "sessionEnded" });
    expect(() => run([{ type: "retryDue" }], { status: "sessionEnded" })).toThrow(IllegalStateTransitionError);
  });

  // Spec: threads.md T-15: a check that keeps failing closes each new socket, so the next waits 5 s at least.
  it("waits at least 5 s after a close for lost access, longer once attempts fail", () => {
    const lost = (from: LiveConnectionState) => run([{ type: "closed", code: LIVE_CLOSE_ACCESS_LOST }], from);
    expect(lost({ status: "open" })).toEqual({ status: "waitingToRetry", failures: 0, retryInMilliseconds: 5000 });
    expect(lost({ status: "connecting", failures: 4 })).toMatchObject({ retryInMilliseconds: 16_000 });
  });

  it("starts over when asked to try again", () => {
    expect(run([{ type: "retryRequested" }], { status: "sessionEnded" })).toEqual({
      status: "connecting",
      failures: 0,
    });
    expect(
      run([{ type: "retryRequested" }], { status: "waitingToRetry", failures: 5, retryInMilliseconds: 16_000 }),
    ).toEqual({
      status: "connecting",
      failures: 0,
    });
  });

  it("goes idle from any state when nothing is watched", () => {
    const states: LiveConnectionState[] = [
      { status: "connecting", failures: 1 },
      { status: "open" },
      { status: "waitingToRetry", failures: 0, retryInMilliseconds: 500 },
      { status: "sessionEnded" },
    ];
    for (const state of states) {
      expect(transitionLiveConnection(state, { type: "unwanted" })).toEqual({ status: "idle" });
    }
  });

  it("rejects events that make no sense", () => {
    expect(() => run([{ type: "opened" }])).toThrow(IllegalStateTransitionError);
    expect(() => run([{ type: "wanted" }, { type: "opened" }, { type: "retryDue" }])).toThrow(
      IllegalStateTransitionError,
    );
  });
});
