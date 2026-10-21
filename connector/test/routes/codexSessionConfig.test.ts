import { describe, expect, it } from "vitest";

import { defaultPermissionProfile } from "../../src/config/builtInProfiles.js";
import { codexSessionConfig } from "../../src/routes/acp/codexSessionConfig.js";

describe("Codex's own tools under a permission profile (RG campaign finding)", () => {
  it("switches off commands, code, web search, apps, computer and browser use and sub-agents for DMW's tools only", () => {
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
        shell_tool: false,
        unified_exec: false,
        code_mode_host: false,
      },
      memories: { generate_memories: false },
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
