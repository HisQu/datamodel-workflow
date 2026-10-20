import path from "node:path";

import { describe, expect, it } from "vitest";

import { parseConfiguration } from "../../src/config/loadConfiguration.js";
import { adapterEnvironment, agentProfileDirectory } from "../../src/routes/acp/adapterLaunch.js";
import { agentBaseEnvironment } from "../../src/routes/acp/agentEnvironment.js";
import { required, temporaryDirectory } from "../support/fixtures.js";

/** A user's shell, fictional: what an agent needs, and what it must never see. */
const connector: NodeJS.ProcessEnv = {
  Path: "C:/Windows/system32",
  SystemRoot: "C:/Windows",
  HOME: "/home/fictional",
  LANG: "de_DE.UTF-8",
  https_proxy: "http://proxy.example.invalid:3128",
  CLAUDE_CODE_GIT_BASH_PATH: "C:/Program Files/Git/bin/bash.exe",
  CODEX_HOME: "/home/fictional/.codex",
  OPENAI_API_KEY: "sk-fictional-0000",
  ANTHROPIC_API_KEY: "sk-ant-fictional",
  CLAUDE_CODE_OAUTH_TOKEN: "fictional-oauth-token",
  GITHUB_TOKEN: "ghp_fictional",
  AWS_SECRET_ACCESS_KEY: "fictional",
  SSH_AUTH_SOCK: "/tmp/agent.sock",
  NODE_OPTIONS: "--require /tmp/hook.js",
};

describe("the environment an agent gets (security review M-6)", () => {
  it("passes the operating system, home, locale and proxies, without regard to case, and no key, token or SSH agent", () => {
    const environment = agentBaseEnvironment("@agentclientprotocol/claude-agent-acp", "CLAUDE_CONFIG_DIR", connector);
    expect(environment).toEqual({
      Path: "C:/Windows/system32",
      SystemRoot: "C:/Windows",
      HOME: "/home/fictional",
      LANG: "de_DE.UTF-8",
      https_proxy: "http://proxy.example.invalid:3128",
      CLAUDE_CODE_GIT_BASH_PATH: "C:/Program Files/Git/bin/bash.exe",
    });
  });

  it("passes each adapter only its own variables", () => {
    expect(agentBaseEnvironment("@agentclientprotocol/codex-acp", "CODEX_HOME", connector)).toMatchObject({ CODEX_HOME: "/home/fictional/.codex" });
    expect(agentBaseEnvironment("@agentclientprotocol/codex-acp", "CODEX_HOME", connector)["CLAUDE_CODE_GIT_BASH_PATH"]).toBeUndefined();
    expect(agentBaseEnvironment(undefined, undefined, connector)["CODEX_HOME"]).toBeUndefined();
  });

  it("points a dedicated profile at the connector's data folder, and keeps the allow-list for the user's profile", () => {
    const configuration = parseConfiguration(
      `[agents.codex]\nadapter = "@agentclientprotocol/codex-acp"\nprofile = "dedicated"\n\n[agents.codex-user]\nadapter = "@agentclientprotocol/codex-acp"\nprofile = "user"\n`,
      "test.toml",
    );
    const dataDirectory = temporaryDirectory("agent-environment");
    const dedicated = adapterEnvironment("codex", required(configuration.agents["codex"]), dataDirectory, connector);
    expect(dedicated["CODEX_HOME"]).toBe(agentProfileDirectory(dataDirectory, "codex"));
    expect(path.isAbsolute(dedicated["CODEX_HOME"] ?? "")).toBe(true);
    const user = adapterEnvironment("codex-user", required(configuration.agents["codex-user"]), dataDirectory, connector);
    expect(user["CODEX_HOME"]).toBe("/home/fictional/.codex");
    for (const environment of [dedicated, user]) expect(Object.keys(environment).filter((name) => /KEY|TOKEN|SECRET|SSH_AUTH|NODE_OPTIONS/.test(name))).toEqual([]);
  });
});
