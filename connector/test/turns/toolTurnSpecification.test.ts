import path from "node:path";

import { describe, expect, it } from "vitest";

import { ConfigurationError } from "../../src/config/loadConfiguration.js";
import { toolRunSpecificationOf } from "../../src/turns/toolTurnSpecification.js";
import { testConfiguration } from "../support/fixtures.js";
import { toolTurnStartMessage } from "../support/toolTurnFixtures.js";

const fictionalWorkspace = path.resolve("fictional-notes").replaceAll("\\", "/");

function profileToml(itemToolsWorkspace: string, workspace = "notes"): string {
  return `
[workspaces.notes]
path = "${fictionalWorkspace}"

[permission_profiles.notes-tools]
workspace = "${workspace}"
read = "deny"
write = "deny"
execute = "deny"
fetch = "deny"
item_tools_workspace = "${itemToolsWorkspace}"
`;
}

describe("the tool run of a tool turn (Q-81)", () => {
  it("runs reviewed tools by default, in their own folder only", () => {
    const configuration = testConfiguration();
    expect(configuration.permission_profiles["dmw_tools_only"]).toMatchObject({ item_tools: "allow", item_tools_workspace: "none" });
    const specification = toolRunSpecificationOf(toolTurnStartMessage().payload, configuration);
    expect(specification.workspace).toBeNull();
    expect(specification.limits).toMatchObject({ timeoutMilliseconds: 30_000, memoryMegabytes: 64, maximumOutputBytes: 1024 * 1024 });
    expect(specification.limits.maximumResultBytes).toBeLessThan(configuration.limits.maximum_frame_bytes);
  });

  it("grants the profile's workspace only as far as the PC owner opted in", () => {
    for (const access of ["read", "read_write"] as const) {
      const configuration = testConfiguration(profileToml(access));
      const specification = toolRunSpecificationOf(toolTurnStartMessage({ permissionProfile: "notes-tools" }).payload, configuration);
      expect(specification.workspace).toEqual({ path: path.resolve(fictionalWorkspace), access });
    }
    const optedOut = testConfiguration(profileToml("none"));
    expect(toolRunSpecificationOf(toolTurnStartMessage({ permissionProfile: "notes-tools" }).payload, optedOut).workspace).toBeNull();
  });

  it("refuses workspace access for a profile without a workspace", () => {
    expect(() => testConfiguration(profileToml("read", ""))).toThrow(ConfigurationError);
  });
});
