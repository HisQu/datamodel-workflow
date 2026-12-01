import { describe, expect, it } from "vitest";

import { defaultPermissionProfile } from "../../src/config/builtInProfiles.js";
import { claudeAdapter, codexAdapter } from "../../src/config/agentCatalogue.js";
import type { AgentConfiguration } from "../../src/config/generated/connectorConfiguration.js";
import { commandsAllowed, commandsSandboxed } from "../../src/routes/acp/commandSandbox.js";

// Spec: threads.md T-3c (built provisionally, awaiting acceptance). The built-in profile runs programs only
// sandboxed: where the harness's own OS sandbox confines them to the box. Claude Code and Codex do on Linux and
// macOS; on Windows neither counts unless the PC owner says so in the agent's command_sandbox.
describe("programs in the Run's box", () => {
  const agent = (adapter: string, extra: Partial<AgentConfiguration> = {}): AgentConfiguration => ({ adapter, profile: "dmw", capability_overrides: [], ...extra }) as AgentConfiguration;

  it("counts Claude Code's and Codex's sandboxes on Linux and macOS only, unless the agent's setting says otherwise", () => {
    for (const adapter of [claudeAdapter, codexAdapter]) {
      expect(commandsSandboxed(agent(adapter), "linux")).toBe(true);
      expect(commandsSandboxed(agent(adapter), "darwin")).toBe(true);
      expect(commandsSandboxed(agent(adapter), "win32")).toBe(false);
    }
    expect(commandsSandboxed(agent(codexAdapter, { command_sandbox: "harness" }), "win32")).toBe(true);
    expect(commandsSandboxed(agent(claudeAdapter, { command_sandbox: "none" }), "linux")).toBe(false);
    expect(commandsSandboxed(agent("fictional-adapter"), "linux")).toBe(false);
  });

  it("lets the built-in profile run programs only where they are sandboxed", () => {
    expect(defaultPermissionProfile.execute).toBe("sandboxed");
    expect(commandsAllowed(defaultPermissionProfile, true)).toBe(true);
    expect(commandsAllowed(defaultPermissionProfile, false)).toBe(false);
    expect(commandsAllowed({ ...defaultPermissionProfile, execute: "allow" }, false)).toBe(true);
    expect(commandsAllowed({ ...defaultPermissionProfile, execute: "deny" }, true)).toBe(false);
  });
});
