import { describe, expect, it } from "vitest";

import { defaultPermissionProfile } from "../../src/config/builtInProfiles.js";
import { codexSessionConfig } from "../../src/routes/acp/codexSessionConfig.js";

describe("Codex's own tools under a permission profile (RG campaign finding)", () => {
  // Spec: agent-profiles.md AP-4; live check dmw-c1p9-livecheck-b77fa6d2-1 (7 Nov): with `memories.generate_memories = false`
  // Codex 0.160.1 still ran its memory consolidation and wrote to ~/.codex/memories, so its memories feature is off.
  it("switches off commands, code, web search, apps, computer and browser use, sub-agents and memories for DMW's tools only", () => {
    expect(codexSessionConfig(defaultPermissionProfile)).toEqual({
      features: {
        apps: false,
        plugins: false,
        computer_use: false,
        browser_use: false,
        in_app_browser: false,
        multi_agent: false,
        goals: false,
        image_generation: false,
        memories: false,
        shell_tool: false,
        unified_exec: false,
        code_mode_host: false,
      },
      web_search: "disabled",
    });
  });

  it("leaves commands and web search to Codex's sandbox where the profile allows them, never the tools DMW does not govern", () => {
    const config = codexSessionConfig({ ...defaultPermissionProfile, execute: "allow", fetch: "allow" });
    expect(config.features["shell_tool"]).toBeUndefined();
    expect(config.web_search).toBeUndefined();
    expect(config.features["computer_use"]).toBe(false);
    expect(config.features["multi_agent"]).toBe(false);
  });
});
