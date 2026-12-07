import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { defaultPermissionProfile } from "../../src/config/builtInProfiles.js";
import { parseConfiguration } from "../../src/config/loadConfiguration.js";
import { parseServerOrigin } from "../../src/config/serverOrigin.js";
import { openAcpSession, PersonalSetupRefusedError } from "../../src/routes/acp/acpSessionOpener.js";
import { adapterEnvironment, agentProfileDirectory, claudeAutoMemoryOffVariable, effectiveAgentSetup } from "../../src/routes/acp/adapterLaunch.js";
import { claudeSessionMeta } from "../../src/routes/acp/claudeSessionOptions.js";
import { codexSessionConfig } from "../../src/routes/acp/codexSessionConfig.js";
import { agentSetupRecord, inspectPersonalLayer, personalSetupRefusal, switchedOff, personalSetupRefusalDetail } from "../../src/routes/acp/personalLayer/personalLayerInspector.js";
import { dmwSessionInstructions, writeSessionInstructions } from "../../src/routes/acp/sessionInstructions.js";
import type { SessionDirectory } from "../../src/routes/sessionDirectory.js";
import type { SecretStore } from "../../src/secrets/secretStore.js";
import { checkOutbound } from "../../src/protocol/validation.js";
import { admitTurn } from "../../src/turns/turnAdmission.js";
import { required, temporaryDirectory, testConfiguration, turnStartMessage } from "../support/fixtures.js";

const configuration = parseConfiguration(
  `[agents.claude]
adapter = "@agentclientprotocol/claude-agent-acp"
profile = "user"
personal_servers = ["fictional-notes"]
personal_plugins = ["fictional-format@fictional-market"]

[agents.claude-memory]
adapter = "@agentclientprotocol/claude-agent-acp"
profile = "user"
use_personal_memory = true

[agents.claude-dedicated]
adapter = "@agentclientprotocol/claude-agent-acp"
profile = "dedicated"

[agents.codex]
adapter = "@agentclientprotocol/codex-acp"
profile = "user"
personal_servers = ["fictional-notes"]
`,
  "test.toml",
);
const agent = (name: string) => required(configuration.agents[name]);

/** A value that must never leave the PC: it stands for a token in a fictional MCP configuration. */
const secretValue = "fictional-secret-value-0000";

function write(folder: string, relative: string, content: string): void {
  fs.mkdirSync(path.dirname(path.join(folder, relative)), { recursive: true });
  fs.writeFileSync(path.join(folder, relative), content);
}

/** A fictional Claude Code configuration folder (CLAUDE_CONFIG_DIR) with every personal part. */
function fictionalClaudeFolder(): string {
  const folder = temporaryDirectory("fictional-claude");
  write(folder, "CLAUDE.md", "# Fictional personal instructions\n");
  write(folder, "skills/fictional-skill/SKILL.md", "---\nname: fictional-skill\n---\n");
  write(folder, ".claude.json", JSON.stringify({
    projects: { "/fictional/project": { history: ["fictional prompt"] } },
    mcpServers: {
      "fictional-notes": { command: "notes", env: { TOKEN: secretValue } },
      "fictional-mail": { url: `https://mail.example.invalid/?key=${secretValue}` },
    },
  }));
  write(folder, "settings.json", JSON.stringify({
    enabledPlugins: { "fictional-format@fictional-market": true, "fictional-browser@fictional-market": true, "fictional-off@fictional-market": false },
    hooks: { PreToolUse: [{ matcher: "Bash", hooks: [{ type: "command", command: secretValue }, { type: "command", command: "echo" }] }], Stop: [{ hooks: [{ type: "command", command: "echo" }] }] },
  }));
  return folder;
}

function fictionalCodexHome(): string {
  const folder = temporaryDirectory("fictional-codex");
  write(folder, "AGENTS.md", "# Fictional personal instructions\n");
  write(folder, "config.toml", [
    "[features]", "memories = true", "",
    "[mcp_servers.fictional-notes]", 'command = "notes"', "",
    "[mcp_servers.fictional-mail]", `url = "https://mail.example.invalid/?key=${secretValue}"`, "",
    "[mcp_servers.fictional-old]", 'command = "old"', "enabled = false", "",
  ].join("\n"));
  write(folder, "skills/fictional-skill/SKILL.md", "---\nname: fictional-skill\n---\n");
  return folder;
}

