import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { agentProgramLine, checkAgentProgram, managedProgramsFolder, programFingerprint, versionIn } from "../../src/agentPrograms/agentPrograms.js";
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

describe("the person's own agent programs (O-3)", () => {
  it("reads versions as the programs print them", () => {
    expect(versionIn("2.1.311 (Claude Code)")).toBe("2.1.311");
    expect(versionIn("codex-cli 0.164.0\n")).toBe("0.164.0");
    expect(versionIn("no version here")).toBeNull();
  });

  it("says in one line only that a program is missing, with its official install page; never flags a version", () => {
    const claude = programOf({ adapter: claudeAdapter });
    expect(agentProgramLine({ kind: "missing", program: claude })).toBe(`Claude Code is not installed on this PC. Install it from ${claude.installUrl}, then check again.`);
    const found = { kind: "found", program: claude, path: "claude", identity: null, ownership: "user" } as const;
    expect(agentProgramLine({ ...found, version: "99.0.0" })).toBeNull();
    expect(agentProgramLine({ ...found, version: null })).toBeNull();
    expect(agentProgramLine(null)).toBeNull();
  });

  it("finds the program on PATH or where the owner named it; an owner's own command has no known program", async () => {
    const empty = temporaryDirectory("no-agent-programs");
    const withoutPrograms = { PATH: empty, Path: empty };
    expect(await checkAgentProgram(claudeAgent, empty, withoutPrograms)).toEqual({ kind: "missing", program: programOf(claudeAgent) });
    const named = path.join(empty, "claude.exe");
    const atNamed = { ...claudeAgent, env: { CLAUDE_CODE_EXECUTABLE: named } };
    expect(await checkAgentProgram(atNamed, empty, withoutPrograms)).toMatchObject({ kind: "found", path: named, identity: null, version: null });
    expect(await checkAgentProgram(agentFrom(`command = ["my-acp"]`, `profile = "user"`), empty, withoutPrograms)).toBeNull();
  });

  it("knows the executable that runs and who updates it, and notices when it is replaced (report §4)", async () => {
    const dataDirectory = temporaryDirectory("agent-program-identity");
    const userProgram = path.join(temporaryDirectory("user-install"), "claude.exe");
    const managedProgram = path.join(managedProgramsFolder(dataDirectory), "claude-code", "claude.exe");
    fs.mkdirSync(path.dirname(managedProgram), { recursive: true });
    for (const file of [userProgram, managedProgram]) fs.writeFileSync(file, "not a real program");
    const atUser = { ...claudeAgent, env: { CLAUDE_CODE_EXECUTABLE: userProgram } };
    expect(await checkAgentProgram(atUser, dataDirectory, {})).toMatchObject({ kind: "found", ownership: "user", identity: { realPath: fs.realpathSync(userProgram), size: 18 } });
    const atManaged = { ...claudeAgent, env: { CLAUDE_CODE_EXECUTABLE: managedProgram } };
    expect(await checkAgentProgram(atManaged, dataDirectory, {})).toMatchObject({ ownership: "managed" });

    const before = programFingerprint(atUser, {});
    fs.writeFileSync(userProgram, "an updated program, replaced in place");
    expect(programFingerprint(atUser, {})).not.toBe(before);
    fs.rmSync(userProgram);
    expect(programFingerprint(atUser, {})).toMatch(/^unreadable /);
  });

  it("hands a carried adapter the connector's own data folder, so a test connector's adapters unpack there", () => {
    const dataDirectory = temporaryDirectory("adapter-data-folder");
    const environment = adapterEnvironment("claude-code", { ...claudeAgent, env: { CLAUDE_CODE_EXECUTABLE: process.execPath } }, dataDirectory, "dmw_only", {});
    expect(environment[dataDirectoryVariable]).toBe(dataDirectory);
  });

  it("starts a carried adapter as the connector itself, and refuses one it does not carry", () => {
    const resolved = resolveAdapter({ ...claudeAgent, env: { CLAUDE_CODE_EXECUTABLE: process.execPath } });
    expect(resolved).toMatchObject({ kind: "resolved", adapter: { package: claudeAdapter, version: manifestOf(claudeAdapter)["version"] } });
    if (resolved.kind === "resolved") expect(resolved.launchCommand.slice(-2)).toEqual(["__adapter", claudeAdapter]);
    expect(resolveAdapter({ ...claudeAgent, adapter: "some-other-adapter" })).toMatchObject({ kind: "not_installed" });
  });
});
