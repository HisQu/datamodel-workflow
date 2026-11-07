import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { defaultPermissionProfile } from "../../src/config/builtInProfiles.js";
import { parseConfiguration } from "../../src/config/loadConfiguration.js";
import { parseServerOrigin } from "../../src/config/serverOrigin.js";
import { silentLogger } from "../../src/logging/logger.js";
import { adapterEnvironment, agentProfileDirectory, claudeAutoMemoryOffVariable, effectiveAgentSetup } from "../../src/routes/acp/adapterLaunch.js";
import { openAcpSession, PersonalSetupRefusedError } from "../../src/routes/acp/acpSessionOpener.js";
import { resolveAgentTarget } from "../../src/routes/acp/agentTarget.js";
import { claudeMemoryUse, claudeSessionMeta } from "../../src/routes/acp/claudeSessionOptions.js";
import { codexSessionConfig } from "../../src/routes/acp/codexSessionConfig.js";
import { agentSetupRecord, inspectPersonalLayer, personalSetupRefusal, personalSetupRefusalDetail, switchedOff } from "../../src/routes/acp/personalLayer/personalLayerInspector.js";
import { dmwSessionInstructions, writeSessionInstructions } from "../../src/routes/acp/sessionInstructions.js";
import type { SessionDirectory } from "../../src/routes/sessionDirectory.js";
import type { SecretStore } from "../../src/secrets/secretStore.js";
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

