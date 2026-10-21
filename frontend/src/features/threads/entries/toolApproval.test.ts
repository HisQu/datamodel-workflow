import { describe, expect, it } from "vitest";
import { toolApprovalOf } from "./toolApproval";

const TOOL = { reference: "01a15806-d722-75c5-a78e-28c1322e487b@7099b7a0df9a8e294f77fe395cda63ef20cc8585", name: "expand_abbreviations" };

describe("toolApprovalOf", () => {
  it("names the tool version and the commands for a consent refusal", () => {
    expect(toolApprovalOf("tool_consent_required", TOOL, "http://127.0.0.1:5173")).toEqual({
      toolName: "expand_abbreviations",
      toolReference: TOOL.reference,
      shortVersion: "7099b7a",
      approveCommand: "just connector-approve-tool",
      connectorCommand: "node connector/dist/cli/main.js tools approve --server http://127.0.0.1:5173 --config .local/dmw/connector.toml",
    });
  });

  it("leaves other failures to the error notice", () => {
    expect(toolApprovalOf("item_tools_denied", TOOL, "http://127.0.0.1:5173")).toBeNull();
    expect(toolApprovalOf("tool_failed", TOOL, "http://127.0.0.1:5173")).toBeNull();
  });
});
