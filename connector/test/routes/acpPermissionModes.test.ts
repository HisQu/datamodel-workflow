import { afterEach, describe, expect, it, vi } from "vitest";

import type * as PermissionModes from "../../src/routes/acp/permissionModes.js";
import { closeAcpRoutes, setUp } from "./acpRouteHarness.js";

// The fake agent runs by a command, whose modes DMW can't tell apart; here its modes have kinds, as a carried adapter's do.
vi.mock("../../src/routes/acp/permissionModes.js", async (original) => ({
  ...(await original<typeof PermissionModes>()),
  permissionModesOf: () => ({ standard: "fake-manual", auto_review: "fake-full-access", full_access: "fake-full-access" }),
}));

afterEach(closeAcpRoutes);

describe("a turn in the Run's permission mode (connector.md TA-3)", () => {
  // Spec: Johannes, 2 Dec 17:22, "run picks that ceiling": the turn runs in the agent's mode of the Run's kind.
  it("selects the agent's mode of the kind the Run chose before any prompt", async () => {
    const test = setUp("permission_modes", { permission_mode: "auto_review" });
    await test.run();
    expect(test.result.build()).toMatchObject({ outcome: "completed" });
    expect(test.readRecord().setConfigOption).toMatchObject({ configId: "mode", value: "fake-full-access" });
  });

  // Spec: security review M-8 and Sol round 1, F2: an agent that takes the request but states another mode runs no turn.
  it("fails before any prompt when the agent stays in another mode than the one selected", async () => {
    const test = setUp("permission_mode_fallback", { permission_mode: "auto_review" });
    await test.run();
    expect(test.result.build()).toMatchObject({ outcome: "failed", provider_contact: "none", problem: { code: "agent_unavailable" } });
    expect(test.result.build().problem?.details).toEqual({ reason: "permission_mode_unavailable", agent_id: "fake", permission_mode: "auto_review" });
    expect(test.readRecord().prompt).toBeUndefined();
  });
});
