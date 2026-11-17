import { describe, expect, it } from "vitest";
import type { ThreadViewer } from "../../../api/threads/liveMessages";
import { readThreadViewer } from "../../../api/threads/threadDecoders";
import { actionDecision, actionOffer, lackedRunPermission } from "./viewerActions";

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

describe("whose need a permission the viewer lacks is (Sol's round on 2912df2bd, P2 3)", () => {
  // Spec: the server says where a refusal comes from, the web never infers it from the grant's name: an action shows
  // locked with module A's remedy where the viewer lacks what the Run's process schema needs, whatever grant that is,
  // and not where they lack the action's own right, whatever that is named.
  const remedy = (needs: string) => ({ needs, holders: ["Administrators"], deciders: [], can_request: false });
  const read = readThreadViewer({
    actions: [
      { action: "request_hosting", target: null, refusal: "missing_permission", concern: "viewer", remedy: remedy("propose"), permission_source: "process_schema" },
      { action: "accept_hosting", target: null, refusal: "missing_permission", concern: "viewer", remedy: remedy("release"), permission_source: "action" },
      { action: "rename", target: null, refusal: "not_host", concern: "viewer", remedy: null, permission_source: null },
    ],
  });

  it("locks an action for what the Run's process schema needs, read from the overview as the live state sends it", () => {
    expect(actionDecision(read, "request_hosting").source).toBe("process_schema");
    expect(lackedRunPermission(actionDecision(read, "request_hosting"), "fictional-project")).toMatchObject({ refusal: "missing_permission", remedy: { needs: "propose" } });
  });

  it("leaves the action's own right, and every other refusal, to the screen's own way", () => {
    expect(lackedRunPermission(actionDecision(read, "accept_hosting"), "fictional-project")).toBeUndefined();
    expect(actionDecision(read, "rename").source).toBeNull();
    expect(lackedRunPermission(actionDecision(read, "rename"), "fictional-project")).toBeUndefined();
  });
});
