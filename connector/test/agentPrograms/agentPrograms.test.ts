import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { bundledOfferOf, checkAgentProgram, programFingerprint, agentProgramLine, versionIn } from "../../src/agentPrograms/agentPrograms.js";
import { bundledProgramOf, managedProgramsFolder } from "../../src/agentPrograms/bundledPrograms.js";
import { agentProgramOf, claudeAdapter, type AgentProgram } from "../../src/config/agentCatalogue.js";
import type { AgentConfiguration } from "../../src/config/generated/connectorConfiguration.js";
import { parseConfiguration } from "../../src/config/loadConfiguration.js";
import { dataDirectoryVariable } from "../../src/config/paths.js";
import { adapterEnvironment, resolveAdapter } from "../../src/routes/acp/adapterLaunch.js";
import { temporaryDirectory } from "../support/fixtures.js";

/** An installed package's manifest; some packages export no `./package.json` to resolve. */
function manifestOf(name: string): Record<string, unknown> {
  return JSON.parse(fs.readFileSync(path.resolve("node_modules", name, "package.json"), "utf8")) as Record<string, unknown>;
}

function agentFrom(...lines: string[]): AgentConfiguration {
  const agent = parseConfiguration(["[agents.a]", ...lines, ""].join("\n"), "t.toml").agents["a"];
  if (agent === undefined) throw new Error("no agent");
  return agent;
}

function programOf(agent: Pick<AgentConfiguration, "adapter" | "command">): AgentProgram {
  const found = agentProgramOf(agent);
  if (found === null) throw new Error("no program");
  return found;
}

const claudeAgent = agentFrom(`adapter = "${claudeAdapter}"`, `profile = "dedicated"`);
const ownClaudeAgent = agentFrom(`adapter = "${claudeAdapter}"`, `profile = "dedicated"`, `program = "own"`);

