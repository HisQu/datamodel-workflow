import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { claudeAdapter, neverAskingModeOf } from "../../src/config/agentCatalogue.js";
import { ConfigurationWriter } from "../../src/config/configurationWriter.js";
import { ConfigurationError, loadConfiguration, parseConfiguration } from "../../src/config/loadConfiguration.js";
import { temporaryDirectory } from "../support/fixtures.js";
import { holdLock } from "../support/heldLock.js";

describe("the agents a connector offers without configuration (F49)", () => {
  it("are Claude Code with the person's own setup plus DMW, and Codex and OpenCode with DMW's own profile (agent-profiles.md AP-1, RGC-1)", () => {
    const { agents } = parseConfiguration("", "empty.toml");
    expect(Object.keys(agents).sort()).toEqual(["claude-code", "codex", "opencode"]);
    expect(["claude-code", "codex", "opencode"].map((agentId) => agents[agentId]?.profile)).toEqual(["user", "dedicated", "dedicated"]);
    expect(agents["opencode"]?.command).toEqual(["opencode", "acp"]);
  });

  it("give a table that chooses only Claude Code's program the default setup, and keep a profile the owner wrote (AP-1)", () => {
    const chosen = parseConfiguration(`[agents.claude-code]\nprogram = "own"\n`, "program.toml").agents["claude-code"];
    expect(chosen).toMatchObject({ program: "own", profile: "user" });
    expect(parseConfiguration(`[agents.claude-code]\nprofile = "dedicated"\n`, "kept.toml").agents["claude-code"]?.profile).toBe("dedicated");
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

  it("still load from a file written before tool approval followed the agent's permission mode (TA-3) or became a web app setting", () => {
    const configuration = parseConfiguration(
      `[agents.codex]\nrestrictive_mode = "read-only"\n\n[tool_consent]\nmode = "never"\ntrusted_projects = []\nweb_app_answers = "off"\n\n[tool_consent.page]\nopen_browser = "never"\n`,
      "before.toml",
    );
    expect(configuration.agents["codex"]?.permission_mode).toBe("read-only");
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

  it("know the one mode of Claude Code and Codex that never asks, and none of an agent run by a command (TA-3)", () => {
    const { agents } = parseConfiguration("", "empty.toml");
    expect(["claude-code", "codex", "opencode"].map((agentId) => neverAskingModeOf(agents[agentId] ?? {}))).toEqual(["bypassPermissions", "agent-full-access", null]);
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

  it("creates the file for the first server", () => {
    const file = fileWith(null);
    new ConfigurationWriter(file).addServer("https://dmw.example.invalid");
    expect(loadConfiguration(file).servers).toHaveLength(1);
  });

  it("turns a built-in agent off and on again, in its own table, keeping Windows line ends", () => {
    const file = fileWith(`[agents.codex]\r\nprofile = "user" # mine\r\n\r\n[limits]\r\nagents_at_once = 1\r\n`);
    const writer = new ConfigurationWriter(file);
    expect(writer.setAgentEnabled("codex", false)).toBe("changed");
    expect(writer.setAgentEnabled("claude-code", false)).toBe("changed");
    expect(Object.keys(loadConfiguration(file).agents)).toEqual(["opencode"]);
    expect(writer.setAgentEnabled("codex", true)).toBe("changed");
    expect(writer.setAgentEnabled("codex", true)).toBe("unchanged");
    const text = fs.readFileSync(file, "utf8");
    expect(text).not.toMatch(/[^\r]\n/);
    expect(text).toContain('profile = "user" # mine');
    expect(loadConfiguration(file).agents["codex"]?.profile).toBe("user");
  });

  it("chooses an agent's program in its own table, and writes a chosen bundled one that an unset one would also run (Johannes, 27 Oct)", () => {
    const file = fileWith(`[agents.codex]\nprofile = "user"\n`);
    const writer = new ConfigurationWriter(file);
    expect(loadConfiguration(file).agents["codex"]?.program).toBeUndefined();
    expect(writer.setAgentProgram("codex", "bundled")).toBe("changed");
    expect(writer.setAgentProgram("codex", "bundled")).toBe("unchanged");
    expect(loadConfiguration(file).agents["codex"]?.program).toBe("bundled");
    expect(writer.setAgentProgram("codex", "own")).toBe("changed");
    expect(writer.setAgentProgram("claude-code", "own")).toBe("changed");
    expect(loadConfiguration(file).agents["codex"]).toMatchObject({ program: "own", profile: "user" });
    expect(loadConfiguration(file).agents["claude-code"]?.program).toBe("own");
    expect(writer.setAgentProgram("codex", "bundled")).toBe("changed");
    expect(loadConfiguration(file).agents["codex"]?.program).toBe("bundled");
  });

  it("points an agent at the program its owner chose, in the agent's env table the adapter reads, as their own, and forgets it again (4 Nov)", () => {
    const file = fileWith(`# my notes\n[agents.claude-code]\nprofile = "dedicated" # mine\nprogram = "bundled"\n`);
    const writer = new ConfigurationWriter(file);
    const chosen = "C:\\Users\\Fictional\\Tools\\claude.exe";
    expect(writer.setAgentProgramPath("claude-code", "CLAUDE_CODE_EXECUTABLE", chosen)).toBe("changed");
    expect(writer.setAgentProgramPath("claude-code", "CLAUDE_CODE_EXECUTABLE", chosen)).toBe("unchanged");
    expect(loadConfiguration(file).agents["claude-code"]).toMatchObject({ program: "own", env: { CLAUDE_CODE_EXECUTABLE: chosen } });
    expect(writer.setAgentProgramPath("codex", "CODEX_PATH", "/opt/fictional/codex")).toBe("changed");
    expect(loadConfiguration(file).agents["codex"]).toMatchObject({ program: "own", env: { CODEX_PATH: "/opt/fictional/codex" } });
    // The agent it had no table for gets its own, so it can still be turned off and on there.
    expect(writer.setAgentEnabled("codex", false)).toBe("changed");
    expect(loadConfiguration(file).agents["codex"]).toBeUndefined();
    expect(writer.setAgentEnabled("codex", true)).toBe("changed");
    expect(loadConfiguration(file).agents["codex"]?.env).toEqual({ CODEX_PATH: "/opt/fictional/codex" });
    // Forgetting it removes only the path: their own install is still the choice.
    expect(writer.setAgentProgramPath("claude-code", "CLAUDE_CODE_EXECUTABLE", null)).toBe("changed");
    expect(writer.setAgentProgramPath("claude-code", "CLAUDE_CODE_EXECUTABLE", null)).toBe("unchanged");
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

  it("chooses an agent's permission mode, which wins over one an older file names as its restrictive mode (TA-3)", () => {
    const file = fileWith(`[agents.codex]\nrestrictive_mode = "read-only"\n`);
    expect(new ConfigurationWriter(file).setAgentPermissionMode("codex", "agent-full-access")).toBe("changed");
    expect(loadConfiguration(file).agents["codex"]?.permission_mode).toBe("agent-full-access");
  });

  it("refuses an unknown agent and never edits a file that does not load", () => {
    const writer = new ConfigurationWriter(fileWith(`[agents.mine]\nadapter = "${claudeAdapter}"\nprofile = "user"\n`));
    expect(() => writer.setAgentEnabled("nobody", false)).toThrow(ConfigurationError);
    expect(writer.setAgentEnabled("mine", false)).toBe("changed");

    // A line that only looks like the setting, inside a multi-line string: refused, not half done.
    const tricky = fileWith(`[agents.codex]\nlogin_hint = """\nenabled = true\n"""\nenabled = true\n`);
    expect(() => new ConfigurationWriter(tricky).setAgentEnabled("codex", false)).toThrow(/by hand/);
    expect(loadConfiguration(tricky).agents["codex"]).toBeDefined();

    const broken = fileWith("[limits\n");
    expect(() => new ConfigurationWriter(broken).addServer("http://localhost:5173")).toThrow(ConfigurationError);
    expect(fs.readFileSync(broken, "utf8")).toBe("[limits\n");
  });

  // Spec: C1-P9's amendment, agreed 7 Nov 09:15: every change reads, edits and writes the file under one lock
  // beside it, so a change another process makes at the same moment is never lost.
  it("waits for another process's change to the file and keeps it", async () => {
    const original = `[[servers]]\norigin = "https://dmw.example.invalid"\n`;
    const file = fileWith(original);
    // The other process read the file when it took the lock; it writes its change a moment later.
    const other = await holdLock(`${file}.lock`, {
      afterMilliseconds: 300,
      script: `fs.writeFileSync(${JSON.stringify(file)}, ${JSON.stringify(`${original}\n[limits]\nagents_at_once = 3\n`)})`,
    });

    expect(new ConfigurationWriter(file).setAgentEnabled("codex", false)).toBe("changed");
    await other.ended;

    const written = loadConfiguration(file);
    expect(written.limits.agents_at_once).toBe(3);
    expect(Object.keys(written.agents)).not.toContain("codex");
  });
});
