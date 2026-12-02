import { describe, expect, it } from "vitest";

import { defaultPermissionProfile } from "../../src/config/builtInProfiles.js";
import { codexSessionConfig } from "../../src/routes/acp/codexSessionConfig.js";

describe("Codex's own tools under a permission profile (RG campaign finding)", () => {
  // Spec: agent-profiles.md AP-4; live checks of 7 Nov (Codex 0.160.1 in codex-acp 2.2.2): with only
  // `memories.generate_memories = false` Codex still ran its memory consolidation (dmw-c1p9-livecheck-b77fa6d2-1); with
  // `features.memories = false` too it still put the memory summary into the turn and pointed the model at its memories
  // folder (dmw-c1p9-codexmem-fix-e049a141-1). So the feature is off and the memories table says neither use nor generate.
  it("switches off commands, code, web search, apps, computer and browser use, sub-agents and memories for DMW's tools only", () => {
    expect(codexSessionConfig(defaultPermissionProfile)).toEqual({
      features: {
        apps: false,
        plugins: false,
        computer_use: false,
        browser_use: false,
        in_app_browser: false,
        multi_agent: false,
        multi_agent_v2: false,
        goals: false,
        image_generation: false,
        memories: false,
        shell_tool: false,
        unified_exec: false,
        code_mode_host: false,
      },
      agents: { enabled: false },
      memories: { generate_memories: false, use_memories: false },
      web_search: "disabled",
    });
  });

  it("leaves commands and web search to Codex's sandbox where the profile allows them, never the tools DMW does not govern", () => {
    const config = codexSessionConfig({ ...defaultPermissionProfile, execute: "allow", fetch: "allow" });
    expect(config.features["shell_tool"]).toBeUndefined();
    expect(config.web_search).toBeUndefined();
    expect(config.features["computer_use"]).toBe(false);
    expect(config.features["multi_agent"]).toBe(false);
    expect(config.features["multi_agent_v2"]).toBe(false);
    expect(config.agents).toEqual({ enabled: false });
  });
});
