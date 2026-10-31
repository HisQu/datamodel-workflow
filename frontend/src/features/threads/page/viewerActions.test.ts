import { describe, expect, it } from "vitest";
import type { ThreadViewer } from "../../../api/threads/liveMessages";
import { actionOffer } from "./viewerActions";

const viewer: ThreadViewer = {
  actions: [
    { action: "run_to", target: "plan", refusal: null },
    { action: "run_to", target: "slice", refusal: "not_host" },
    { action: "run_to", target: "annotate", refusal: "step_already_ran" },
  ],
};

describe("what the screen offers from module C's decisions (W-22 slice 2)", () => {
  // Spec: the brief's slice 2, "An action that isn't allowed says why and where it can be done" (IM-RULES P-B).
  it("offers an allowed action, and keeps one refused for who the viewer is in view with its reason", () => {
    expect(actionOffer(viewer, "run_to", "plan")).toEqual({ refusal: null });
    expect(actionOffer(viewer, "run_to", "slice")).toEqual({ refusal: "not_host" });
  });

  it("leaves out one refused for where the Run is now, and one the viewer section doesn't list", () => {
    expect(actionOffer(viewer, "run_to", "annotate")).toBeNull();
    expect(actionOffer(viewer, "skip_step", "plan")).toBeNull();
  });
});
