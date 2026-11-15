import os from "node:os";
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

  // Spec: #207's last box, slice 9 of the connector-setup draft (built provisionally, awaiting acceptance): a tool
  // gets as many threads as its step has cores, its share of this PC's cores among the tool runs it allows at once.
  it("gives each tool run its share of this PC's cores as its thread count", () => {
    const cores = os.availableParallelism();
    const threadsWith = (runs: number) => toolRunSpecificationOf(toolTurnStartMessage().payload, testConfiguration(`maximum_concurrent_tool_runs = ${String(runs)}`)).limits.threads;
    expect(threadsWith(1)).toBe(cores);
    // Two runs side by side share the cores: together never more than there are, and at most one left idle.
    expect(threadsWith(2) * 2).toBeLessThanOrEqual(Math.max(2, cores));
    expect(threadsWith(2) * 2).toBeGreaterThanOrEqual(Math.max(2, cores - 1));
    expect(threadsWith(cores * 4)).toBe(1);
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

  it("reads a workspace file input from the opted-in workspace, not as an inline value", () => {
    const configuration = testConfiguration(profileToml("read"));
    const specification = toolRunSpecificationOf(toolTurnStartMessage({ permissionProfile: "notes-tools", workspaceFile: "reports/fabelwerk.pdf" }).payload, configuration);
    expect(specification.workspaceFiles).toEqual({ report: "reports/fabelwerk.pdf" });
    expect(specification.workspaceRoot).toBe(path.resolve(fictionalWorkspace));
    expect(specification.fileSets).toEqual({});
    expect(specification.maximumWorkspaceFileBytes).toBe(configuration.limits.maximum_workspace_input_megabytes * 1024 * 1024);
  });

  it("plans the upload of an output declared with one", () => {
    const specification = toolRunSpecificationOf(toolTurnStartMessage({ uploadedOutput: true }).payload, testConfiguration());
    expect(specification.uploads).toEqual({ expanded: { field: "documents", maximumBytes: 2048 } });
    expect(toolRunSpecificationOf(toolTurnStartMessage().payload, testConfiguration()).uploads).toEqual({});
  });

  it("refuses workspace access for a profile without a workspace", () => {
    expect(() => testConfiguration(profileToml("read", ""))).toThrow(ConfigurationError);
  });
});
