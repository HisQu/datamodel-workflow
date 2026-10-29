import type { TFunction } from "i18next";
import { describe, expect, it } from "vitest";
import { STEP_PROGRESS_STATES } from "../../../api/threads/threadDecoders";
import { LABELLED_STEP_STATES } from "../page/currentStep/stepFocus";
import { currentStepStateText, stepProgressText } from "./stepStateWords";

const t = ((key: string) => key) as TFunction;

describe("one map of step-state words (W-05, DR-C-03)", () => {
  it("names a state the graph and the current step share with the same word", () => {
    expect(stepProgressText("in_progress", t)).toBe(currentStepStateText("running", t));
    expect(stepProgressText("failed", t)).toBe(currentStepStateText("failed", t));
  });

  it("says Upcoming and Ready, never Due (F33)", () => {
    expect(stepProgressText("not_due", t)).toBe("threads.stepStates.upcoming");
    expect(stepProgressText("due", t)).toBe("threads.stepStates.ready");
    expect(currentStepStateText("waitingForYou", t)).toBe("threads.stepStates.input");
    const words = [...STEP_PROGRESS_STATES.map((state) => stepProgressText(state, t)), ...LABELLED_STEP_STATES.map((state) => currentStepStateText(state, t))];
    expect(words.every((word) => word.startsWith("threads.stepStates.") && !word.includes("due"))).toBe(true);
  });
});
