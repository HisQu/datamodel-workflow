import { spawnSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { build } from "esbuild";
import { expect, it, vi } from "vitest";

import manifest from "../../package.json" with { type: "json" };
import { runCommandLine } from "../../src/cli/commandLine.js";
import { temporaryDirectory } from "../support/fixtures.js";

// Spec: BW-03, --version and -v print the connector's version and exit successfully.
it("prints the version and exits 0 for the version flags", async () => {
  const output = vi.spyOn(console, "log").mockImplementation(() => {});
  const previousExitCode = process.exitCode;
  try {
    for (const flag of ["--version", "-v"]) {
      output.mockClear();
      await runCommandLine([flag]);
      expect(process.exitCode).toBe(0);
      expect(output.mock.calls).toEqual([[`dmw-connector ${manifest.version}`]]);
    }
  } finally {
    process.exitCode = previousExitCode;
  }
});

// Spec: the CLI rejects an unsupported Node before loading commands, and still dispatches
// internal commands on its supported runtime, including the CommonJS bundle used by SEA.
it.each([
  { version: "20.0.0", minimum: "24.0.0", rejected: true },
  { version: "20.20.2", minimum: "24.0.0", rejected: true },
  { version: "23.99.99", minimum: "24.0.0", rejected: true },
  { version: "24.0.0", minimum: "24.0.0", rejected: false },
  { version: "25.0.0", minimum: "24.0.0", rejected: false },
  { version: "24.1.1", minimum: "24.1.2", rejected: true },
  { version: "24.1.2", minimum: "24.1.2", rejected: false },
])("checks Node $version against the package's minimum $minimum", async ({ version, minimum, rejected }) => {
  const directory = temporaryDirectory("node-check");
  const entry = path.join(directory, "connector.cjs");
  await build({
    entryPoints: [fileURLToPath(new URL("../../src/cli/main.ts", import.meta.url))],
    outfile: entry,
    bundle: true,
    platform: "node",
    format: "cjs",
    banner: { js: `Object.defineProperty(process.versions, "node", { value: ${JSON.stringify(version)} });` },
    plugins: [{
      name: "command-loading-witness",
      setup(builder) {
        builder.onLoad({ filter: /package\.json$/ }, () => ({
          contents: JSON.stringify({ ...manifest, engines: { node: `>=${minimum}` } }), loader: "json",
        }));
        builder.onResolve({ filter: /internalCommands\.js$/ }, () => ({ path: "commands", namespace: "witness" }));
        builder.onLoad({ filter: /.*/, namespace: "witness" }, () => ({ contents: `
          ${rejected ? 'throw new Error("commands loaded on unsupported Node");' : ""}
          export const isInternalCommand = () => true;
          export const runInternalCommand = async () => 37;
          export const runCommandLine = async () => { process.exitCode = 38; };
        ` }));
        builder.onResolve({ filter: /commandLine\.js$/ }, () => ({ path: "public-commands", namespace: "witness" }));
      },
    }],
  });
  const result = spawnSync(process.execPath, [entry, "__adapter"], { cwd: directory, encoding: "utf8", windowsHide: true });
  expect(result.error).toBeUndefined();
  expect(result.stdout).toBe("");
  if (rejected) {
    expect(result.status).toBe(1);
    expect(result.stderr).toBe(`DMW Connector needs Node ${minimum} or newer; this is Node ${version}. Install Node ${minimum} (for example with nvm) and run the command again.\n`);
  } else {
    expect(result.status).toBe(37);
    expect(result.stderr).toBe("");
  }
});
