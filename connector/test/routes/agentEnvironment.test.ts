import path from "node:path";

import { describe, expect, it } from "vitest";

import { parseConfiguration } from "../../src/config/loadConfiguration.js";
import { adapterEnvironment, agentConfigurationFolder, agentProfileDirectory } from "../../src/routes/acp/adapterLaunch.js";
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

const agents = parseConfiguration(
  `[agents.claude]
adapter = "@agentclientprotocol/claude-agent-acp"
profile = "user"
use_personal_memory = true

[agents.codex]
adapter = "@agentclientprotocol/codex-acp"
profile = "user"

[agents.other]
command = ["example"]
profile = "user"
`,
  "test.toml",
).agents;
const userEnvironment = (agentId: string): NodeJS.ProcessEnv => adapterEnvironment(agentId, required(agents[agentId]), "unused", "extend", connector);

describe("the environment an agent gets (security review M-6)", () => {
  it("passes the operating system, home, locale and proxies, without regard to case, and no key, token or SSH agent", () => {
    const { CLAUDE_CODE_EXECUTABLE: program, ...environment } = userEnvironment("claude");
    // The bundled program by default (Johannes, 27 Oct); from source, the installed package's.
    expect(program).toContain("claude-agent-sdk-");
    expect(environment).toEqual({
      Path: "C:/Windows/system32",
      SystemRoot: "C:/Windows",
      HOME: "/home/fictional",
      LANG: "de_DE.UTF-8",
      https_proxy: "http://proxy.example.invalid:3128",
      CLAUDE_CODE_GIT_BASH_PATH: "C:/Program Files/Git/bin/bash.exe",
      // A carried adapter is the connector started again: it keeps the connector's data folder.
      DMW_CONNECTOR_DATA_DIRECTORY: "unused",
      // agent-profiles.md AP-4 (C1-P9): Claude Code starts with auto memory off wherever it starts, this
      // opted-in agent too; only the session opener lets it in, for a turn whose claudeMemoryUse is "on".
      CLAUDE_CODE_DISABLE_AUTO_MEMORY: "1",
    });
  });

  it("passes each adapter only its own variables", () => {
    expect(userEnvironment("codex")).toMatchObject({ CODEX_HOME: "/home/fictional/.codex" });
    expect(userEnvironment("codex")["CLAUDE_CODE_GIT_BASH_PATH"]).toBeUndefined();
    expect(userEnvironment("other")["CODEX_HOME"]).toBeUndefined();
  });

  it("points a dedicated profile at the connector's data folder, and keeps the allow-list for the user's profile", () => {
    const configuration = parseConfiguration(
      `[agents.codex]\nadapter = "@agentclientprotocol/codex-acp"\nprofile = "dedicated"\n\n[agents.codex-user]\nadapter = "@agentclientprotocol/codex-acp"\nprofile = "user"\n`,
      "test.toml",
    );
    const dataDirectory = temporaryDirectory("agent-environment");
    const dedicated = adapterEnvironment("codex", required(configuration.agents["codex"]), dataDirectory, "extend", connector);
    expect(dedicated["CODEX_HOME"]).toBe(agentProfileDirectory(dataDirectory, "codex"));
    expect(path.isAbsolute(dedicated["CODEX_HOME"] ?? "")).toBe(true);
    const user = adapterEnvironment("codex-user", required(configuration.agents["codex-user"]), dataDirectory, "extend", connector);
    expect(user["CODEX_HOME"]).toBe("/home/fictional/.codex");
    for (const environment of [dedicated, user]) expect(Object.keys(environment).filter((name) => /KEY|TOKEN|SECRET|SSH_AUTH|NODE_OPTIONS/.test(name))).toEqual([]);
  });
});