describe("which setup a turn runs with (agent-profiles.md AP-1, AP-6)", () => {
  it("extends only an agent with the user's profile, and runs DMW only when the turn requires it", () => {
    expect(effectiveAgentSetup(agent("claude"))).toBe("extend");
    expect(effectiveAgentSetup(agent("claude"), "dmw_only")).toBe("dmw_only");
    expect(effectiveAgentSetup(agent("claude-dedicated"), "extend")).toBe("dmw_only");
  });

  it("starts a DMW-only turn of a user-profile agent in DMW's own folder", () => {
    const data = temporaryDirectory("dmw-only");
    const environment = adapterEnvironment("codex", agent("codex"), data, "dmw_only", { CODEX_HOME: "/fictional/home/.codex" });
    expect(environment["CODEX_HOME"]).toBe(agentProfileDirectory(data, "codex"));
    expect(adapterEnvironment("codex", agent("codex"), data, "extend", { CODEX_HOME: "/fictional/home/.codex" })["CODEX_HOME"]).toBe("/fictional/home/.codex");
  });

  it("switches Claude Code's auto memory off in every DMW turn unless the user opted in for their own setup (AP-4)", () => {
    const data = temporaryDirectory("claude-memory");
    expect(adapterEnvironment("claude", agent("claude"), data, "extend", {})[claudeAutoMemoryOffVariable]).toBe("1");
    expect(adapterEnvironment("claude-dedicated", agent("claude-dedicated"), data, "extend", {})[claudeAutoMemoryOffVariable]).toBe("1");
    expect(adapterEnvironment("claude-memory", agent("claude-memory"), data, "extend", {})[claudeAutoMemoryOffVariable]).toBeUndefined();
    expect(adapterEnvironment("claude-memory", agent("claude-memory"), data, "dmw_only", {})[claudeAutoMemoryOffVariable]).toBe("1");
  });
});

