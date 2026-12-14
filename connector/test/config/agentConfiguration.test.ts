import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { claudeAdapter } from "../../src/config/agentCatalogue.js";
import { permissionModeChoice, permissionModesOf } from "../../src/routes/acp/permissionModes.js";
import { ConfigurationWriter } from "../../src/config/configurationWriter.js";
import { ConfigurationError, loadConfiguration, parseConfiguration } from "../../src/config/loadConfiguration.js";
import { temporaryDirectory } from "../support/fixtures.js";

describe("the agents a connector offers without configuration (F49)", () => {
  it("are Claude Code, Codex and OpenCode, each with DMW's own profile", () => {
    const { agents } = parseConfiguration("", "empty.toml");
    expect(Object.keys(agents).sort()).toEqual(["claude-code", "codex", "opencode"]);
    expect(Object.values(agents).map((agent) => agent?.profile)).toEqual(["dedicated", "dedicated", "dedicated"]);
    expect(agents["opencode"]?.command).toEqual(["opencode", "acp"]);
  });

  it("take the owner's changes, are replaced by a table with its own program, and can be turned off", () => {
    const { agents } = parseConfiguration(
      `[agents.codex]\nprofile = "user"\n\n[agents.claude-code]\ncommand = ["my-claude-acp"]\nprofile = "user"\n\n[agents.opencode]\nenabled = false\n`,
      "owner.toml",
    );
    expect(agents["codex"]).toMatchObject({ adapter: "@agentclientprotocol/codex-acp", profile: "user", profile_environment_variable: "CODEX_HOME" });
    expect(agents["claude-code"]?.adapter).toBeUndefined();
    expect(agents["claude-code"]?.command).toEqual(["my-claude-acp"]);
    expect(agents["opencode"]).toBeUndefined();
  });

  it("still load from a file written while the PC chose each agent's permission mode, or before tool approval became a web app setting (TA-3)", () => {
    const configuration = parseConfiguration(
      `[agents.codex]\nrestrictive_mode = "read-only"\n\n[agents.claude-code]\npermission_mode = "bypassPermissions"\n\n[tool_consent]\nmode = "never"\ntrusted_projects = []\nweb_app_answers = "off"\n\n[tool_consent.page]\nopen_browser = "never"\n`,
      "before.toml",
    );
    // Each Run chooses its permission mode now (Johannes, 2 Dec 17:22): the PC's old choice decides nothing.
    expect(Object.keys(configuration.agents["codex"] ?? {})).not.toContain("restrictive_mode");
    expect(Object.keys(configuration.agents["claude-code"] ?? {})).not.toContain("permission_mode");
    expect(configuration.tool_consent).toEqual({ page: { enabled: true, port: 0, open_browser: "never" } });
  });

  it("read a [limits] table written before agents_at_once into it: a limit the owner changed is kept, unchanged ones give the default (CN-14)", () => {
    const agentsAtOnce = (limits: string) => parseConfiguration(`[limits]\n${limits}\n`, "before.toml").limits.agents_at_once;
    expect(agentsAtOnce("maximum_concurrent_turns = 2\nmaximum_agent_processes = 4")).toBe(5);
    expect(agentsAtOnce("maximum_concurrent_turns = 2\nmaximum_agent_processes = 8")).toBe(8);
    expect(agentsAtOnce("maximum_concurrent_turns = 1")).toBe(1);
    expect(agentsAtOnce("maximum_concurrent_turns = 3\nmaximum_agent_processes = 6")).toBe(6);
    expect(agentsAtOnce('agents_at_once = "unlimited"\nmaximum_agent_processes = 8')).toBe("unlimited");
    expect(parseConfiguration("", "empty.toml").limits.agents_at_once).toBe(5);
  });

  // Spec: TA-3 and the adapters' own kinds (claude-agent-acp 0.93 session-mode.js, codex-acp 2.2.2 AgentMode): "Ask first"
  // is the mode that asks most, "Auto" the one that asks only for what it judges unsafe, "Full access" the one that never asks.
  it("know Claude Code's and Codex's mode of each kind, and none of an agent run by a command (TA-3)", () => {
    const { agents } = parseConfiguration("", "empty.toml");
    expect(["claude-code", "codex", "opencode"].map((agentId) => permissionModesOf(agents[agentId] ?? {}))).toEqual([
      { standard: "default", auto_review: "auto", full_access: "bypassPermissions" },
      { standard: "read-only", auto_review: "agent", full_access: "agent-full-access" },
      null,
    ]);
  });

  // Spec: the Run's choice is applied, never silently another (security review M-8); "Auto" is the default, and an agent
  // whose modes DMW can't tell apart keeps its own for it.
  it("turn the Run's choice into the agent's own mode, or refuse a turn the session can't run in it (TA-3)", () => {
    const claude = permissionModesOf({ adapter: claudeAdapter });
    const offered = ["default", "acceptEdits", "plan", "auto"];
    expect(permissionModeChoice("auto_review", claude, offered)).toEqual({ select: "auto" });
    expect(permissionModeChoice("standard", claude, offered)).toEqual({ select: "default" });
    // The user's own settings may withhold Bypass (`disableBypassPermissionsMode`): that is the ceiling, not a fallback.
    expect(permissionModeChoice("full_access", claude, offered)).toEqual({ refuse: true });
    expect(permissionModeChoice("auto_review", null, [])).toEqual({ keep: true });
    expect(permissionModeChoice("standard", null, ["anything"])).toEqual({ refuse: true });
  });
});

