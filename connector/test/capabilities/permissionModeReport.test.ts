import { describe, expect, it } from "vitest";

import { reportedPermissionModes } from "../../src/capabilities/agentModelReport.js";
import { claudeAdapter, codexAdapter } from "../../src/config/agentCatalogue.js";

// The modes as the pinned adapters offer them (claude-agent-acp 0.93 session-mode.js, codex-acp 2.2.2 AgentMode).
const claudeModes = [
  { value: "default", name: "Manual", description: "Always ask before making changes" },
  { value: "acceptEdits", name: "Accept edits", description: "Automatically accept all file edits" },
  { value: "plan", name: "Plan", description: "Create a plan before making changes" },
  { value: "auto", name: "Auto", description: "Claude handles permission decisions" },
];
const bypass = { value: "bypassPermissions", name: "Bypass permissions", description: "Accepts all permissions" };

describe("the permission modes a Run may choose for an agent (TA-3)", () => {
  // Spec: Johannes, 2 Dec 17:22, "the DMW controls how much the user can do on the PC ... we can'T restrictit artificially":
  // the ceiling is what the agent offers on this PC, in its own words, and nothing DMW adds.
  it("reports each kind the agent offers, in the agent's own words, and none it withholds", () => {
    expect(reportedPermissionModes({ adapter: claudeAdapter }, [...claudeModes, bypass])).toEqual([
      { kind: "standard", display_name: "Manual", description: "Always ask before making changes" },
      { kind: "auto_review", display_name: "Auto", description: "Claude handles permission decisions" },
      { kind: "full_access", display_name: "Bypass permissions", description: "Accepts all permissions" },
    ]);
    // The user's own settings switch Bypass off (`disableBypassPermissionsMode`): Full access is then not offered here.
    expect(reportedPermissionModes({ adapter: claudeAdapter }, claudeModes).map((mode) => mode.kind)).toEqual(["standard", "auto_review"]);
    expect(reportedPermissionModes({ adapter: codexAdapter }, [{ value: "agent", name: "Auto review", description: null }])).toEqual([
      { kind: "auto_review", display_name: "Auto review", description: null },
    ]);
  });

  it("reports none before a session showed them", () => {
    expect(reportedPermissionModes({ adapter: claudeAdapter }, [])).toEqual([]);
    expect(reportedPermissionModes(undefined, claudeModes)).toEqual([]);
  });

  // Spec: Sol round 1, F5: an agent whose modes DMW can't tell apart runs in its own mode, a Run's Auto, and nothing
  // else; an empty list would leave all three open to a choice every turn then refuses.
  it("reports Auto alone, without a name of its own, for an agent DMW carries no adapter for", () => {
    expect(reportedPermissionModes({ command: ["my-acp"] }, claudeModes)).toEqual([{ kind: "auto_review", display_name: null, description: null }]);
  });
});