describe("per-agent environment configuration", () => {
  it("copies opted-in names only, omits missing values, and lets explicit values win across case aliases", () => {
    const configuration = parseConfiguration(`
[agents.claude]
adapter = "@agentclientprotocol/claude-agent-acp"
profile = "user"
env_passthrough = ["AWS_REGION", "MISSING", "CLAUDE_CONFIG_DIR"]
env = { CLAUDE_CONFIG_DIR = "/fictional/selected" }
[agents.other]
command = ["example"]
profile = "user"
`, "test.toml");
    const parent = { ...connector, AWS_REGION: "eu", claude_config_dir: "/fictional/parent", UNRELATED: "hidden" };
    const environment = adapterEnvironment("claude", required(configuration.agents["claude"]), "unused", "extend", parent);
    expect(environment["AWS_REGION"]).toBe("eu");
    expect(environment["CLAUDE_CONFIG_DIR"]).toBe("/fictional/selected");
    expect(environment["claude_config_dir"]).toBeUndefined();
    for (const name of ["MISSING", "UNRELATED", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GITHUB_TOKEN", "SSH_AUTH_SOCK", "NODE_OPTIONS"]) expect(environment[name]).toBeUndefined();
    expect(adapterEnvironment("other", required(configuration.agents["other"]), "unused", "extend", parent)["AWS_REGION"]).toBeUndefined();
  });

  it("keeps dedicated profiles isolated even when env config selects another folder", () => {
    const configuration = parseConfiguration(`[agents.claude]
adapter = "@agentclientprotocol/claude-agent-acp"
profile = "dedicated"
env = { claude_config_dir = "/fictional/shared" }
`, "test.toml");
    const data = temporaryDirectory("agent-config-isolation");
    const environment = adapterEnvironment("claude", required(configuration.agents["claude"]), data, "extend", connector);
    expect(environment["CLAUDE_CONFIG_DIR"]).toBe(agentProfileDirectory(data, "claude"));
    expect(environment["claude_config_dir"]).toBeUndefined();
  });

  for (const name of ["OPENAI_API_KEY", "example_api_key", "GITHUB_TOKEN", "CLAUDE_CODE_OAUTH_TOKEN", "APP_SECRET", "AWS_ACCESS_KEY_ID", "ANTHROPIC_BASE_URL", "PASSWORD", "SSH_AUTH_SOCK", "NODE_OPTIONS", "DMW_MCP_TOKEN"]) {
    it.each([`env = { ${name} = "fictional-never-print" }`, `env_passthrough = ["${name}"]`])(`rejects ${name}: %s`, (setting) => {
      expect(() => parseConfiguration(`[agents.test]\ncommand = ["example"]\nprofile = "user"\n${setting}`, "test.toml")).toThrow(/agents.test: .*forbidden/);
      try {
        parseConfiguration(`[agents.test]\ncommand = ["example"]\nprofile = "user"\n${setting}`, "test.toml");
      } catch (error) {
        expect(String(error)).not.toContain("fictional-never-print");
      }
    });
  }

  // Spec (C1-P1 qualification F27/F46: Claude Code 2.1.300 keeps its login where
  // CLAUDE_SECURESTORAGE_CONFIG_DIR names, an empty value meaning the person's own ~/.claude, on
  // every platform): a DMW-only profile keeps its login in its own folder whatever is configured,
  // so signing it out never signs the person out; the person's own setup reaches the login their
  // shell names, as their own Claude Code does.
  it("keeps a DMW-only Claude login in its own folder, and the person's own where their shell keeps it", () => {
    const configuration = parseConfiguration(`[agents.claude]
adapter = "@agentclientprotocol/claude-agent-acp"
profile = "user"
env = { CLAUDE_SECURESTORAGE_CONFIG_DIR = "" }

[agents.claude-own]
adapter = "@agentclientprotocol/claude-agent-acp"
profile = "user"
`, "test.toml");
    const data = temporaryDirectory("claude-login-folder");
    const dmwOnly = adapterEnvironment("claude", required(configuration.agents["claude"]), data, "dmw_only", connector);
    expect(dmwOnly["CLAUDE_CONFIG_DIR"]).toBe(agentProfileDirectory(data, "claude"));
    expect(dmwOnly["CLAUDE_SECURESTORAGE_CONFIG_DIR"]).toBe(agentProfileDirectory(data, "claude"));
    const shell = { ...connector, CLAUDE_SECURESTORAGE_CONFIG_DIR: "/home/fictional/.claude-work" };
    const own = adapterEnvironment("claude-own", required(configuration.agents["claude-own"]), data, "extend", shell);
    expect(own["CLAUDE_SECURESTORAGE_CONFIG_DIR"]).toBe("/home/fictional/.claude-work");
  });

  // Spec (P5's Sol round 3, S6; lead, 7 Nov 09:48): in DMW only, every variable that selects an
  // agent's profile or login folder names the dedicated folder, so a configured profile variable of
  // another name, or a configured CODEX_HOME, never lets a DMW-only sign-out or turn reach the
  // person's own login; and the person's own setup is resolved to the folder Codex really reads.
  it("keeps a DMW-only Codex in its own folder whatever profile variable or CODEX_HOME is configured", () => {
    const configuration = parseConfiguration(`[agents.codex]
adapter = "@agentclientprotocol/codex-acp"
profile = "user"
profile_environment_variable = "AGENT_HOME"
env = { CODEX_HOME = "/fictional/personal/.codex" }
`, "test.toml");
    const agent = required(configuration.agents["codex"]);
    const data = temporaryDirectory("codex-dmw-only");
    const dmwOnly = adapterEnvironment("codex", agent, data, "dmw_only", connector);
    expect(dmwOnly["CODEX_HOME"]).toBe(agentProfileDirectory(data, "codex"));
    expect(dmwOnly["AGENT_HOME"]).toBe(agentProfileDirectory(data, "codex"));
    const own = adapterEnvironment("codex", agent, data, "extend", connector);
    expect(agentConfigurationFolder(agent, own, "/home/fictional")?.path).toBe("/fictional/personal/.codex");
    expect(agentConfigurationFolder(agent, dmwOnly, "/home/fictional")?.path).toBe(agentProfileDirectory(data, "codex"));
  });

  it("cannot bypass the credential filter through a profile variable", () => {
    expect(() => parseConfiguration(`[agents.test]\ncommand = ["example"]\nprofile = "user"\nprofile_environment_variable = "ANTHROPIC_API_KEY"`, "test.toml")).toThrow(/forbidden/);
  });
});
