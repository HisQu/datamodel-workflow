import fs from "node:fs";
import path from "node:path";

import { describe, expect, it, vi } from "vitest";

import type { AgentProgramCheck } from "../../src/agentPrograms/agentPrograms.js";
import type { CapabilityReporter } from "../../src/capabilities/capabilityReporter.js";
import { agentProgramOf, claudeAdapter } from "../../src/config/agentCatalogue.js";
import { loadConfiguration } from "../../src/config/loadConfiguration.js";
import { silentLogger, type Logger } from "../../src/logging/logger.js";
import { PinnedDownloads } from "../../src/packaged/pinnedDownloads.js";
import { RuntimeAgentControl } from "../../src/runtime/runtimeAgentControl.js";
import { temporaryDirectory } from "../support/fixtures.js";

describe("the running connector's agents on the PC's own page (F49)", () => {
  it("turns an agent off and on at once: the file, the running configuration and the report follow", () => {
    const file = path.join(temporaryDirectory("agent-control"), "connector.toml");
    fs.writeFileSync(file, "# the owner's file\n", "utf8");
    const configuration = loadConfiguration(file);
    const rechecked: string[] = [];
    const reporter = {
      agentStatus: () => ({ status: "ready", detail: null, title: null }),
      agentProgram: () => null,
      agentCompatibility: () => ({ state: "compatible" }),
      agentAdapter: () => null,
      agentPermissionModes: (agentId: string) => (agentId === "codex" ? [{ value: "read-only", name: "Read-only", description: null }, { value: "agent-full-access", name: "Full access", description: null }] : []),
      onChange: () => undefined,
      recheckAgent: (agentId: string) => { rechecked.push(agentId); return Promise.resolve(); },
    } as unknown as CapabilityReporter;
    const control = new RuntimeAgentControl({
      configuration,
      configurationFile: file,
      signIn: { dataDirectory: path.dirname(file), connectorVersion: "0.0.0-test", initializeTimeoutMilliseconds: 1000 },
      downloads: new PinnedDownloads({ logger: silentLogger }),
      logger: silentLogger,
    });
    control.attach(reporter);

    expect(control.setEnabled("opencode", false)).toBe(true);
    expect(configuration.agents["opencode"]).toBeUndefined();
    expect(control.entries().find((entry) => entry.agent_id === "opencode")?.state).toBe("off");
    expect(loadConfiguration(file).agents["opencode"]).toBeUndefined();

    expect(control.setEnabled("opencode", true)).toBe(true);
    expect(configuration.agents["opencode"]?.command).toEqual(["opencode", "acp"]);
    expect(rechecked).toEqual(["opencode", "opencode"]);
    expect(fs.readFileSync(file, "utf8")).toContain("# the owner's file");

    expect(control.setEnabled("nobody", true)).toBe(false);

    // An agent of the owner's own stays listed while off, and can be turned on again.
    fs.appendFileSync(file, `\n[agents.mine]\ncommand = ["my-acp"]\nprofile = "user"\n`, "utf8");
    expect(control.setEnabled("mine", false)).toBe(true);
    expect(control.entries().find((entry) => entry.agent_id === "mine")?.state).toBe("off");
    expect(control.setEnabled("mine", true)).toBe(true);
    expect(configuration.agents["mine"]?.command).toEqual(["my-acp"]);

    // Tool approval (TA-3): only one of the agent's own modes is written, and it applies at once.
    // The page shows the agent's own description of its mode that never asks beside it, as its warning.
    expect(control.entries().find((entry) => entry.agent_id === "codex")?.permission).toMatchObject({ chosen: null, never_asks: "agent-full-access" });
    expect(control.setPermissionMode("codex", "bypassPermissions")).toBe(false);
    expect(control.setPermissionMode("claude-code", "default")).toBe(false);
    expect(control.setPermissionMode("codex", "agent-full-access")).toBe(true);
    expect(configuration.agents["codex"]?.permission_mode).toBe("agent-full-access");
    expect(control.entries().find((entry) => entry.agent_id === "codex")?.permission?.chosen).toBe("agent-full-access");
    expect(loadConfiguration(file).agents["codex"]?.permission_mode).toBe("agent-full-access");

    // A connector run for another server wrote the same choice first: it still applies here.
    fs.writeFileSync(file, fs.readFileSync(file, "utf8").replace('permission_mode = "agent-full-access"', 'permission_mode = "read-only"'), "utf8");
    expect(control.setPermissionMode("codex", "read-only")).toBe(true);
    expect(configuration.agents["codex"]?.permission_mode).toBe("read-only");
  });

  it("takes in what each switch saved without reading the file again, so a file that can't be read again changes nothing of the answer", () => {
    const file = path.join(temporaryDirectory("agent-control-saved"), "connector.toml");
    fs.writeFileSync(file, `[agents.claude-code]
program = "own"
`, "utf8");
    const configuration = loadConfiguration(file);
    const reporter = {
      agentProgram: () => null,
      agentPermissionModes: () => [{ value: "read-only", name: "Read-only", description: null }],
      onChange: () => undefined,
      recheckAgent: () => Promise.resolve(),
    } as unknown as CapabilityReporter;
    const control = new RuntimeAgentControl({
      configuration,
      configurationFile: file,
      signIn: { dataDirectory: path.dirname(file), connectorVersion: "0.0.0-test", initializeTimeoutMilliseconds: 1000 },
      downloads: new PinnedDownloads({ logger: silentLogger }),
      logger: silentLogger,
    });
    control.attach(reporter);
    const program = path.join(temporaryDirectory("saved-program"), process.platform === "win32" ? "claude.exe" : "claude");
    fs.writeFileSync(program, "a fictional program");
    const switches: [string, () => boolean, () => unknown, unknown][] = [
      ["setEnabled", () => control.setEnabled("opencode", false), () => configuration.agents["opencode"], undefined],
      ["setPermissionMode", () => control.setPermissionMode("claude-code", "read-only"), () => configuration.agents["claude-code"]?.permission_mode, "read-only"],
      ["setProgram", () => control.setProgram("claude-code", "bundled"), () => configuration.agents["claude-code"]?.program, "bundled"],
      ["setProgramPath", () => control.setProgramPath("claude-code", program), () => configuration.agents["claude-code"]?.env?.["CLAUDE_CODE_EXECUTABLE"], program],
    ];
    for (const [name, change, running, saved] of switches) {
      const rereads = onlyTheFirstRead(file);
      expect(change(), name).toBe(true);
      rereads.mockRestore();
      expect(running(), name).toEqual(saved);
    }
    const file_ = loadConfiguration(file);
    expect(file_.agents["opencode"]).toBeUndefined();
    expect(file_.agents["claude-code"]).toMatchObject({ permission_mode: "read-only", program: "own", env: { CLAUDE_CODE_EXECUTABLE: program } });
    expect(configuration.agents["claude-code"]).toEqual(file_.agents["claude-code"]);
  });

  it("downloads a bundled program chosen at setup by itself, and leaves one nobody chose for Download (Johannes, 27 Oct)", async () => {
    // Never the real registry: a download that reaches the network fails at once.
    vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(new Response(null, { status: 503 }))));
    try {
      const file = path.join(temporaryDirectory("agent-control-download"), "connector.toml");
      fs.writeFileSync(file, `[agents.claude-code]\nprogram = "bundled"\n`, "utf8");
      const configuration = loadConfiguration(file);
      const notDownloaded = (agentId: string): AgentProgramCheck | null => {
        const program = agentProgramOf(configuration.agents[agentId] ?? {});
        return program === null ? null : { kind: "missing", program, choice: "bundled", bundled: { version: "1.0.0", present: false, downloadable: true }, installed: null };
      };
      const reporter = {
        agentStatus: () => ({ status: "not_installed", detail: null, title: null }),
        agentProgram: notDownloaded,
        agentCompatibility: () => null,
        agentAdapter: () => null,
        agentPermissionModes: () => [],
        onChange: () => undefined,
        recheckAgent: () => Promise.resolve(),
      } as unknown as CapabilityReporter;
      const downloads = new PinnedDownloads({ logger: silentLogger });
      const control = new RuntimeAgentControl({
        configuration,
        configurationFile: file,
        signIn: { dataDirectory: path.dirname(file), connectorVersion: "0.0.0-test", initializeTimeoutMilliseconds: 1000 },
        downloads,
        logger: silentLogger,
      });
      control.attach(reporter);
      control.downloadChosenPrograms();
      const download = (agentId: string) => control.entries().find((entry) => entry.agent_id === agentId)?.program?.bundled?.download;
      expect(download("claude-code")).toBe("downloading");
      expect(download("codex")).toBe("idle");
      await control.stop();
      await downloads.stop();
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it("takes in Windows' PATH on Check again, then looks for every agent's program again, also when Windows can't be asked (4 Nov)", async () => {
    const file = path.join(temporaryDirectory("agent-control-check-again"), "connector.toml");
    fs.writeFileSync(file, "", "utf8");
    const steps: string[] = [];
    const reporter = { onChange: () => undefined, recheckAgents: () => { steps.push("agents checked again"); return Promise.resolve(); } } as unknown as CapabilityReporter;
    const controlWith = (takeInSystemPath: () => Promise<readonly string[]>) => {
      const control = new RuntimeAgentControl({
        configuration: loadConfiguration(file),
        configurationFile: file,
        signIn: { dataDirectory: path.dirname(file), connectorVersion: "0.0.0-test", initializeTimeoutMilliseconds: 1000 },
        downloads: new PinnedDownloads({ logger: silentLogger }),
        logger: silentLogger,
        takeInSystemPath,
      });
      control.attach(reporter);
      return control;
    };
    controlWith(() => { steps.push("PATH taken in"); return Promise.resolve(["C:\\Fictional\\npm"]); }).checkAgain();
    await vi.waitFor(() => { expect(steps).toEqual(["PATH taken in", "agents checked again"]); });
    controlWith(() => Promise.reject(new Error("no registry"))).checkAgain();
    await vi.waitFor(() => { expect(steps).toEqual(["PATH taken in", "agents checked again", "agents checked again"]); });

    // A connector that stops while Windows is still being asked looks for no program again.
    let answer = (): void => undefined;
    const stopping = controlWith(() => new Promise((resolve) => { answer = () => { resolve([]); }; }));
    stopping.checkAgain();
    await stopping.stop();
    answer();
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(steps).toEqual(["PATH taken in", "agents checked again", "agents checked again"]);
  });

  it("points an agent at the program its owner chose on the page, only a file named as that program, and runs it as their own (4 Nov)", () => {
    const file = path.join(temporaryDirectory("agent-control-program-path"), "connector.toml");
    fs.writeFileSync(file, "# the owner's file\n", "utf8");
    const configuration = loadConfiguration(file);
    const rechecked: string[] = [];
    const reporter = {
      agentStatus: () => ({ status: "not_installed", detail: null, title: null }),
      agentProgram: () => null,
      agentCompatibility: () => null,
      agentAdapter: () => null,
      agentPermissionModes: () => [],
      onChange: () => undefined,
      recheckAgent: (agentId: string) => { rechecked.push(agentId); return Promise.resolve(); },
    } as unknown as CapabilityReporter;
    const control = new RuntimeAgentControl({
      configuration,
      configurationFile: file,
      signIn: { dataDirectory: path.dirname(file), connectorVersion: "0.0.0-test", initializeTimeoutMilliseconds: 1000 },
      downloads: new PinnedDownloads({ logger: silentLogger }),
      logger: silentLogger,
    });
    control.attach(reporter);
    const folder = temporaryDirectory("chosen-program");
    const named = (name: string) => { const program = path.join(folder, name); fs.writeFileSync(program, "a fictional program"); return program; };
    const claude = named(process.platform === "win32" ? "claude.exe" : "claude");

    // Pasted as Explorer's "Copy as path" gives it, in quotes.
    expect(control.setProgramPath("claude-code", `"${claude}"`)).toBe(true);
    expect(configuration.agents["claude-code"]).toMatchObject({ program: "own", env: { CLAUDE_CODE_EXECUTABLE: claude } });
    expect(loadConfiguration(file).agents["claude-code"]).toMatchObject({ program: "own", env: { CLAUDE_CODE_EXECUTABLE: claude } });
    expect(rechecked).toContain("claude-code");

    // Nothing else is written: a missing file, another program, a relative path, an agent without a program path.
    for (const refused of [path.join(folder, "missing", "claude.exe"), named(process.platform === "win32" ? "notepad.exe" : "notepad"), "claude.exe", folder]) {
      expect(control.setProgramPath("claude-code", refused)).toBe(false);
    }
    expect(control.setProgramPath("opencode", claude)).toBe(false);
    expect(loadConfiguration(file).agents["claude-code"]?.env).toEqual({ CLAUDE_CODE_EXECUTABLE: claude });

    // Nothing chosen: the connector finds the program again by itself.
    expect(control.setProgramPath("claude-code", null)).toBe(true);
    expect(loadConfiguration(file).agents["claude-code"]?.env?.["CLAUDE_CODE_EXECUTABLE"]).toBeUndefined();
    expect(fs.readFileSync(file, "utf8")).toContain("# the owner's file");

    // An env the owner wrote inline stays theirs: refused, and nothing of the choice is written.
    const inline = `[agents.codex]\nenv = { CODEX_PATH = "/mine/codex" }\n`;
    fs.writeFileSync(file, inline, "utf8");
    configuration.agents["codex"] = loadConfiguration(file).agents["codex"];
    expect(control.setProgramPath("codex", named(process.platform === "win32" ? "codex.exe" : "codex"))).toBe(false);
    expect(fs.readFileSync(file, "utf8")).toBe(inline);
  });

  // ADR-0046 D-5 (#203): the PC owner's "Use the tested program" in the app. The command names only the agent;
  // the connector switches to the program its own release pins, through the page's own switch and download.
  it("switches an agent to the tested program from the app, and refuses without touching anything where there is none", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(new Response(null, { status: 503 }))));
    try {
      const file = path.join(temporaryDirectory("agent-control-tested"), "connector.toml");
      fs.writeFileSync(file, `[agents.claude-code]\nprogram = "own"\n\n[agents.codex]\nprogram = "bundled"\n`, "utf8");
      const configuration = loadConfiguration(file);
      const checks: Record<string, ((program: NonNullable<ReturnType<typeof agentProgramOf>>) => AgentProgramCheck) | undefined> = {
        // Their own install runs; the tested one is on this PC already.
        "claude-code": (program) => ({ kind: "missing", program, choice: "own", bundled: { version: "1.0.0", present: true, downloadable: true }, installed: null }),
        // The tested one was chosen, but its download failed: a press fetches it again.
        codex: (program) => ({ kind: "missing", program, choice: "bundled", bundled: { version: "2.0.0", present: false, downloadable: true }, installed: null }),
      };
      const reporter = {
        agentStatus: () => ({ status: "not_installed", detail: null, title: null }),
        agentProgram: (agentId: string) => {
          const program = agentProgramOf(configuration.agents[agentId] ?? {});
          const check = checks[agentId];
          return program === null || check === undefined ? null : check(program);
        },
        agentCompatibility: () => null,
        agentAdapter: () => null,
        agentPermissionModes: () => [],
        onChange: () => undefined,
        recheckAgent: () => Promise.resolve(),
      } as unknown as CapabilityReporter;
      const downloads = new PinnedDownloads({ logger: silentLogger });
      const control = new RuntimeAgentControl({
        configuration,
        configurationFile: file,
        signIn: { dataDirectory: path.dirname(file), connectorVersion: "0.0.0-test", initializeTimeoutMilliseconds: 1000 },
        downloads,
        logger: silentLogger,
      });
      control.attach(reporter);

      // A connector.toml the PC does not let DMW replace: refused, nothing written, nothing fetched.
      const untouched = fs.readFileSync(file, "utf8");
      const rename = vi.spyOn(fs, "renameSync").mockImplementationOnce(() => { throw Object.assign(new Error("fictional lock"), { code: "EPERM" }); });
      expect(control.useTestedProgram("claude-code")).toBe("not_available");
      rename.mockRestore();
      expect(fs.readFileSync(file, "utf8")).toBe(untouched);
      // One it can't even read: refused too, not thrown.
      const readFile = fs.readFileSync;
      const read = vi.spyOn(fs, "readFileSync").mockImplementation(((target: fs.PathOrFileDescriptor, ...rest: unknown[]) => {
        if (target === file) throw Object.assign(new Error("fictional denial"), { code: "EACCES" });
        return (readFile as (...args: unknown[]) => unknown)(target, ...rest);
      }) as typeof fs.readFileSync);
      expect(control.useTestedProgram("claude-code")).toBe("not_available");
      read.mockRestore();

      // Another connector on this PC turned the agent off: it is not switched, and keeps running here as it was.
      const turnedOff = untouched.replace(`[agents.claude-code]
program = "own"`, `[agents.claude-code]
program = "own"
enabled = false`);
      fs.writeFileSync(file, turnedOff, "utf8");
      expect(control.useTestedProgram("claude-code")).toBe("not_available");
      expect(fs.readFileSync(file, "utf8")).toBe(turnedOff);
      expect(configuration.agents["claude-code"]?.program).toBe("own");

      // Another connector on this PC already saved the tested program: this one switches what it runs too.
      fs.writeFileSync(file, untouched.replace(`[agents.claude-code]
program = "own"`, `[agents.claude-code]
program = "bundled"`), "utf8");
      expect(configuration.agents["claude-code"]?.program).toBe("own");
      // The file is read once: what runs is what that read saw, also when the file can't be read again.
      const rereads = onlyTheFirstRead(file);
      expect(control.useTestedProgram("claude-code")).toBe("switched");
      rereads.mockRestore();
      expect(configuration.agents["claude-code"]?.program).toBe("bundled");
      expect(loadConfiguration(file).agents["claude-code"]?.program).toBe("bundled");

      // The report still says the tested program runs, while this connector runs their own: the
      // choice is the running one, so it is switched, saved and taken in, never only answered.
      fs.writeFileSync(file, untouched, "utf8");
      configuration.agents["claude-code"] = loadConfiguration(file).agents["claude-code"];
      const ownCheck = checks["claude-code"];
      checks["claude-code"] = (program) => ({ ...(ownCheck?.(program) as AgentProgramCheck), choice: "bundled" });
      expect(control.useTestedProgram("claude-code")).toBe("switched");
      expect(configuration.agents["claude-code"]?.program).toBe("bundled");
      expect(loadConfiguration(file).agents["claude-code"]?.program).toBe("bundled");

      expect(control.useTestedProgram("codex")).toBe("downloading");
      const download = (agentId: string) => control.entries().find((entry) => entry.agent_id === agentId)?.program?.bundled?.download;
      expect(download("codex")).toBe("downloading");
      // Its owner went back to their own install after that download ended (here at once, from source; on a PC,
      // perhaps failed): the press itself hands the fetch to the one download owner, which starts it again from
      // failed and never twice while it runs.
      await vi.waitFor(() => { expect(download("codex")).not.toBe("downloading"); });
      const tested = checks["codex"];
      checks["codex"] = (program) => ({ ...(tested?.(program) as AgentProgramCheck), choice: "own" });
      const start = vi.spyOn(downloads, "start");
      expect(control.useTestedProgram("codex")).toBe("downloading");
      expect(start).toHaveBeenCalledTimes(1);

      // No such agent, or one DMW bundles nothing for: nothing is written.
      const before = fs.readFileSync(file, "utf8");
      expect(control.useTestedProgram("fictional-agent")).toBe("not_available");
      expect(control.useTestedProgram("opencode")).toBe("not_available");
      expect(fs.readFileSync(file, "utf8")).toBe(before);

      await control.stop();
      expect(control.useTestedProgram("claude-code")).toBe("not_available");
      await downloads.stop();
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it("downloads a program two agents share once, and both see it arrive (batch-10 audit BA10-04)", async () => {
    const file = path.join(temporaryDirectory("agent-control-alias"), "connector.toml");
    // A second agent of the Claude adapter, an alias the configuration allows (agentConfiguration.test.ts).
    fs.writeFileSync(file, `[agents.claude-code]\nprogram = "bundled"\n\n[agents.claude-work]\nadapter = "${claudeAdapter}"\nprofile = "user"\nprogram = "bundled"\n`, "utf8");
    const configuration = loadConfiguration(file);
    const notDownloaded = (agentId: string): AgentProgramCheck | null => {
      const program = agentProgramOf(configuration.agents[agentId] ?? {});
      return program === null ? null : { kind: "missing", program, choice: "bundled", bundled: { version: "1.0.0", present: false, downloadable: true }, installed: null };
    };
    const rechecked: string[] = [];
    const reporter = {
      agentStatus: () => ({ status: "not_installed", detail: null, title: null }),
      agentProgram: notDownloaded,
      agentCompatibility: () => null,
      agentAdapter: () => null,
      agentPermissionModes: () => [],
      onChange: () => undefined,
      recheckAgent: (agentId: string) => { rechecked.push(agentId); return Promise.resolve(); },
    } as unknown as CapabilityReporter;
    const started: string[] = [];
    const logger: Logger = { log: (_level, event) => { if (event === "pinned_download_started") started.push(event); }, child: () => logger };
    // From source the program's folder is already under node_modules, so its install ends at once, offline.
    const downloads = new PinnedDownloads({ logger, fetch: vi.fn(() => Promise.reject(new Error("no network in tests"))) });
    const control = new RuntimeAgentControl({
      configuration,
      configurationFile: file,
      signIn: { dataDirectory: path.dirname(file), connectorVersion: "0.0.0-test", initializeTimeoutMilliseconds: 1000 },
      downloads,
      logger: silentLogger,
    });
    control.attach(reporter);
    control.downloadChosenPrograms();
    const download = (agentId: string) => control.entries().find((entry) => entry.agent_id === agentId)?.program?.bundled?.download;
    expect([download("claude-code"), download("claude-work")]).toEqual(["downloading", "downloading"]);
    await vi.waitFor(() => { expect([...rechecked].sort()).toEqual(["claude-code", "claude-work"]); });
    expect(started).toHaveLength(1);
    await control.stop();
    await downloads.stop();
  });
});

/** Lets the first read of `file` through and refuses every later one, as a file another program then locks. */
function onlyTheFirstRead(file: string) {
  const readFile = fs.readFileSync;
  let reads = 0;
  return vi.spyOn(fs, "readFileSync").mockImplementation(((target: fs.PathOrFileDescriptor, ...rest: unknown[]) => {
    if (target === file && ++reads > 1) throw Object.assign(new Error("fictional denial"), { code: "EACCES" });
    return (readFile as (...args: unknown[]) => unknown)(target, ...rest);
  }) as typeof fs.readFileSync);
}