describe("the personal layer by names and digests only (AP-3)", () => {
  it("lists Claude Code's instructions, skills, servers, plugins and hooks, with no value from the files", () => {
    const folder = fictionalClaudeFolder();
    const facts = required(inspectPersonalLayer(agent("claude"), { CLAUDE_CONFIG_DIR: folder }));
    expect(facts.record).toEqual({
      instruction_files: [{ scope: "user", sha256: expect.stringMatching(/^sha256:[0-9a-f]{64}$/) as string, bytes: 34 }],
      skills: [{ name: "fictional-skill", sha256: expect.stringMatching(/^sha256:/) as string }],
      mcp_servers: [{ name: "fictional-mail", loaded: false }, { name: "fictional-notes", loaded: true }],
      plugins: [
        { name: "fictional-browser@fictional-market", version: null, loaded: false },
        { name: "fictional-format@fictional-market", version: null, loaded: true },
      ],
      hooks: { PreToolUse: 2, Stop: 1 },
      memory_read: "off",
      memory_write: "off",
    });
    expect(facts.unticked_servers).toEqual(["fictional-mail"]);
    expect(facts.unticked_plugins).toEqual(["fictional-browser@fictional-market"]);
    const recorded = JSON.stringify(agentSetupRecord("extend", facts.record, null));
    for (const forbidden of [secretValue, folder, "fictional prompt", "/fictional/project", "command", "Bash"]) expect(recorded).not.toContain(forbidden);
  });

  it("lists Codex's instructions, skills and servers, and records its memory off whatever its own switch says", () => {
    const home = temporaryDirectory("fictional-home");
    write(home, ".agents/skills/fictional-shared/SKILL.md", "---\nname: fictional-shared\n---\n");
    const facts = required(inspectPersonalLayer(agent("codex"), { CODEX_HOME: fictionalCodexHome() }, home));
    expect(facts.record.skills.map((skill) => skill.name)).toEqual(["fictional-shared", "fictional-skill"]);
    expect(facts.record.mcp_servers).toEqual([
      { name: "fictional-mail", loaded: false },
      { name: "fictional-notes", loaded: true },
      { name: "fictional-old", loaded: false },
    ]);
    // DMW switches Codex's memories off in every turn (AP-4), though this fictional user turned them on.
    expect(facts.record.memory_read).toBe("off");
    expect(facts.record.memory_write).toBe("off");
    expect(facts.record.plugins).toEqual([]);
    expect(facts.unticked_servers).toEqual(["fictional-mail"]);
    expect(JSON.stringify(facts.record)).not.toContain(secretValue);
  });

  it("finds the harness's default folder under the home folder when no variable is set", () => {
    const home = temporaryDirectory("fictional-default-home");
    write(home, ".claude/CLAUDE.md", "x");
    write(home, ".claude.json", JSON.stringify({ mcpServers: { "fictional-notes": {} } }));
    const facts = required(inspectPersonalLayer(agent("claude"), {}, home));
    expect(facts.record.instruction_files).toHaveLength(1);
    expect(facts.record.mcp_servers).toEqual([{ name: "fictional-notes", loaded: true }]);
  });

  it("switches off the unticked for the user's setup and everything found for DMW only (AP-5)", () => {
    const facts = required(inspectPersonalLayer(agent("claude"), { CLAUDE_CONFIG_DIR: fictionalClaudeFolder() }));
    expect(switchedOff(facts, "extend")).toEqual({ servers: ["fictional-mail"], plugins: ["fictional-browser@fictional-market"] });
    expect(switchedOff(facts, "dmw_only").servers).toEqual(["fictional-mail", "fictional-notes"]);
    expect(switchedOff(null, "extend")).toEqual({ servers: [], plugins: [] });
  });

  it("gives the same setup the same digest, and another setup another one", () => {
    const facts = required(inspectPersonalLayer(agent("claude"), { CLAUDE_CONFIG_DIR: fictionalClaudeFolder() }));
    const first = agentSetupRecord("extend", facts.record, "sha256:" + "0".repeat(64));
    expect(agentSetupRecord("extend", facts.record, "sha256:" + "0".repeat(64)).setup_digest).toBe(first.setup_digest);
    expect(agentSetupRecord("dmw_only", null, "sha256:" + "0".repeat(64)).setup_digest).not.toBe(first.setup_digest);
  });

  // Spec: threads.md T-3c, agent-profiles.md AP-3. The box's skills are recorded with the digest the server renders for the
  // folder (`sha256-jcs:`), and the turn's result carrying them is valid on the wire.
  it("records the box's skills by their rendered folder digest in a valid turn result", () => {
    const skill = { name: "fictional-register", version: "abc123", sha256: "sha256-jcs:" + "1".repeat(64) };
    const record = agentSetupRecord("dmw_only", null, "sha256:" + "0".repeat(64), [skill]);
    const example = JSON.parse(fs.readFileSync(path.join(import.meta.dirname, "../../../schema/connector-protocol/examples/turn.finished.json"), "utf8")) as { payload: Record<string, unknown> };
    const finished = { ...example, payload: { ...example.payload, agent_setup: record } };
    expect(record.dmw_layer.skills).toEqual([skill]);
    expect(checkOutbound(finished)).toEqual([]);
  });
});

