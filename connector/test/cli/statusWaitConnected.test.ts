import fs from "node:fs";
import path from "node:path";

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { runCommandLine } from "../../src/cli/commandLine.js";
import { parseConfiguration } from "../../src/config/loadConfiguration.js";
import { serverDataDirectory } from "../../src/config/paths.js";
import { ProcessLock } from "../../src/runtime/processLock.js";
import { builtInAgentsOffToml, temporaryDirectory } from "../support/fixtures.js";
import { InMemorySecretStore } from "../support/inMemorySecretStore.js";
import { pairThisPc } from "../support/pairingFixtures.js";

const { context, lines } = vi.hoisted(() => ({ context: vi.fn(), lines: vi.fn() }));
// The real server selection and errors; only the context (no real keychain) and the terminal are stand-ins.
vi.mock("../../src/cli/commandContext.js", async (importOriginal) => ({ ...await importOriginal<Record<string, unknown>>(), createCommandContext: context }));
vi.mock("../../src/cli/terminal.js", async (importOriginal) => ({ ...await importOriginal<Record<string, unknown>>(), printLine: lines, printError: lines }));

const origin = "https://dmw.example.invalid";
const connectorId = "fictional-pc";
let directory = "";
const held: ProcessLock[] = [];
let previousExitCode: typeof process.exitCode;

beforeEach(() => {
  previousExitCode = process.exitCode;
  const dataDirectory = temporaryDirectory("status-wait");
  const deviceKeys = new InMemorySecretStore();
  const configuration = parseConfiguration(`[[servers]]\norigin = "${origin}"\n${builtInAgentsOffToml}`, "fictional.toml");
  context.mockReturnValue({ configuration, paths: { dataDirectory, configurationFile: "fictional.toml" }, deviceKeys });
  directory = serverDataDirectory(dataDirectory, origin);
  pairThisPc(directory, origin, deviceKeys, connectorId);
  lines.mockClear();
});

afterEach(() => {
  for (const lock of held.splice(0)) lock.release();
  process.exitCode = previousExitCode;
});

/** A connector that runs for this server: this test's process holds its lock. */
function connectorRuns(): void {
  held.push(ProcessLock.acquire(directory));
}

/** The connection record, as a running connector writes it (runtime/connectionFact.ts). */
function recorded(hub: string, overrides: { readonly process_id?: number; readonly connector_id?: string } = {}): void {
  fs.writeFileSync(path.join(directory, "connection.json"), JSON.stringify({
    format: "dmw-connector-connection/1", connector_id: overrides.connector_id ?? connectorId, process_id: overrides.process_id ?? process.pid, hub, at: new Date().toISOString(),
  }));
}

/** `dmw-connector status --wait-connected <seconds>`: its exit code, its lines and how long it took. */
async function waitConnected(seconds: string): Promise<{ readonly exitCode: unknown; readonly said: string[]; readonly milliseconds: number }> {
  const started = Date.now();
  await runCommandLine(["status", "--wait-connected", seconds]);
  return { exitCode: process.exitCode, said: lines.mock.calls.flat() as string[], milliseconds: Date.now() - started };
}

// Spec: design note I1 and I3 (C1-F4): "connected" is what the running connector's own hub said,
// for this pairing's connector ID and the process holding the lock; the wait ends by its deadline;
// exit 0 connected, 1 the pairing can't connect (pair again), 3 not confirmed in time (lead, 7 Nov).
describe("status --wait-connected (C1-F4)", () => {
  it("says connected, as this pairing's connector ID, once the running connector's hub is ready", async () => {
    connectorRuns();
    recorded("connecting");
    // Between the wait's first read (at once) and its next (a second later).
    setTimeout(() => { recorded("ready"); }, 50);
    const { exitCode, said } = await waitConnected("10");
    expect(exitCode).toBe(0);
    expect(said).toEqual([`Connected to ${origin} as ${connectorId}.`]);
  });

  it("ends at once, exit 1, for a pairing the server revoked, whatever the record says", async () => {
    connectorRuns();
    recorded("ready");
    fs.writeFileSync(path.join(directory, `pairing-ended-${connectorId}.json`), JSON.stringify({ reason: "revoked", at: "2026-11-07T08:00:00Z" }));
    const { exitCode, said, milliseconds } = await waitConnected("30");
    expect(exitCode).toBe(1);
    // In the words `status` gives every pairing that doesn't count.
    expect(said).toEqual([`Not connected to ${origin}: revoked; pair again.`]);
    expect(milliseconds).toBeLessThan(5000);
  });

  it.each([
    ["no connector runs", (): void => undefined, "the connector isn't running."],
    ["a record whose process is gone", (): void => { connectorRuns(); recorded("ready", { process_id: 2_147_483_646 }); }, "the connector is still starting."],
    ["the running connector serves another pairing", (): void => { connectorRuns(); recorded("ready", { connector_id: "fictional-old-pc" }); }, "the connector isn't running."],
    ["the server can't be reached", (): void => { connectorRuns(); recorded("backing_off"); }, "Can't reach dmw.example.invalid. The connector tries again by itself."],
  ] as const)("claims nothing and ends by its deadline, exit 3, when %s", async (_case, arrange, why) => {
    arrange();
    const { exitCode, said, milliseconds } = await waitConnected("1");
    expect(exitCode).toBe(3);
    expect(said).toEqual([`Not connected within 1 s: ${why}`]);
    expect(milliseconds).toBeLessThan(4000);
  });

  it("takes whole seconds from 1 to 600", async () => {
    for (const seconds of ["0", "601", "1.5", "soon"]) {
      lines.mockClear();
      const { exitCode, said } = await waitConnected(seconds);
      expect(exitCode).toBe(2);
      expect(said).toEqual(["--wait-connected takes whole seconds from 1 to 600."]);
    }
  });
});
