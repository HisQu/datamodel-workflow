import type { TFunction } from "i18next";
import { describe, expect, it } from "vitest";
import type { StepDisplayState } from "../../../api/threads/liveMessages";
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