describe("what the harnesses are told to switch off (AP-4, AP-5)", () => {
  it("Codex: switches its memories off, and each unticked server is off by a dotted key that survives codex-acp's own mcp_servers", () => {
    const config = codexSessionConfig(defaultPermissionProfile, ["fictional-mail"]);
    expect(config.features["memories"]).toBe(false);
    expect(config.memories).toEqual({ generate_memories: false, use_memories: false });
    expect(config["mcp_servers.fictional-mail.enabled"]).toBe(false);
    expect(Object.keys(config)).not.toContain("mcp_servers");
  });

  it("Claude Code: allows only DMW's servers and the ticked ones, switches off plugins and keeps memory off", () => {
    const meta = claudeSessionMeta(agent("claude"), "extend", ["fictional-browser@fictional-market"], ["dmw", "fictional-skill-server"], "/fictional/session.memory");
    expect(meta.claudeCode.options.managedSettings.allowedMcpServers).toEqual([{ serverName: "dmw" }, { serverName: "fictional-skill-server" }, { serverName: "fictional-notes" }]);
    expect(meta.claudeCode.options.settings).toEqual({ autoMemoryEnabled: false, autoMemoryDirectory: "/fictional/session.memory", enabledPlugins: { "fictional-browser@fictional-market": false }, permissions: { blockReadsOutsideWorkingDirectories: true } });
    const dmwOnly = claudeSessionMeta(agent("claude"), "dmw_only", [], ["dmw"], "/fictional/session.memory");
    expect(dmwOnly.claudeCode.options.managedSettings.allowedMcpServers).toEqual([{ serverName: "dmw" }]);
    expect(claudeSessionMeta(agent("claude-memory"), "extend", [], ["dmw"], "/fictional/session.memory").claudeCode.options.settings.autoMemoryEnabled).toBe(true);
  });

  // Spec: threads.md T-3c. Claude Code's own file tools read nothing outside the Run's box and its added folders, and
  // where the session may run programs only sandboxed, Claude Code's OS sandbox is on with no way out of it, its commands
  // denied writes to the box's protected paths.
  it("Claude Code: blocks reads outside the box and turns its command sandbox on only for sandboxed programs", () => {
    const plain = claudeSessionMeta(agent("claude"), "dmw_only", [], ["dmw"], "/fictional/session.memory");
    expect(plain.claudeCode.options.settings.permissions).toEqual({ blockReadsOutsideWorkingDirectories: true });
    expect(plain.claudeCode.options.settings.sandbox).toBeUndefined();
    const denied = ["/fictional/box/inputs", "/fictional/box/.claude"];
    const sandboxed = claudeSessionMeta(agent("claude"), "dmw_only", [], ["dmw"], "/fictional/session.memory", denied);
    expect(sandboxed.claudeCode.options.settings.sandbox).toEqual({ enabled: true, allowUnsandboxedCommands: false, filesystem: { denyWrite: denied } });
  });

  // Spec: agent-profiles.md AP-4; the C1 lead, 7 Nov 10:27: Claude Code lets writes into its auto-memory folder through
  // without asking, whatever its switch says (live check dmw-c1p9-livecheck-d9e5a323-2). While a turn keeps the memory
  // off, in either setup, it points the memory at the session's own folder (workingFolders.ts), so the person's real
  // memory folder asks like any other write.
  it("Claude Code: points its auto memory at the session's own folder whenever the turn keeps memory off", () => {
    for (const setup of ["extend", "dmw_only"] as const) {
      expect(claudeSessionMeta(agent("claude"), setup, [], ["dmw"], "/fictional/session.memory").claudeCode.options.settings.autoMemoryDirectory).toBe("/fictional/session.memory");
    }
    expect(claudeSessionMeta(agent("claude-memory"), "dmw_only", [], ["dmw"], "/fictional/session.memory").claudeCode.options.settings.autoMemoryDirectory).toBe("/fictional/session.memory");
    expect(claudeSessionMeta(agent("claude-memory"), "extend", [], ["dmw"], "/fictional/session.memory").claudeCode.options.settings).not.toHaveProperty("autoMemoryDirectory");
  });
});