/** `memoriesOn: false` leaves Codex's own default (off), for checks that are not about memories. */
function fictionalCodexHome({ memoriesOn = true } = {}): string {
  const folder = temporaryDirectory("fictional-codex");
  write(folder, "AGENTS.md", "# Fictional personal instructions\n");
  write(folder, "config.toml", [
    ...(memoriesOn ? ["[features]", "memories = true", ""] : []),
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

  // The one decision to let it in is `claudeMemoryUse`, applied by the session opener; sign-in and status reads never use it.
  it("starts Claude Code with its auto memory off wherever it starts, opted in or not (AP-4)", () => {
    const data = temporaryDirectory("claude-memory");
    for (const [agentId, setup] of [["claude", "extend"], ["claude-dedicated", "extend"], ["claude-memory", "extend"], ["claude-memory", "dmw_only"]] as const) {
      expect(adapterEnvironment(agentId, agent(agentId), data, setup, {})[claudeAutoMemoryOffVariable]).toBe("1");
    }
  });
});

describe("the personal layer by names and digests only (AP-3)", () => {
  it("lists Claude Code's instructions, skills, servers, plugins and hooks, with no value from the files", () => {
    const folder = fictionalClaudeFolder();
    const facts = required(inspectPersonalLayer(agent("claude"), { CLAUDE_CONFIG_DIR: folder }));
    expect(facts.record).toEqual({
      instruction_files: [{ scope: "user", sha256: expect.stringMatching(/^sha256:[0-9a-f]{64}$/) as string, bytes: 34 }],
      skills: [{ name: "fictional-skill", sha256: expect.stringMatching(/^sha256:/) as string }],
      // `switched_off` is what DMW did; `loaded` stays for servers that don't know it yet (connector-protocol.md:53–55).
      mcp_servers: [{ name: "fictional-mail", loaded: false, switched_off: true }, { name: "fictional-notes", loaded: true, switched_off: false }],
      plugins: [
        { name: "fictional-browser@fictional-market", version: null, loaded: false, switched_off: true },
        { name: "fictional-format@fictional-market", version: null, loaded: true, switched_off: false },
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
    // DMW records what it switched off; a server the user switched off is not part of their setup.
    expect(facts.record.mcp_servers).toEqual([
      { name: "fictional-mail", loaded: false, switched_off: true },
      { name: "fictional-notes", loaded: true, switched_off: false },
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
    expect(facts.record.mcp_servers).toEqual([{ name: "fictional-notes", loaded: true, switched_off: false }]);
  });

  it("records Claude Code's memory as the turn's one decision has it: saving on only when it is let in", () => {
    const folder = fictionalClaudeFolder();
    const recorded = (use: "on" | "off" | "off_server_cannot_record") => required(inspectPersonalLayer(agent("claude-memory"), { CLAUDE_CONFIG_DIR: folder }, undefined, use)).record;
    expect(recorded("on")).toMatchObject({ memory_read: "on", memory_write: "on" });
    expect(recorded("off_server_cannot_record")).toMatchObject({ memory_read: "off", memory_write: "off" });
    expect(recorded("off")).toMatchObject({ memory_read: "off", memory_write: "off" });
  });

  // Spec: AP-4 (Claude Code cannot read its memory without saving notes) and the lead, 7 Nov 09:16: `on` is
  // sent only to a server that agreed `personal_memory_write/1`; elsewhere the memory stays off, never recorded `off` while it writes.
  it("lets Claude Code's own memory in only for the person's own setup, opted in, and with a server that can record it", () => {
    expect(claudeMemoryUse(agent("claude-memory"), "extend", true)).toBe("on");
    expect(claudeMemoryUse(agent("claude-memory"), "extend", false)).toBe("off_server_cannot_record");
    expect(claudeMemoryUse(agent("claude-memory"), "dmw_only", true)).toBe("off");
    expect(claudeMemoryUse(agent("claude"), "extend", true)).toBe("off");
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
});

describe("what the harnesses are told to switch off (AP-4, AP-5)", () => {
  // Live check dmw-c1p9-livecheck-b77fa6d2-1 (7 Nov, codex-acp 2.2.2, Codex 0.160.1): a dotted `mcp_servers.<name>.enabled`
  // is ignored and a nested one is replaced by codex-acp, so no per-server switch is sent; such turns are refused instead.
  it("Codex: switches its memories off and sends no server switch it cannot keep", () => {
    const config = codexSessionConfig(defaultPermissionProfile);
    expect(config.features["memories"]).toBe(false);
    expect(config.memories).toEqual({ generate_memories: false, use_memories: false });
    expect(Object.keys(config).filter((key) => key.startsWith("mcp_servers"))).toEqual([]);
  });

  it("Claude Code: allows only DMW's servers and the ticked ones, denies each unticked one by name too, switches off plugins and keeps memory off", () => {
    const off = { servers: ["fictional-mail"], plugins: ["fictional-browser@fictional-market"] };
    const meta = claudeSessionMeta(agent("claude"), "extend", off, ["dmw", "fictional-skill-server"], "off", "/fictional/session.memory");
    expect(meta.claudeCode.options.managedSettings.allowedMcpServers).toEqual([{ serverName: "dmw" }, { serverName: "fictional-skill-server" }, { serverName: "fictional-notes" }]);
    // A PC with an administrator's managed settings drops `managedSettings`; a denylist holds from every tier (Agent SDK 0.3.300).
    expect(meta.claudeCode.options.settings).toEqual({
      autoMemoryEnabled: false,
      autoMemoryDirectory: "/fictional/session.memory",
      deniedMcpServers: [{ serverName: "fictional-mail" }],
      enabledPlugins: { "fictional-browser@fictional-market": false },
    });
    const dmwOnly = claudeSessionMeta(agent("claude"), "dmw_only", { servers: [], plugins: [] }, ["dmw"], "off", "/fictional/session.memory");
    expect(dmwOnly.claudeCode.options.managedSettings.allowedMcpServers).toEqual([{ serverName: "dmw" }]);
    expect(claudeSessionMeta(agent("claude-memory"), "extend", { servers: [], plugins: [] }, ["dmw"], "on", "/fictional/session.memory").claudeCode.options.settings.autoMemoryEnabled).toBe(true);
  });

  // Live check dmw-c1p9-livecheck-b77fa6d2-1: DMW's own `dmw` wins over a personal server of that name; a denylist
  // naming `dmw` would deny DMW's own too.
  it("Claude Code: never denies one of DMW's own session servers, though a personal server takes its name", () => {
    const meta = claudeSessionMeta(agent("claude"), "extend", { servers: ["dmw", "fictional-mail"], plugins: [] }, ["dmw"], "off", "/fictional/session.memory");
    expect(meta.claudeCode.options.settings.deniedMcpServers).toEqual([{ serverName: "fictional-mail" }]);
  });

  // Spec: agent-profiles.md AP-4; the C1 lead, 7 Nov 10:27: Claude Code lets writes into its auto-memory folder through
  // without asking, whatever its switch says (live check dmw-c1p9-livecheck-d9e5a323-2). While a turn keeps the memory
  // off, in either setup and for either reason, it points the memory at the session's own folder (workingFolders.ts),
  // so the person's real memory folder asks like any other write.
  it("Claude Code: points its auto memory at the session's own folder whenever the turn keeps memory off", () => {
    const none = { servers: [], plugins: [] };
    for (const setup of ["extend", "dmw_only"] as const) {
      for (const memory of ["off", "off_server_cannot_record"] as const) {
        expect(claudeSessionMeta(agent("claude"), setup, none, ["dmw"], memory, "/fictional/session.memory").claudeCode.options.settings.autoMemoryDirectory).toBe("/fictional/session.memory");
      }
    }
    expect(claudeSessionMeta(agent("claude-memory"), "extend", none, ["dmw"], "on", "/fictional/session.memory").claudeCode.options.settings).not.toHaveProperty("autoMemoryDirectory");
  });
});

// Spec: the lead, 7 Nov 09:11 and 09:49, on live check dmw-c1p9-livecheck-b77fa6d2-1 (codex-acp 2.2.2, Codex 0.160.1):
// Codex can't keep a personal server off (a dotted switch is ignored, a nested one replaced), and codex-acp skips DMW's own
// server when the person's config has one of its name. Such a turn is refused before the agent starts, through the turn's
// failure path, naming the servers; never run with a record that says "switched off". Claude Code keeps both (A6 holds).
describe("a Codex turn whose personal setup DMW can't hold to the turn (RGC-1, design note A3)", () => {
  function codexHomeWithServerNamedDmw(): string {
    const folder = temporaryDirectory("fictional-codex-clash");
    write(folder, "config.toml", ["[mcp_servers.dmw]", 'command = "fictional-own-dmw"', ""].join("\n"));
    return folder;
  }

  it("is refused for servers the person did not tick, and for a server with a DMW server's name in either setup", () => {
    const unticked = required(inspectPersonalLayer(agent("codex"), { CODEX_HOME: fictionalCodexHome({ memoriesOn: false }) }));
    expect(personalSetupRefusal("codex", agent("codex"),unticked, "extend", ["dmw"])).toEqual({ kind: "unticked_servers", servers: ["fictional-mail"] });
    const clash = required(inspectPersonalLayer(agent("codex"), { CODEX_HOME: codexHomeWithServerNamedDmw() }));
    expect(personalSetupRefusal("codex", agent("codex"),clash, "extend", ["dmw", "fictional-skill-server"])).toEqual({ kind: "server_name_clash", servers: ["dmw"] });
  });

  // Spec: the lead, 7 Nov 10:01: DMW only has no other fallback, so the refusal says exactly what to remove, and where.
  it("is refused for DMW only while DMW's own Codex profile holds MCP servers, naming each and the file they are in", () => {
    const dedicated = required(inspectPersonalLayer(agent("codex"), { CODEX_HOME: fictionalCodexHome({ memoriesOn: false }) }));
    expect(personalSetupRefusal("codex", agent("codex"),dedicated, "dmw_only", ["dmw"])).toEqual({ kind: "dedicated_profile_servers", servers: ["fictional-mail", "fictional-notes"], file: "agent-profiles/codex/config.toml" });
    const empty = temporaryDirectory("fictional-codex-empty");
    write(empty, "config.toml", "");
    expect(personalSetupRefusal("codex", agent("codex"),required(inspectPersonalLayer(agent("codex"), { CODEX_HOME: empty })), "dmw_only", ["dmw"])).toBeNull();
  });

  it("is not refused when every personal server is ticked, nor for Claude Code, which keeps both", () => {
    const ticked = parseConfiguration(`[agents.codex]\nadapter = "@agentclientprotocol/codex-acp"\nprofile = "user"\npersonal_servers = ["fictional-notes", "fictional-mail"]\n`, "ticked.toml");
    const facts = required(inspectPersonalLayer(required(ticked.agents["codex"]), { CODEX_HOME: fictionalCodexHome({ memoriesOn: false }) }));
    expect(personalSetupRefusal("codex", required(ticked.agents["codex"]), facts, "extend", ["dmw"])).toBeNull();
    const claude = required(inspectPersonalLayer(agent("claude"), { CLAUDE_CONFIG_DIR: fictionalClaudeFolder() }));
    expect(personalSetupRefusal("claude", agent("claude"), claude, "extend", ["fictional-notes"])).toBeNull();
    expect(personalSetupRefusal("codex", agent("codex"),null, "extend", ["dmw"])).toBeNull();
  });

  it("refuses the turn before the agent starts, naming the servers and keeping what the turn would have run with", async () => {
    const owned = parseConfiguration(`[agents.codex]\nprofile = "user"\nprogram = "own"\n\n[agents.codex.env]\nCODEX_PATH = "/fictional/codex"\n`, "clash.toml");
    const data = temporaryDirectory("clash-data");
    const resolved = resolveAgentTarget("codex", required(owned.agents["codex"]), "extend", data, { CODEX_HOME: codexHomeWithServerNamedDmw() });
    if (resolved.kind !== "resolved") throw new Error(resolved.reason);
    const turn = turnStartMessage({ agent_setup: "extend" }).payload;
    const opening = openAcpSession(turn, resolved.target, { key: resolved.target.scopeKey, generation: 0 }, {
      configuration: owned,
      dataDirectory: data,
      connectorVersion: "0.0.0-test",
      mcpBridge: { command: "fictional-bridge", args: [] },
      skillServerKeys: { read: () => null } as unknown as SecretStore,
      logger: silentLogger,
      recordsPersonalMemoryWrite: () => false,
    });
    await expect(opening).rejects.toBeInstanceOf(PersonalSetupRefusedError);
    await expect(opening).rejects.toMatchObject({ refusal: { kind: "server_name_clash", servers: ["dmw"] }, agentSetup: { setup: "extend" } });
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

  // The fictional home also holds an unticked server and, for DMW only, servers in DMW's own profile: memories come first.
  it("is refused in either setup, naming where the key is", () => {
    const on = required(inspectPersonalLayer(agent("codex"), { CODEX_HOME: fictionalCodexHome() }));
    expect(personalSetupRefusal("codex", agent("codex"), on, "extend", ["dmw"])).toEqual({ kind: "memories_on", file: null });
    expect(personalSetupRefusal("codex", agent("codex"), on, "dmw_only", ["dmw"])).toEqual({ kind: "memories_on", file: "agent-profiles/codex/config.toml" });
  });

  it("is not refused with Codex's default or memories off, nor for Claude Code", () => {
    for (const features of ["", "[features]\nmemories = false\n"]) {
      const facts = required(inspectPersonalLayer(agent("codex"), { CODEX_HOME: codexHomeWith(features) }));
      expect(personalSetupRefusal("codex", agent("codex"), facts, "extend", ["dmw"])).toBeNull();
    }
    const claude = required(inspectPersonalLayer(agent("claude"), { CLAUDE_CONFIG_DIR: fictionalClaudeFolder() }));
    expect(personalSetupRefusal("claude", agent("claude"), claude, "extend", ["dmw"])).toBeNull();
    expect(personalSetupRefusal("codex", agent("codex"), null, "extend", ["dmw"])).toBeNull();
  });

  it("tells the person the key to change, or to run DMW only", () => {
    expect(personalSetupRefusalDetail({ kind: "memories_on", file: null })).toMatch(/memories = false.*\[features\].*DMW only/s);
    expect(personalSetupRefusalDetail({ kind: "memories_on", file: "agent-profiles/codex/config.toml" })).toMatch(/memories = false.*\[features\].*agent-profiles\/codex\/config\.toml/s);
  });

  it("refuses the turn before the agent starts, keeping what it would have run with", async () => {
    const owned = parseConfiguration(`[agents.codex]\nprofile = "user"\nprogram = "own"\n\n[agents.codex.env]\nCODEX_PATH = "/fictional/codex"\n`, "memories.toml");
    const data = temporaryDirectory("memories-data");
    const resolved = resolveAgentTarget("codex", required(owned.agents["codex"]), "extend", data, { CODEX_HOME: codexHomeWith("[features]\nmemories = true\n") });
    if (resolved.kind !== "resolved") throw new Error(resolved.reason);
    const opening = openAcpSession(turnStartMessage({ agent_setup: "extend" }).payload, resolved.target, { key: resolved.target.scopeKey, generation: 0 }, {
      configuration: owned,
      dataDirectory: data,
      connectorVersion: "0.0.0-test",
      mcpBridge: { command: "fictional-bridge", args: [] },
      skillServerKeys: { read: () => null } as unknown as SecretStore,
      logger: silentLogger,
      recordsPersonalMemoryWrite: () => false,
    });
    await expect(opening).rejects.toBeInstanceOf(PersonalSetupRefusedError);
    await expect(opening).rejects.toMatchObject({ refusal: { kind: "memories_on", file: null }, agentSetup: { setup: "extend" } });
  });
});

describe("DMW's instructions in the session folder (AP-2)", () => {
  it("writes them into a temporary session folder and never into a named workspace", () => {
    const session = temporaryDirectory("session-folder");
    const digest = writeSessionInstructions("@agentclientprotocol/codex-acp", { path: session, temporary: true, memoryRedirect: `${session}.memory` });
    expect(fs.readFileSync(path.join(session, "AGENTS.md"), "utf8")).toBe(dmwSessionInstructions);
    expect(digest).toMatch(/^sha256:[0-9a-f]{64}$/);
    const workspace = temporaryDirectory("named-workspace");
    expect(writeSessionInstructions("@agentclientprotocol/claude-agent-acp", { path: workspace, temporary: false, memoryRedirect: `${session}-named.memory` })).toBeNull();
    expect(fs.readdirSync(workspace)).toEqual([]);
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
