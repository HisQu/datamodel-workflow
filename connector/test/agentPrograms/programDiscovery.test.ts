import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { chosenProgramPath, installedProgramPath } from "../../src/agentPrograms/agentPrograms.js";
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
    // The same app installed outside the Store writes the real %APPDATA%, in older versions
    // without the build folder (anthropics/claude-code#62690).
    ["the Claude app", claude, ["AppData", "Roaming", "Claude", "claude-code", "2.1.295", "d2e29494ec83", "claude.exe"]],
    ["an older Claude app", claude, ["AppData", "Roaming", "Claude", "claude-code", "2.1.101", "claude.exe"]],
    // Newer Store versions move the app's data (anthropics/claude-code#103068; the folder is on a PC, 4 Nov).
    ["the Claude app (moved data)", claude, ["AppData", "Local", "Claude-Data", "claude_pzs8sxrjxfjjc", "claude-code", "2.1.318", "a1b2c3d4e5f6", "claude.exe"]],
    // WinGet's portable link (winget-pkgs Anthropic.ClaudeCode; winget-cli PortableInstaller.cpp).
    ["WinGet's Claude Code", claude, ["AppData", "Local", "Microsoft", "WinGet", "Links", "claude.exe"]],
    // npm: `npm i -g @openai/codex`.
    ["npm", codex, ["AppData", "Roaming", "npm", "codex.cmd"]],
    // WinGet's portable link (winget-pkgs OpenAI.Codex).
    ["WinGet's Codex", codex, ["AppData", "Local", "Microsoft", "WinGet", "Links", "codex.exe"]],
    // Codex's own install.ps1 (openai/codex scripts/install/install.ps1).
    ["Codex's installer on Windows", codex, ["AppData", "Local", "Programs", "OpenAI", "Codex", "bin", "codex.exe"]],
    // The ChatGPT app (Store package OpenAI.Codex, which carries Codex) keeps its codex.exe
    // there (seen on a PC, 4 Nov: 26.1027.3384.0, codex-cli 0.166.0-alpha.5.1), older
    // versions without the build folder (openai/codex#43162).
    ["the ChatGPT app", codex, ["AppData", "Local", "OpenAI", "Codex", "bin", "22cfb1d302613eae", "codex.exe"]],
    ["an older ChatGPT app", codex, ["AppData", "Local", "OpenAI", "Codex", "bin", "codex.exe"]],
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

  it("never takes an app's own executable for the program, nor the command in a folder an install doesn't use", () => {
    const home = temporaryDirectory("windows-home-others");
    programAt(home, "AppData", "Local", "Microsoft", "WinGet", "Packages", "OpenAI.Codex_Microsoft.Winget.Source_8wekyb3d8bbwe", "codex-x86_64-pc-windows-msvc.exe");
    programAt(home, "AppData", "Local", "OpenAI", "Codex", "bin", "22cfb1d302613eae", "codex-command-runner.exe");
    expect(foundOnWindows(codex, home)).toBeNull();
    // never takes the Claude app itself for Claude Code.
    {
      const home = temporaryDirectory("windows-home-app");
      // The app's own claude.exe, as its classic installer puts it; a different program.
      programAt(home, "AppData", "Local", "AnthropicClaude", "app-1.0.0", "claude.exe");
      expect(foundOnWindows(claude, home)).toBeNull();
    }
  });

  it("takes the native program npm's command script only forwards to, which the Claude adapter can start and the script can't (4 Nov)", () => {
    // npm writes claude.cmd from its package's `bin`, "claude": "bin/claude.exe" (seen 4 Nov,
    // @anthropic-ai/claude-code 2.1.318); the Agent SDK starts its program without a shell,
    // which Node refuses for a .cmd (spawn EINVAL).
    const home = temporaryDirectory("windows-home-npm");
    const npm = ["AppData", "Roaming", "npm"];
    programAt(home, ...npm, "claude.cmd");
    const claudePackage = [...npm, "node_modules", "@anthropic-ai", "claude-code"];
    programAt(home, ...claudePackage, "package.json");
    fs.writeFileSync(path.join(home, ...claudePackage, "package.json"), JSON.stringify({ name: "@anthropic-ai/claude-code", bin: { claude: "bin/claude.exe" } }));
    const native = programAt(home, ...claudePackage, "bin", "claude.exe");
    expect(foundOnWindows(claude, home)).toBe(native);
    // The same where npm's folder is on PATH.
    expect(foundOnWindows(claude, home, { ...windowsUser(home), PATH: path.join(home, ...npm) })).toBe(native);

    // Codex's `bin` is a Node script: its command script stays, which the Codex adapter starts.
    const codexScript = programAt(home, ...npm, "codex.cmd");
    const codexPackage = [...npm, "node_modules", "@openai", "codex"];
    programAt(home, ...codexPackage, "bin", "codex.js");
    fs.writeFileSync(path.join(home, ...codexPackage, "package.json"), JSON.stringify({ name: "@openai/codex", bin: { codex: "bin/codex.js" } }));
    expect(foundOnWindows(codex, home)).toBe(codexScript);
  });

  it("takes as the owner's choice only a program the adapter can start: an .exe, not a command script", () => {
    const folder = temporaryDirectory("chosen-on-windows");
    const exe = programAt(folder, "claude.exe");
    expect(chosenProgramPath(programOf(claude), exe, "win32")).toBe(exe);
    expect(chosenProgramPath(programOf(claude), programAt(folder, "claude.cmd"), "win32")).toBeNull();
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

describe("the person's own Claude Code and Codex on macOS and Linux, wherever their installer put them", () => {
  // Each: the installer, the agent, the platform, and the file it writes under the user's home
  // (`~`) or the file system's root (`/`); a fictional folder stands in for each.
  const layouts: readonly (readonly [string, AgentConfiguration, NodeJS.Platform, "~" | "/", readonly string[]])[] = [
    // code.claude.com/docs/en/setup: the native installer (install.sh).
    ["Claude Code's native installer on macOS", claude, "darwin", "~", [".local", "bin", "claude"]],
    ["Claude Code's native installer on Linux", claude, "linux", "~", [".local", "bin", "claude"]],
    // Homebrew's cask links into its prefix (homebrew-cask claude-code.rb, codex.rb; docs.brew.sh/Installation).
    ["Homebrew on an Apple silicon Mac", claude, "darwin", "/", ["opt", "homebrew", "bin", "claude"]],
    ["Homebrew on Linux", codex, "linux", "/", ["home", "linuxbrew", ".linuxbrew", "bin", "codex"]],
    // The Claude app's Code tab downloads Claude Code (anthropics/claude-code#90748, #62720).
    ["the Claude app on macOS", claude, "darwin", "~", ["Library", "Application Support", "Claude", "claude-code", "2.1.295", "claude.app", "Contents", "MacOS", "claude"]],
    ["the Claude app on Linux", claude, "linux", "~", [".config", "Claude", "claude-code", "2.1.295", "claude"]],
    // Codex's own install.sh (openai/codex scripts/install/install.sh).
    ["Codex's installer on macOS", codex, "darwin", "~", [".local", "bin", "codex"]],
    // The ChatGPT app carries Codex (help.openai.com 20001276; openai/codex#48214, #49730, #48417).
    ["the ChatGPT app on macOS", codex, "darwin", "/", ["Applications", "ChatGPT.app", "Contents", "Resources", "codex-cli", "bin", "codex"]],
    ["an older Codex app on macOS", codex, "darwin", "/", ["Applications", "Codex.app", "Contents", "Resources", "codex"]],
    ["the ChatGPT app in the user's Applications", codex, "darwin", "~", ["Applications", "ChatGPT.app", "Contents", "Resources", "codex-cli", "bin", "codex"]],
    ["the ChatGPT app on Linux", codex, "linux", "/", ["usr", "lib", "chatgpt", "resources", "codex"]],
  ];

  it("never takes a program that needs a Node its PATH may lack: npm's under nvm", () => {
    const home = temporaryDirectory("posix-home-nvm");
    programAt(home, ".nvm", "versions", "node", "v24.11.0", "bin", "codex");
    expect(installedProgramPath(codex, programOf(codex), { PATH: temporaryDirectory("empty-path"), HOME: home }, "linux", temporaryDirectory("posix-root"))).toBeNull();
  });

  it.each(layouts)("finds the install of %s", (_installer, agent, platform, under, relative) => {
    const home = temporaryDirectory("posix-home");
    const root = temporaryDirectory("posix-root");
    const program = programAt(under === "~" ? home : root, ...relative);
    const environment = { PATH: temporaryDirectory("empty-path"), HOME: home };
    expect(installedProgramPath(agent, programOf(agent), environment, platform, root)).toBe(program);
  });
});
