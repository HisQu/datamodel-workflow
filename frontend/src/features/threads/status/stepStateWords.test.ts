import type { TFunction } from "i18next";
import { describe, expect, it } from "vitest";
import type { StepDisplayState } from "../../../api/threads/liveMessages";
import { STEP_STATE_TONE } from "./stepStateTone";
import { stepStateText } from "./stepStateWords";

const t = ((key: string) => key) as TFunction;

const DISPLAY_STATES: readonly StepDisplayState[] = [
  "upcoming",
  "ready",
  "needs_input",
  "input",
  "approval",
  "slot",
  "queued",
  "running",
  "done",
  "checks_failed",
  "failed",
  "skipped",
];

describe("one map of step-state words (W-05, DR-C-03, W-22 P7)", () => {
  it("says what module C shows: a person's wait reads Input, never Running (X06)", () => {
    expect(stepStateText("input", t)).toBe("threads.stepStates.input");
    expect(stepStateText("needs_input", t)).toBe("threads.stepStates.input");
    expect(stepStateText("approval", t)).toBe("threads.stepStates.waitingForApproval");
    // A turn waiting for a free slot reads Waiting, as the Run's own status does.
    expect(stepStateText("slot", t)).toBe("threads.stepStates.waiting");
  });

  // T-10: a person scanning the steps sees that a step ran and its checks failed, in the tone of a failure.
  it("tells a step whose checks failed from one that is done", () => {
    expect(stepStateText("checks_failed", t)).toBe("threads.stepStates.checksFailed");
    expect(STEP_STATE_TONE.checks_failed).toBe(STEP_STATE_TONE.failed);
    expect(STEP_STATE_TONE.checks_failed).not.toBe(STEP_STATE_TONE.done);
  });

  it("says Upcoming and Ready, never Due (F33)", () => {
    expect(stepStateText("upcoming", t)).toBe("threads.stepStates.upcoming");
    expect(stepStateText("ready", t)).toBe("threads.stepStates.ready");
    expect(
      DISPLAY_STATES.map((state) => stepStateText(state, t)).every(
        (word) => word.startsWith("threads.stepStates.") && !word.includes("due"),
      ),
    ).toBe(true);
  });
});