describe("the agent programs: bundled or the person's own (Johannes, 27 Oct)", () => {

  it("reads versions as the programs print them", () => {
    expect(versionIn("2.1.311 (Claude Code)")).toBe("2.1.311");
    expect(versionIn("codex-cli 0.164.0\n")).toBe("0.164.0");
    expect(versionIn("no version here")).toBeNull();
  });

  it("says in one line only that a program is missing, by the choice; never flags a version", () => {
    const claude = programOf({ adapter: claudeAdapter });
    const missing = { kind: "missing", program: claude, installed: null } as const;
    expect(agentProgramLine({ ...missing, choice: "own", bundled: null })).toBe(`Claude Code is not installed on this PC. Install it from ${claude.installUrl}, then check again.`);
    expect(agentProgramLine({ ...missing, choice: "bundled", bundled: { version: "0.3.300", present: false, downloadable: true } })).toBe("The bundled Claude Code 0.3.300 is not downloaded yet.");
    expect(agentProgramLine({ ...missing, choice: "bundled", bundled: null })).toBe("DMW has no bundled Claude Code for this system. Use your own install.");
    const found = { ...missing, kind: "found", choice: "own", bundled: null, path: "claude", identity: null, ownership: "user" } as const;
    expect(agentProgramLine({ ...found, version: "99.0.0" })).toBeNull();
    expect(agentProgramLine(null)).toBeNull();
  });

  it("runs the bundled program by default and the person's own when they choose it; an owner's own command has no known program", async () => {
    const empty = temporaryDirectory("no-agent-programs");
    const withoutPrograms = { PATH: empty, Path: empty };
    // Not the test host's own root, whose Homebrew may hold a real Claude Code.
    const fictionalRoot = temporaryDirectory("fictional-root");
    // From source, the bundled program is the one the adapter's pinned dependency installed.
    const bundled = await checkAgentProgram(claudeAgent, empty, withoutPrograms, fictionalRoot);
    expect(bundled).toMatchObject({ kind: "found", choice: "bundled", ownership: "managed", bundled: { present: true, downloadable: false }, installed: null });
    expect(bundled?.kind === "found" ? bundled.path : "").toContain(path.join("node_modules", "@anthropic-ai"));
    expect(await checkAgentProgram(ownClaudeAgent, empty, withoutPrograms, fictionalRoot)).toMatchObject({ kind: "missing", choice: "own", installed: null });

    const named = path.join(empty, "claude.exe");
    const atNamed = { ...ownClaudeAgent, env: { CLAUDE_CODE_EXECUTABLE: named } };
    expect(await checkAgentProgram(atNamed, empty, withoutPrograms)).toMatchObject({ kind: "found", path: named, identity: null, version: null, ownership: "user" });
    expect(await checkAgentProgram(agentFrom(`command = ["my-acp"]`, `profile = "user"`), empty, withoutPrograms)).toBeNull();
  });

  it("knows the executable that runs and notices when it is replaced (report §4)", () => {
    const dataDirectory = temporaryDirectory("agent-program-identity");
    const userProgram = path.join(temporaryDirectory("user-install"), "claude.exe");
    fs.writeFileSync(userProgram, "not a real program");
    const atUser = { ...ownClaudeAgent, env: { CLAUDE_CODE_EXECUTABLE: userProgram } };
    const before = programFingerprint(atUser, dataDirectory, {});
    fs.writeFileSync(userProgram, "an updated program, replaced in place");
    expect(programFingerprint(atUser, dataDirectory, {})).not.toBe(before);
    fs.rmSync(userProgram);
    expect(programFingerprint(atUser, dataDirectory, {})).toMatch(/^unreadable /);
  });

  it("takes the bundled program for this system from the lockfile, and a packaged connector's from its own folder", () => {
    const claude = programOf({ adapter: claudeAdapter });
    const entry = (os: string, cpu: string, extra: object = {}) => ({ version: "1.0.0", resolved: `https://registry.example/${os}-${cpu}.tgz`, integrity: "sha512-x", os: [os], cpu: [cpu], ...extra });
    const lock = {
      root: "/fictional/connector",
      packages: {
        "node_modules/@anthropic-ai/claude-agent-sdk": { version: "1.0.0", optionalDependencies: { "@anthropic-ai/claude-agent-sdk-linux-x64": "1.0.0", "@anthropic-ai/claude-agent-sdk-linux-x64-musl": "1.0.0", "@anthropic-ai/claude-agent-sdk-win32-x64": "1.0.0" } },
        // As Codex's platform packages are versioned (`0.160.1-linux-x64`).
        "node_modules/@anthropic-ai/claude-agent-sdk-linux-x64": entry("linux", "x64", { version: "1.0.0-linux-x64" }),
        "node_modules/@anthropic-ai/claude-agent-sdk-linux-x64-musl": entry("linux", "x64", { libc: ["musl"] }),
        "node_modules/@anthropic-ai/claude-agent-sdk-win32-x64": entry("win32", "x64"),
      },
    };
    const fromSource = bundledProgramOf(claude, "/data", lock, { platform: "linux", arch: "x64", packaged: false });
    expect(fromSource).toMatchObject({ packageName: "@anthropic-ai/claude-agent-sdk-linux-x64", tarballUrl: "https://registry.example/linux-x64.tgz" });
    // Spec: the tested version a PC reports and offers is the program's own release version (walk of 19 Nov:
    // Codex offered none, its platform package's `0.160.1-linux-x64` being no release version).
    expect(fromSource === null ? null : bundledOfferOf(fromSource, "/data").version).toBe("1.0.0");
    expect(fromSource?.folder).toBe(path.join("/fictional/connector", "node_modules/@anthropic-ai/claude-agent-sdk-linux-x64"));
    const packaged = bundledProgramOf(claude, "/data", lock, { platform: "win32", arch: "x64", packaged: true });
    expect(packaged?.folder).toBe(path.join(managedProgramsFolder("/data"), "anthropic-ai-claude-agent-sdk-win32-x64-1.0.0", "package"));
    expect(bundledProgramOf(claude, "/data", lock, { platform: "darwin", arch: "arm64", packaged: true })).toBeNull();
    expect(bundledProgramOf(programOf({ command: ["opencode", "acp"] }), "/data", lock)).toBeNull();
  });

  it("points the adapter at exactly the chosen program: a path in env names the person's own only", () => {
    const dataDirectory = temporaryDirectory("chosen-program");
    const own = path.join(temporaryDirectory("own-install"), "claude.exe");
    const named = { env: { CLAUDE_CODE_EXECUTABLE: own } };
    const bundled = adapterEnvironment("claude-code", { ...claudeAgent, ...named }, dataDirectory, "dmw_only", {})["CLAUDE_CODE_EXECUTABLE"];
    expect(bundled).toContain(path.join("node_modules", "@anthropic-ai"));
    expect(adapterEnvironment("claude-code", { ...ownClaudeAgent, ...named }, dataDirectory, "dmw_only", {})["CLAUDE_CODE_EXECUTABLE"]).toBe(own);
    // hands a carried adapter the connector's own data folder, so a test connector's adapters unpack there.
    {
      const dataDirectory = temporaryDirectory("adapter-data-folder");
      const environment = adapterEnvironment("claude-code", { ...claudeAgent, env: { CLAUDE_CODE_EXECUTABLE: process.execPath } }, dataDirectory, "dmw_only", {});
      expect(environment[dataDirectoryVariable]).toBe(dataDirectory);
    }
  });

  it("starts a carried adapter as the connector itself, and refuses one it does not carry or whose own program is missing", () => {
    const dataDirectory = temporaryDirectory("adapter-resolution");
    const resolved = resolveAdapter({ ...claudeAgent, env: { CLAUDE_CODE_EXECUTABLE: process.execPath } }, dataDirectory);
    expect(resolved).toMatchObject({ kind: "resolved", adapter: { package: claudeAdapter, version: manifestOf(claudeAdapter)["version"] } });
    if (resolved.kind === "resolved") expect(resolved.launchCommand.slice(-2)).toEqual(["__adapter", claudeAdapter]);
    expect(resolveAdapter({ ...claudeAgent, adapter: "some-other-adapter" }, dataDirectory)).toMatchObject({ kind: "not_installed" });
  });
});
