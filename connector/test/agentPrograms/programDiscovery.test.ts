import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { installedProgramPath } from "../../src/agentPrograms/agentPrograms.js";
import { agentProgramOf, claudeAdapter, codexAdapter, type AgentProgram } from "../../src/config/agentCatalogue.js";
import type { AgentConfiguration } from "../../src/config/generated/connectorConfiguration.js";
import { parseConfiguration } from "../../src/config/loadConfiguration.js";
import { temporaryDirectory } from "../support/fixtures.js";

/**
 * Finding the person's own Claude Code and Codex (F117; Johannes, 4 Nov: "my users report it
 * does not find their local codex (ChatGPT app) or claude (Claude Code)"). Each layout is one
 * installer's, on a simulated PC: a PATH without the program, as a connector started from the
 * desktop or at sign-in gets, and the folders that installer writes.
 */

function agentFrom(...lines: string[]): AgentConfiguration {
  const agent = parseConfiguration(["[agents.a]", ...lines, ""].join("\n"), "t.toml").agents["a"];
  if (agent === undefined) throw new Error("no agent");
  return agent;
}

function programOf(agent: AgentConfiguration): AgentProgram {
  const found = agentProgramOf(agent);
  if (found === null) throw new Error("no program");
  return found;
}

const claude = agentFrom(`adapter = "${claudeAdapter}"`, `profile = "dedicated"`, `program = "own"`);
const codex = agentFrom(`adapter = "${codexAdapter}"`, `profile = "dedicated"`, `program = "own"`);

/** A file standing in for the program at `relative` under `base`; its folders are made. */
function programAt(base: string, ...relative: string[]): string {
  const file = path.join(base, ...relative);
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, "a fictional program");
  return file;
}

/**
 * A Windows user's folders under one fictional home, with a PATH that has none of the programs.
 * PATHEXT in lower case, so a test host whose file names are case-sensitive finds the files too.
 */
function windowsUser(home: string): NodeJS.ProcessEnv {
  return {
    PATH: temporaryDirectory("empty-path"),
    PATHEXT: ".com;.exe;.bat;.cmd",
    USERPROFILE: home,
    APPDATA: path.join(home, "AppData", "Roaming"),
    LOCALAPPDATA: path.join(home, "AppData", "Local"),
  };
}

function foundOnWindows(agent: AgentConfiguration, home: string, environment: NodeJS.ProcessEnv = windowsUser(home)): string | null {
  return installedProgramPath(agent, programOf(agent), environment, "win32");
}

describe("the person's own Claude Code and Codex on Windows, wherever their installer put them", () => {
  // Each: the installer, the agent, the file it writes under the user's folder, and the source.
  const layouts: readonly (readonly [string, AgentConfiguration, readonly string[]])[] = [
    // code.claude.com/docs/en/setup: the native installer (install.ps1, install.cmd).
    ["Claude Code's native installer", claude, [".local", "bin", "claude.exe"]],
    // npm's global prefix on Windows: `npm install -g @anthropic-ai/claude-code`.
    ["npm", claude, ["AppData", "Roaming", "npm", "claude.cmd"]],
    // The Claude desktop app from the Microsoft Store downloads Claude Code for its Code tab
    // into its own, virtualised %APPDATA% (seen on a PC, 4 Nov: Claude 2.37337.1.0).
    ["the Claude app (Store package)", claude, ["AppData", "Local", "Packages", "Claude_pzs8sxrjxfjjc", "LocalCache", "Roaming", "Claude", "claude-code", "2.1.295", "d2e29494ec83", "claude.exe"]],
    // The same app installed outside the Store writes the real %APPDATA%.
    ["the Claude app", claude, ["AppData", "Roaming", "Claude", "claude-code", "2.1.295", "d2e29494ec83", "claude.exe"]],
    // npm: `npm i -g @openai/codex`.
    ["npm", codex, ["AppData", "Roaming", "npm", "codex.cmd"]],
    // The ChatGPT app (Store package OpenAI.Codex, which carries Codex) keeps its codex.exe
    // there (seen on a PC, 4 Nov: 26.1027.3384.0, codex-cli 0.166.0-alpha.5.1).
    ["the ChatGPT app", codex, ["AppData", "Local", "OpenAI", "Codex", "bin", "22cfb1d302613eae", "codex.exe"]],
  ];

  it.each(layouts)("finds the install of %s", (_installer, agent, relative) => {
    const home = temporaryDirectory("windows-home");
    const program = programAt(home, ...relative);
    expect(foundOnWindows(agent, home)).toBe(program);
  });

  it("takes the Claude app's Claude Code it downloaded last", () => {
    const home = temporaryDirectory("windows-home-versions");
    const versions = ["AppData", "Roaming", "Claude", "claude-code"];
    const older = programAt(home, ...versions, "2.1.99", "aaaa", "claude.exe");
    const newer = programAt(home, ...versions, "2.1.295", "bbbb", "claude.exe");
    fs.utimesSync(path.join(home, ...versions, "2.1.99"), new Date("2026-10-01"), new Date("2026-10-01"));
    fs.utimesSync(path.join(home, ...versions, "2.1.295"), new Date("2026-11-01"), new Date("2026-11-01"));
    expect(foundOnWindows(claude, home)).toBe(newer);
    fs.utimesSync(path.join(home, ...versions, "2.1.99"), new Date("2026-11-02"), new Date("2026-11-02"));
    expect(foundOnWindows(claude, home)).toBe(older);
  });

  it("never takes the Claude app itself for Claude Code", () => {
    const home = temporaryDirectory("windows-home-app");
    // The app's own claude.exe, as its classic installer puts it; a different program.
    programAt(home, "AppData", "Local", "AnthropicClaude", "app-1.0.0", "claude.exe");
    expect(foundOnWindows(claude, home)).toBeNull();
  });

  it("takes the PATH's program first, and the one the PC owner chose over both", () => {
    const home = temporaryDirectory("windows-home-path");
    programAt(home, ".local", "bin", "claude.exe");
    const onPath = programAt(temporaryDirectory("on-path"), "claude.cmd");
    const environment = { ...windowsUser(home), PATH: path.dirname(onPath) };
    expect(foundOnWindows(claude, home, environment)).toBe(onPath);
    const chosen = programAt(temporaryDirectory("chosen"), "claude.exe");
    expect(foundOnWindows({ ...claude, env: { CLAUDE_CODE_EXECUTABLE: chosen } }, home, environment)).toBe(chosen);
  });
});