// Spec: agent-profiles.md AP-4; the orchestrator's choice A (7 Nov 10:34), on live check dmw-c1p9-codexmem-fix-9213335c-2
// (Codex 0.160.1 in codex-acp 2.2.2): Codex uses memories as the folder it starts with says (its app-server reads that
// config.toml), whatever the turn's own configuration says. So a Codex turn whose starting folder turns memories on is
// refused before any agent starts, naming the file and the key.
describe("a Codex turn whose starting folder turns its memories on", () => {
  function codexHomeWith(features: string): string {
    const folder = temporaryDirectory("fictional-codex-memories");
    write(folder, "config.toml", features);
    return folder;
  }

  it("is refused in either setup, naming where the key is", () => {
    const on = required(inspectPersonalLayer(agent("codex"), { CODEX_HOME: fictionalCodexHome() }));
    expect(personalSetupRefusal("codex", agent("codex"), on, "extend")).toEqual({ kind: "memories_on", file: null });
    expect(personalSetupRefusal("codex", agent("codex"), on, "dmw_only")).toEqual({ kind: "memories_on", file: "agent-profiles/codex/config.toml" });
    // is not refused with Codex's default or memories off, nor for Claude Code.
    {
      for (const features of ["", "[features]\nmemories = false\n"]) {
        const facts = required(inspectPersonalLayer(agent("codex"), { CODEX_HOME: codexHomeWith(features) }));
        expect(personalSetupRefusal("codex", agent("codex"), facts, "extend")).toBeNull();
      }
      const claude = required(inspectPersonalLayer(agent("claude"), { CLAUDE_CONFIG_DIR: fictionalClaudeFolder() }));
      expect(personalSetupRefusal("claude", agent("claude"), claude, "extend")).toBeNull();
      expect(personalSetupRefusal("codex", agent("codex"), null, "extend")).toBeNull();
    }
  });

  it("tells the person the key to change, or to run DMW only", () => {
    expect(personalSetupRefusalDetail({ kind: "memories_on", file: null })).toMatch(/memories = false.*\[features\].*DMW only/s);
    expect(personalSetupRefusalDetail({ kind: "memories_on", file: "agent-profiles/codex/config.toml" })).toMatch(/memories = false.*\[features\].*agent-profiles\/codex\/config\.toml/s);
  });

  it("refuses the turn before the agent starts, keeping what it would have run with", async () => {
    const home = fictionalCodexHome().replaceAll("\\", "/");
    const owned = parseConfiguration(`[agents.codex]\nprofile = "user"\nprogram = "own"\n\n[agents.codex.env]\nCODEX_PATH = "/fictional/codex"\nCODEX_HOME = "${home}"\n`, "memories.toml");
    const opening = openAcpSession(turnStartMessage({ agent_setup: "extend" }).payload, "codex", {
      configuration: owned,
      dataDirectory: temporaryDirectory("memories-data"),
      connectorVersion: "0.0.0-test",
      mcpBridge: { command: "fictional-bridge", args: [] },
      skillServerKeys: { read: () => null } as unknown as SecretStore,
    });
    await expect(opening).rejects.toBeInstanceOf(PersonalSetupRefusedError);
    await expect(opening).rejects.toMatchObject({ refusal: { kind: "memories_on", file: null }, agentSetup: { setup: "extend" } });
  });
});

describe("DMW's instructions in the Run's box (AP-2, threads.md T-3c)", () => {
  it("writes them into the box, the session's working folder, as the harness's project file", () => {
    const box = temporaryDirectory("run-box");
    const digest = writeSessionInstructions("@agentclientprotocol/codex-acp", { path: box });
    expect(fs.readFileSync(path.join(box, "AGENTS.md"), "utf8")).toBe(dmwSessionInstructions);
    expect(digest).toMatch(/^sha256:[0-9a-f]{64}$/);
    expect(writeSessionInstructions("@agentclientprotocol/claude-agent-acp", { path: box })).toBe(digest);
    expect(fs.existsSync(path.join(box, "CLAUDE.md"))).toBe(true);
  });
});

describe("a continued session keeps its setup (AP-6)", () => {
  const live = (agentSetup: "extend" | "dmw_only"): SessionDirectory => ({
    find: (key) => ({ key, routeKind: "agent", routeId: "fake", profileName: "dmw_tools_only", agentSetup, skillServers: [], busy: false }),
    liveSessionKeys: () => [],
    close: () => Promise.resolve(false),
    closeAll: () => Promise.resolve(),
  });
  const admit = (sessions: SessionDirectory, agent_setup: "extend" | "dmw_only") =>
    admitTurn(turnStartMessage({ agent_session: { mode: "continue", key: "0192f0d0-5555-7000-8000-00000000dddd" }, mcp: null, agent_setup }).payload, {
      configuration: testConfiguration(),
      serverOrigin: parseServerOrigin("https://dmw.example.invalid"),
      sessions,
      agentIsReady: () => true,
      agentSlotAvailable: true,
    });

  it("continues with the same setup and needs a new session for DMW only", () => {
    expect(admit(live("extend"), "extend")).toEqual({ kind: "accept" });
    expect(admit(live("extend"), "dmw_only")).toMatchObject({ kind: "reject", code: "agent_session_unavailable" });
  });
});
