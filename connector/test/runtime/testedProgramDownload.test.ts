import fs from "node:fs";
import path from "node:path";

import { describe, expect, it, vi } from "vitest";

import type { AgentProgramCheck } from "../../src/agentPrograms/agentPrograms.js";
import type * as BundledPrograms from "../../src/agentPrograms/bundledPrograms.js";
import { bundledProgramOf, pinnedDownloadOf } from "../../src/agentPrograms/bundledPrograms.js";
import { AuthenticationObservations } from "../../src/capabilities/agentAuthentication.js";
import type { CapabilityReporter } from "../../src/capabilities/capabilityReporter.js";
import { agentProgramOf, claudeAdapter, codexAdapter } from "../../src/config/agentCatalogue.js";
import { loadConfiguration } from "../../src/config/loadConfiguration.js";
import { silentLogger } from "../../src/logging/logger.js";
import { PinnedDownloads } from "../../src/packaged/pinnedDownloads.js";
import { RuntimeAgentControl } from "../../src/runtime/runtimeAgentControl.js";
import { temporaryDirectory } from "../support/fixtures.js";

// As a packaged connector places them: its bundled programs are downloaded into its data folder.
vi.mock("../../src/agentPrograms/bundledPrograms.js", async (original) => {
  const actual = await original<typeof BundledPrograms>();
  return { ...actual, bundledProgramOf: (program: Parameters<typeof actual.bundledProgramOf>[0], dataDirectory: string) => actual.bundledProgramOf(program, dataDirectory, undefined, { platform: process.platform, arch: process.arch, packaged: true }) };
});

// ADR-0046 D-5 (#203), Sol r5 of cut 1: the answer to "Use the tested program" says what this connector does.
describe("the tested program's download, as the answer says it", () => {
  function setUp(toml: string, reportedAdapter: string) {
    const dataDirectory = temporaryDirectory("tested-download");
    const file = path.join(dataDirectory, "connector.toml");
    fs.writeFileSync(file, toml, "utf8");
    const configuration = loadConfiguration(file);
    // The report as discovery last saw the agent: its program may be another's since.
    const reported = agentProgramOf({ adapter: reportedAdapter });
    const reporter = {
      agentProgram: (): AgentProgramCheck | null => reported === null ? null : { kind: "missing", program: reported, choice: "own", bundled: { version: "1.0.0", present: false, downloadable: true }, installed: null },
      agentPermissionModes: () => [],
      onChange: () => undefined, authentication: new AuthenticationObservations(),
      recheckAgent: () => Promise.resolve(),
    } as unknown as CapabilityReporter;
    const fetches: string[] = [];
    const downloads = new PinnedDownloads({ logger: silentLogger, fetch: (url) => { fetches.push(url instanceof Request ? url.url : url.toString()); return Promise.resolve(new Response(null, { status: 503 })); } });
    const control = new RuntimeAgentControl({
      configuration, configurationFile: file, serverDirectory: dataDirectory, downloads, logger: silentLogger,
      signIn: { dataDirectory, connectorVersion: "0.0.0-test", initializeTimeoutMilliseconds: 1000 },
    });
    control.attach(reporter);
    const pinOf = (adapter: string) => {
      const program = agentProgramOf({ adapter });
      const bundled = program === null ? null : bundledProgramOf(program, dataDirectory);
      if (bundled === null) throw new Error("no bundled program for this system");
      return pinnedDownloadOf(bundled);
    };
    return { file, configuration, control, downloads, fetches, pinOf };
  }

  it("refuses, changing nothing, where the tested program's folder is there without its program", async () => {
    const toml = `[agents.claude-code]\nprogram = "own"\n`;
    const { file, configuration, control, downloads, fetches, pinOf } = setUp(toml, claudeAdapter);
    fs.mkdirSync(pinOf(claudeAdapter).folder, { recursive: true });
    expect(control.useTestedProgram("claude-code")).toBe("not_available");
    expect(fs.readFileSync(file, "utf8")).toBe(toml);
    expect(configuration.agents["claude-code"]?.program).toBe("own");
    await downloads.stop();
    expect(fetches).toEqual([]);
  });

  // The orchestrator, 19 Nov 19:01: once the choice is saved, the answer says the state then, never "nothing changed".
  it("answers from the state once the choice is saved: a download that finished in between means switched", async () => {
    const { file, control, downloads, pinOf } = setUp(`[agents.claude-code]\nprogram = "own"\n`, claudeAdapter);
    const pin = pinOf(claudeAdapter);
    // One ran when this press asked, and it finished before the answer: the program is here now.
    vi.spyOn(downloads, "start").mockImplementation(() => {
      fs.mkdirSync(path.join(pin.folder, "package"), { recursive: true });
      fs.writeFileSync(path.join(pin.folder, "package", pin.executable), "a fictional program");
      return false;
    });
    expect(control.useTestedProgram("claude-code")).toBe("switched");
    expect(loadConfiguration(file).agents["claude-code"]?.program).toBe("bundled");
    await downloads.stop();
  });

  it("fetches a tested program that is not here, again after a failed download, and never twice while one runs", async () => {
    const { control, downloads } = setUp(`[agents.codex]\nprogram = "bundled"\n`, codexAdapter);
    const start = vi.spyOn(downloads, "start");
    expect(control.useTestedProgram("codex")).toBe("downloading");
    // The registry answered 503: it failed, and the next press starts it again.
    await vi.waitFor(() => { expect(start.mock.results[0]?.value).toBe(true); });
    await downloads.ended(start.mock.calls[0]?.[0] as Parameters<typeof downloads.ended>[0]);
    expect(control.useTestedProgram("codex")).toBe("downloading");
    expect(control.useTestedProgram("codex")).toBe("downloading");
    expect(start.mock.results.map((result) => result.value as boolean)).toEqual([true, true, false]);
    await downloads.stop();
  });

  it("fetches the pin of the program this connector now runs, not the one the report last saw", async () => {
    const { configuration, control, downloads, pinOf } = setUp(`[agents.mine]\nadapter = "${codexAdapter}"\nprofile = "user"\nprogram = "own"\n`, claudeAdapter);
    const start = vi.spyOn(downloads, "start");
    expect(control.useTestedProgram("mine")).toBe("downloading");
    expect(configuration.agents["mine"]?.program).toBe("bundled");
    expect(start.mock.calls.map(([download]) => download.folder)).toEqual([pinOf(codexAdapter).folder]);
    await downloads.stop();
  });
});
