import { describe, expect, it } from "vitest";
import { toolApprovalOf } from "./toolApproval";

const TOOL = { reference: "01a15806-d722-75c5-a78e-28c1322e487b@7099b7a0df9a8e294f77fe395cda63ef20cc8585", name: "expand_abbreviations" };

describe("toolApprovalOf", () => {
  // Spec: WA-3 (27 Oct demo): the hint names no file of the developer's own connector; the Thread's host may run any connector.
  it("names the tool version and the commands for a consent refusal", () => {
    expect(toolApprovalOf("tool_consent_required", TOOL, "http://127.0.0.1:5173")).toEqual({
      toolName: "expand_abbreviations",
      toolReference: TOOL.reference,
      connectorCommand: "dmw-connector tools approve --server http://127.0.0.1:5173",
      approveCommand: "just connector-approve-tool",
    });
  });

  it("leaves other failures to the error notice", () => {
    expect(toolApprovalOf("item_tools_denied", TOOL, "http://127.0.0.1:5173")).toBeNull();
    expect(toolApprovalOf("tool_failed", TOOL, "http://127.0.0.1:5173")).toBeNull();
  });
});
