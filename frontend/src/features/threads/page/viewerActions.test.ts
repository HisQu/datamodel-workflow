import { describe, expect, it } from "vitest";
import type { ThreadViewer } from "../../../api/threads/liveMessages";
import { actionOffer } from "./viewerActions";

const viewer: ThreadViewer = {
  actions: [
    { action: "run_to", target: "plan", refusal: null },
    { action: "run_to", target: "slice", refusal: "not_host", concern: "viewer" },
    { action: "run_to", target: "annotate", refusal: "step_already_ran", concern: "state" },
  ],
};

describe("what the screen offers from module C's decisions (W-22 slices 2 and 4)", () => {
  // Spec: the brief's slice 2, "An action that isn't allowed says why and where it can be done" (IM-RULES P-B).
  it("offers an allowed action, and keeps one refused for who the viewer is in view with its reason", () => {
    expect(actionOffer(viewer, "run_to", "plan")).toEqual({ refusal: null });
    expect(actionOffer(viewer, "run_to", "slice")).toEqual({ refusal: "not_host" });
  });

  // Module C says what a refusal is about (slice 4); the web doesn't sort reasons itself.
  it("leaves out one refused for where the Run is now, and one the viewer section doesn't list", () => {
    expect(actionOffer(viewer, "run_to", "annotate")).toBeNull();
    expect(actionOffer(viewer, "skip_step", "plan")).toBeNull();
  });
});
