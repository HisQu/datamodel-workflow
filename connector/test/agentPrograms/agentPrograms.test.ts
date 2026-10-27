import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { agentProgramLine, checkAgentProgram, versionIn } from "../../src/agentPrograms/agentPrograms.js";
import { agentProgramOf, claudeAdapter, type AgentProgram } from "../../src/config/agentCatalogue.js";
import type { AgentConfiguration } from "../../src/config/generated/connectorConfiguration.js";
import { parseConfiguration } from "../../src/config/loadConfiguration.js";
import { resolveAdapter } from "../../src/routes/acp/adapterLaunch.js";
import { temporaryDirectory } from "../support/fixtures.js";

/** An installed package's manifest; some packages export no `./package.json` to resolve. */
function manifestOf(name: string): Record<string, unknown> {
  return JSON.parse(fs.readFileSync(path.resolve("node_modules", name, "package.json"), "utf8")) as Record<string, unknown>;
}

function agentFrom(table: string): AgentConfiguration {
  const agent = parseConfiguration(`[agents.a]
${table}
`, "t.toml").agents["a"];
  if (agent === undefined) throw new Error("no agent");
  return agent;
}

function programOf(agent: Pick<AgentConfiguration, "adapter" | "command">): AgentProgram {
  const found = agentProgramOf(agent);
  if (found === null) throw new Error("no program");
  return found;
}

const claudeAgent = agentFrom(`adapter = "${claudeAdapter}"
profile = "dedicated"`);

describe("the person's own agent programs (O-3)", () => {
  it("reads versions as the programs print them", () => {
    expect(versionIn("2.1.311 (Claude Code)")).toBe("2.1.311");
    expect(versionIn("codex-cli 0.164.0\n")).toBe("0.164.0");
    expect(versionIn("no version here")).toBeNull();
  });

  it("says in one line only that a program is missing, with its official install page; never flags a version", () => {
    const claude = programOf({ adapter: claudeAdapter });
    expect(agentProgramLine({ kind: "missing", program: claude })).toBe(`Claude Code is not installed on this PC. Install it from ${claude.installUrl}, then check again.`);
    expect(agentProgramLine({ kind: "found", program: claude, path: "claude", version: "99.0.0" })).toBeNull();
    expect(agentProgramLine({ kind: "found", program: claude, path: "claude", version: null })).toBeNull();
    expect(agentProgramLine(null)).toBeNull();
  });

  it("finds the program on PATH or where the owner named it; an owner's own command has no known program", async () => {
    const empty = temporaryDirectory("no-agent-programs");
    const withoutPrograms = { PATH: empty, Path: empty };
    expect(await checkAgentProgram(claudeAgent, withoutPrograms)).toEqual({ kind: "missing", program: programOf(claudeAgent) });
    const named = path.join(empty, "claude.exe");
    expect(await checkAgentProgram({ ...claudeAgent, env: { CLAUDE_CODE_EXECUTABLE: named } }, withoutPrograms)).toMatchObject({ kind: "found", path: named, version: null });
    expect(await checkAgentProgram(agentFrom(`command = ["my-acp"]
profile = "user"`), withoutPrograms)).toBeNull();
  });

  it("starts a carried adapter as the connector itself, and refuses one it does not carry", () => {
    const resolved = resolveAdapter({ ...claudeAgent, env: { CLAUDE_CODE_EXECUTABLE: process.execPath } });
    expect(resolved).toMatchObject({ kind: "resolved", adapter: { package: claudeAdapter, version: manifestOf(claudeAdapter)["version"] } });
    if (resolved.kind === "resolved") expect(resolved.launchCommand.slice(-2)).toEqual(["__adapter", claudeAdapter]);
    expect(resolveAdapter({ ...claudeAgent, adapter: "some-other-adapter" })).toMatchObject({ kind: "not_installed" });
  });
});
