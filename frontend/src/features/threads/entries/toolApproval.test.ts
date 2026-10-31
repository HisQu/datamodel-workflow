import { describe, expect, it } from "vitest";
import type { PendingToolApproval } from "../../../api/threads/liveMessages";
import { outcomeTextKey, toolApprovalOf, vouchOf } from "./toolApproval";

const TOOL = { reference: "01a15806-d722-75c5-a78e-28c1322e487b@7099b7a0df9a8e294f77fe395cda63ef20cc8585", name: "expand_abbreviations" };

describe("toolApprovalOf", () => {
  // Spec: WA-3 (27 Oct demo): the hint names no file of the developer's own connector; the Thread's host may run any connector.
  it("names the tool version and the commands for a consent refusal", () => {
    expect(toolApprovalOf("tool_consent_required", TOOL, "http://127.0.0.1:5173", "prepare")).toEqual({
      toolName: "expand_abbreviations",
      stepKey: "prepare",
      toolReference: TOOL.reference,
      connectorCommand: "dmw-connector tools approve --server http://127.0.0.1:5173",
      answerable: null,
    });
  });

  it("leaves other failures to the error notice", () => {
    expect(toolApprovalOf("item_tools_denied", TOOL, "http://127.0.0.1:5173", "prepare")).toBeNull();
    expect(toolApprovalOf("tool_failed", TOOL, "http://127.0.0.1:5173", "prepare")).toBeNull();
  });
});

describe("answering in the Thread (connector.md TA-6)", () => {
  const tool = { author: "Ada", reviewers: ["Ada", "Ben"] } as unknown as PendingToolApproval["tool"];

  it("names who vouches as the PC's page does: reviewers other than the author", () => {
    expect(vouchOf(tool)).toEqual({ kind: "reviewed", author: "Ada", reviewers: ["Ben"] });
    expect(vouchOf({ ...tool, reviewers: ["Ada"] })).toEqual({ kind: "authorOnly", author: "Ada" });
    expect(vouchOf({ ...tool, author: null, reviewers: [] })).toEqual({ kind: "unknown" });
  });

  it("words the connector's answer, a recorded one by what was answered", () => {
    expect(outcomeTextKey("recorded", "approved")).toBe("approved");
    expect(outcomeTextKey("recorded", "denied")).toBe("declined");
    expect(outcomeTextKey("not_pending", "approved")).toBe("notPending");
    expect(outcomeTextKey("update_needed", "denied")).toBe("updateNeeded");
  });
});
