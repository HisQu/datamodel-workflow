import { describe, expect, it } from "vitest";
import type { ThreadViewer } from "../../../api/threads/liveMessages";
import { readThreadViewer } from "../../../api/threads/threadDecoders";
import {
  actionDecision,
  actionOffer,
  footOffersFork,
  forkLead,
  lackedRunPermission,
  latestForkOffer,
} from "./viewerActions";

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
      {
        action: "request_hosting",
        target: null,
        refusal: "missing_permission",
        concern: "viewer",
        remedy: remedy("propose"),
        permission_source: "process_schema",
      },
      {
        action: "accept_hosting",
        target: null,
        refusal: "missing_permission",
        concern: "viewer",
        remedy: remedy("release"),
        permission_source: "action",
      },
      { action: "rename", target: null, refusal: "not_host", concern: "viewer", remedy: null, permission_source: null },
    ],
  });

  it("locks an action for what the Run's process schema needs, read from the overview as the live state sends it", () => {
    expect(actionDecision(read, "request_hosting").source).toBe("process_schema");
    expect(lackedRunPermission(actionDecision(read, "request_hosting"), "fictional-project")).toMatchObject({
      refusal: "missing_permission",
      remedy: { needs: "propose" },
    });
    // leaves the action's own right, and every other refusal, to the screen's own way.
    expect(lackedRunPermission(actionDecision(read, "accept_hosting"), "fictional-project")).toBeUndefined();
    expect(actionDecision(read, "rename").source).toBeNull();
    expect(lackedRunPermission(actionDecision(read, "rename"), "fictional-project")).toBeUndefined();
  });
});

describe("where a Run offers the fork at its latest entry (the orchestrator's walk 5 on 09cfe156d, fault B)", () => {
  // Spec: one leading Fork on a Run, and no invitation to a person offered none: on Bruno's saved Run with an agent, Konrad
  // saw three Forks, and Clara, offered none, read "Fork it to continue on your own."
  const savedNotHost = { action: "post_message", target: null, refusal: "saved_not_host", concern: "viewer" };
  const konrad = readThreadViewer({
    actions: [savedNotHost, { action: "fork_at_latest", target: null, refusal: null }],
  });

  it("leads to it from the header alone for a viewer who can't write, and keeps it at the foot as one more way", () => {
    expect(forkLead(konrad, true)).toBe("header");
    expect(forkLead(konrad, true, true)).toBe("header");
    expect(latestForkOffer(konrad, true)).toBe("leading");
    expect(footOffersFork(konrad, true)).toBe(true);
    // offers it nowhere to a viewer without the right to open a fork.
    expect(forkLead(konrad, false)).toBeNull();
    expect(latestForkOffer(konrad, false)).toBeNull();
    expect(footOffersFork(konrad, false)).toBe(false);
  });

  it("leads to it from the hosting line only once the host didn't hand over a Run the viewer can write", () => {
    const writer = readThreadViewer({
      actions: [
        { action: "post_message", target: null, refusal: null },
        { action: "fork_at_latest", target: null, refusal: null },
      ],
    });
    expect(forkLead(writer, true)).toBeNull();
    expect(forkLead(writer, true, true)).toBe("hostingLine");
    expect(latestForkOffer(writer, true)).toBe("secondary");
  });

  it("leaves the foot without it where module C refuses that fork for what the Run's process schema needs", () => {
    const remedy = { needs: "release", holders: ["Administrators"], deciders: [], can_request: false };
    const lacking = readThreadViewer({
      actions: [
        savedNotHost,
        {
          action: "fork_at_latest",
          target: null,
          refusal: "missing_permission",
          concern: "viewer",
          remedy,
          permission_source: "process_schema",
        },
      ],
    });
    expect(forkLead(lacking, true)).toBeNull();
    expect(latestForkOffer(lacking, true)).toBe("secondary");
    expect(footOffersFork(lacking, true)).toBe(false);
  });
});
