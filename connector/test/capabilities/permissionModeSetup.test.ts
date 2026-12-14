import type { SessionConfigOption } from "@agentclientprotocol/sdk";
import { describe, expect, it, vi } from "vitest";

import type * as PermissionModes from "../../src/routes/acp/permissionModes.js";
import { listed, reporterFor } from "../support/reporterFixtures.js";

// The fake agent runs by a command, whose modes DMW can't tell apart; here its modes have kinds, as a carried adapter's do.
vi.mock("../../src/routes/acp/permissionModes.js", async (original) => ({
  ...(await original<typeof PermissionModes>()),
  permissionModesOf: () => ({ standard: "fake-manual", auto_review: "fake-auto", full_access: "fake-full-access" }),
}));

function offering(...values: string[]): SessionConfigOption[] {
  return [{ id: "mode", name: "Mode", category: "mode", type: "select", currentValue: "fake-auto", options: values.map((value) => ({ value, name: value })) }];
}

describe("the permission modes the PC reports for its agent (TA-3)", () => {
  // Spec: Sol round 1, F4: the fake agent runs with the user's own profile, so the probe sees its modes in the user's
  // setup. A DMW-only session reads DMW's folder, which may offer others: it changes nothing the report says.
  it("reports the modes a session in the agent's own setup offered, never a DMW-only session's", async () => {
    const { reporter } = reporterFor("", listed, {});
    await reporter.discoverAgents();
    const kinds = () => reporter.buildReport("0192f0d0-0000-7000-8000-000000000011").agents[0]?.permission_modes?.map((mode) => mode.kind);
    reporter.observeSession("fake", offering("fake-manual", "fake-auto"), "extend");
    expect(kinds()).toEqual(["standard", "auto_review"]);
    reporter.observeSession("fake", offering("fake-manual", "fake-auto", "fake-full-access"), "dmw_only");
    expect(kinds()).toEqual(["standard", "auto_review"]);
  });
});