describe("the one writer of connector.toml (F49, F57)", () => {
  function fileWith(text: string | null): string {
    const file = path.join(temporaryDirectory("configuration-writer"), "connector.toml");
    if (text !== null) fs.writeFileSync(file, text, "utf8");
    return file;
  }

  it("adds the paired server once, keeping the owner's comments", () => {
    const file = fileWith("# my notes\n[limits]\nagents_at_once = 2 # two at most\n");
    const writer = new ConfigurationWriter(file);
    expect(writer.addServer("http://localhost:5173/")).toBe("changed");
    expect(writer.addServer("http://localhost:5173")).toBe("unchanged");
    const text = fs.readFileSync(file, "utf8");
    expect(text).toContain("# my notes");
    expect(text).toContain("# two at most");
    expect(loadConfiguration(file).servers.map((server) => server.origin)).toEqual(["http://localhost:5173"]);
    // creates the file for the first server.
    {
      const file = fileWith(null);
      new ConfigurationWriter(file).addServer("https://dmw.example.invalid");
      expect(loadConfiguration(file).servers).toHaveLength(1);
    }
  });

  it("removes a forgotten server's entry and nothing else, or leaves a file it can't edit safely (F118)", () => {
    const file = fileWith("# my notes\n[limits]\nagents_at_once = 2\n");
    const writer = new ConfigurationWriter(file);
    writer.addServer("http://localhost:5173");
    writer.addServer("https://dmw.example.invalid");
    expect(writer.removeServer("http://localhost:5173/")).toBe("changed");
    expect(writer.removeServer("http://localhost:5173")).toBe("unchanged");
    expect(loadConfiguration(file).servers.map((server) => server.origin)).toEqual(["https://dmw.example.invalid"]);
    expect(fs.readFileSync(file, "utf8")).toContain("# my notes");

    const followed = fileWith('[[servers]]\r\norigin = "https://a.example.invalid"\r\n\r\n# keep this limit comment\r\n[limits]\r\nagents_at_once = 2\r\n');
    expect(new ConfigurationWriter(followed).removeServer("https://a.example.invalid")).toBe("changed");
    expect(fs.readFileSync(followed, "utf8")).toBe("\r\n# keep this limit comment\r\n[limits]\r\nagents_at_once = 2\r\n");

    const inline = fileWith('servers = [{ origin = "https://dmw.example.invalid" }]\n');
    expect(() => new ConfigurationWriter(inline).removeServer("https://dmw.example.invalid")).toThrow(ConfigurationError);
    expect(loadConfiguration(inline).servers).toHaveLength(1);
  });

  it("sets agents at once in [limits], keeps the owner's comments and the limits it replaced as comments (CN-14)", () => {
    const file = fileWith("# my notes\r\n[limits]\r\nmaximum_agent_processes = 8 # mine\r\ncancel_grace_seconds = 3\r\n");
    const writer = new ConfigurationWriter(file);
    expect(loadConfiguration(file).limits.agents_at_once).toBe(8);
    expect(writer.setAgentsAtOnce("unlimited")).toBe("changed");
    expect(fs.readFileSync(file, "utf8")).toBe("# my notes\r\n[limits]\r\nagents_at_once = \"unlimited\"\r\n# maximum_agent_processes = 8 # mine  (agents_at_once replaces it)\r\ncancel_grace_seconds = 3\r\n");
    expect(loadConfiguration(file).limits).toMatchObject({ agents_at_once: "unlimited", cancel_grace_seconds: 3 });
    expect(writer.setAgentsAtOnce("unlimited")).toBe("unchanged");
    expect(writer.setAgentsAtOnce(3)).toBe("changed");
    expect(loadConfiguration(file).limits.agents_at_once).toBe(3);

    const without = fileWith('[[servers]]\norigin = "https://dmw.example.invalid"\n');
    expect(new ConfigurationWriter(without).setAgentsAtOnce(2)).toBe("changed");
    expect(loadConfiguration(without).limits.agents_at_once).toBe(2);
  });

  it("turns a built-in agent off and on again, in its own table, keeping Windows line ends", () => {
    const file = fileWith(`[agents.codex]\r\nprofile = "user" # mine\r\n\r\n[limits]\r\nagents_at_once = 1\r\n`);
    const writer = new ConfigurationWriter(file);
    expect(writer.setAgentEnabled("codex", false).change).toBe("changed");
    expect(writer.setAgentEnabled("claude-code", false).change).toBe("changed");
    expect(Object.keys(loadConfiguration(file).agents)).toEqual(["opencode"]);
    expect(writer.setAgentEnabled("codex", true).change).toBe("changed");
    expect(writer.setAgentEnabled("codex", true).change).toBe("unchanged");
    const text = fs.readFileSync(file, "utf8");
    expect(text).not.toMatch(/[^\r]\n/);
    expect(text).toContain('profile = "user" # mine');
    expect(loadConfiguration(file).agents["codex"]?.profile).toBe("user");
    // chooses an agent's program in its own table, and writes a chosen bundled one that an unset one would also run (Johannes, 27 Oct).
    {
      const file = fileWith(`[agents.codex]\nprofile = "user"\n`);
      const writer = new ConfigurationWriter(file);
      expect(loadConfiguration(file).agents["codex"]?.program).toBeUndefined();
      expect(writer.setAgentProgram("codex", "bundled").change).toBe("changed");
      expect(writer.setAgentProgram("codex", "bundled").change).toBe("unchanged");
      expect(loadConfiguration(file).agents["codex"]?.program).toBe("bundled");
      expect(writer.setAgentProgram("codex", "own").change).toBe("changed");
      expect(writer.setAgentProgram("claude-code", "own").change).toBe("changed");
      expect(loadConfiguration(file).agents["codex"]).toMatchObject({ program: "own", profile: "user" });
      expect(loadConfiguration(file).agents["claude-code"]?.program).toBe("own");
      expect(writer.setAgentProgram("codex", "bundled").change).toBe("changed");
      expect(loadConfiguration(file).agents["codex"]?.program).toBe("bundled");
    }
  });

  it("points an agent at the program its owner chose, in the agent's env table the adapter reads, as their own, and forgets it again (4 Nov)", () => {
    const file = fileWith(`# my notes\n[agents.claude-code]\nprofile = "dedicated" # mine\nprogram = "bundled"\n`);
    const writer = new ConfigurationWriter(file);
    const chosen = "C:\\Users\\Fictional\\Tools\\claude.exe";
    expect(writer.setAgentProgramPath("claude-code", "CLAUDE_CODE_EXECUTABLE", chosen).change).toBe("changed");
    expect(writer.setAgentProgramPath("claude-code", "CLAUDE_CODE_EXECUTABLE", chosen).change).toBe("unchanged");
    expect(loadConfiguration(file).agents["claude-code"]).toMatchObject({ program: "own", env: { CLAUDE_CODE_EXECUTABLE: chosen } });
    expect(writer.setAgentProgramPath("codex", "CODEX_PATH", "/opt/fictional/codex").change).toBe("changed");
    expect(loadConfiguration(file).agents["codex"]).toMatchObject({ program: "own", env: { CODEX_PATH: "/opt/fictional/codex" } });
    // The agent it had no table for gets its own, so it can still be turned off and on there.
    expect(writer.setAgentEnabled("codex", false).change).toBe("changed");
    expect(loadConfiguration(file).agents["codex"]).toBeUndefined();
    expect(writer.setAgentEnabled("codex", true).change).toBe("changed");
    expect(loadConfiguration(file).agents["codex"]?.env).toEqual({ CODEX_PATH: "/opt/fictional/codex" });
    // Forgetting it removes only the path: their own install is still the choice.
    expect(writer.setAgentProgramPath("claude-code", "CLAUDE_CODE_EXECUTABLE", null).change).toBe("changed");
    expect(writer.setAgentProgramPath("claude-code", "CLAUDE_CODE_EXECUTABLE", null).change).toBe("unchanged");
    expect(loadConfiguration(file).agents["claude-code"]?.env?.["CLAUDE_CODE_EXECUTABLE"]).toBeUndefined();
    expect(loadConfiguration(file).agents["claude-code"]?.program).toBe("own");
    const text = fs.readFileSync(file, "utf8");
    expect(text).toContain("# my notes");
    expect(text).toContain("# mine");

    // An env written inline, or an env table without its agent's own: the owner's to change.
    // Refused as a whole, the file as it was.
    for (const owners of [`[agents.codex]\nenv = { CODEX_PATH = "/mine/codex" }\n`, `[agents.codex.env]\nCODEX_PATH = "/mine/codex"\n`]) {
      const refused = fileWith(owners);
      expect(() => new ConfigurationWriter(refused).setAgentProgramPath("codex", "CODEX_PATH", "/other/codex")).toThrow(/by hand/);
      expect(fs.readFileSync(refused, "utf8")).toBe(owners);
    }
  });

  it("refuses an unknown agent and never edits a file that does not load", () => {
    const writer = new ConfigurationWriter(fileWith(`[agents.mine]\nadapter = "${claudeAdapter}"\nprofile = "user"\n`));
    expect(() => writer.setAgentEnabled("nobody", false)).toThrow(ConfigurationError);
    expect(writer.setAgentEnabled("mine", false).change).toBe("changed");

    // A line that only looks like the setting, inside a multi-line string: refused, not half done.
    const tricky = fileWith(`[agents.codex]\nlogin_hint = """\nenabled = true\n"""\nenabled = true\n`);
    expect(() => new ConfigurationWriter(tricky).setAgentEnabled("codex", false)).toThrow(/by hand/);
    expect(loadConfiguration(tricky).agents["codex"]).toBeDefined();

    const broken = fileWith("[limits\n");
    expect(() => new ConfigurationWriter(broken).addServer("http://localhost:5173")).toThrow(ConfigurationError);
    expect(fs.readFileSync(broken, "utf8")).toBe("[limits\n");
  });
});
