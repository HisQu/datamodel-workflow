import fs from "node:fs";
import path from "node:path";

import { expect, it, vi } from "vitest";

import { runCommand } from "../../src/cli/commands/runCommand.js";
import { parseConfiguration } from "../../src/config/loadConfiguration.js";
import { serverDataDirectory } from "../../src/config/paths.js";
import { parseServerOrigin } from "../../src/config/serverOrigin.js";
import { writePairingRecord } from "../../src/identity/pairingRecord.js";
import { silentLogger } from "../../src/logging/logger.js";
import { builtInAgentsOffToml, temporaryDirectory } from "../support/fixtures.js";

const { context, run, publish } = vi.hoisted(() => ({ context: vi.fn(), run: vi.fn(), publish: vi.fn() }));
vi.mock("../../src/cli/commandContext.js", async (original) => ({ ...await original<object>(), createCommandContext: context }));
vi.mock("../../src/runtime/connectorRuntime.js", async (original) => ({ ...await original<object>(), runConnector: run }));
vi.mock("../../src/cli/trayChannel.js", () => ({ TrayChannel: class { publish = publish; close() {} } }));
vi.mock("../../src/cli/terminal.js", () => ({ printLine: vi.fn(), printError: vi.fn() }));

// Spec: papercuts 1: a refused pairing keeps its explanation and one recovery action after restart.
it.each([
  ["en-GB", "The server no longer knows this PC"],
  ["de-DE", "Der Server kennt diesen PC nicht mehr"],
])("explains the refused pairing in %s, including after restart", async (locale, label) => {
  const options = new Intl.DateTimeFormat().resolvedOptions();
  vi.spyOn(Intl.DateTimeFormat.prototype, "resolvedOptions").mockReturnValue({ ...options, locale });
  const dataDirectory = temporaryDirectory("run-refused");
  const origin = parseServerOrigin("https://dmw.example.invalid");
  const directory = serverDataDirectory(dataDirectory, origin);
  const configuration = parseConfiguration(`[[servers]]\norigin = "${origin}"\n${builtInAgentsOffToml}`, "fictional.toml");
  context.mockReturnValue({ configuration, paths: { dataDirectory, configurationFile: "fictional.toml" }, logger: silentLogger });
  writePairingRecord(directory, { server_origin: origin, connector_id: "fictional-pc", public_key: "fictional", paired_at: "2026-10-29T10:00:00Z" });
  const logs = path.join(dataDirectory, "logs");
  fs.mkdirSync(logs);
  run.mockImplementation(() => {
    fs.writeFileSync(path.join(logs, "connector.jsonl"), JSON.stringify({ event: "connector_stopping", server: origin, connector_id: "fictional-pc", reason: "authentication_refused" }) + "\n");
    return Promise.resolve("authentication_refused");
  });
  expect(await runCommand({ tray: true })).toBe(1);
  const expected = { summary: { level: "needs_you", label, detail: null, action: "pair_again" }, server: origin };
  expect(publish.mock.lastCall?.[0]).toMatchObject(expected);

  await expect(runCommand({ tray: true })).rejects.toThrow("not paired");
  expect(publish.mock.lastCall?.[0]).toMatchObject(expected);

  writePairingRecord(directory, { server_origin: origin, connector_id: "fictional-new-pc", public_key: "fictional-new-key", paired_at: "2026-10-30T00:00:00Z" });
  fs.appendFileSync(path.join(logs, "connector.jsonl"), JSON.stringify({ event: "paired", server: origin, connector_id: "fictional-new-pc" }) + "\n");
  run.mockResolvedValue("shutdown");
  expect(await runCommand({ tray: true })).toBe(0);
});

// Spec: the no-delete steer/R2-S1: A's late refusal leaves replacement B startable in the tray.
it.each(["authentication_refused", "revoked"])("keeps a replacement startable after the old runtime reports %s", async (reason) => {
  const dataDirectory = temporaryDirectory("run-replaced");
  const origin = parseServerOrigin("https://dmw.example.invalid");
  const directory = serverDataDirectory(dataDirectory, origin);
  const configuration = parseConfiguration(`[[servers]]\norigin = "${origin}"\n${builtInAgentsOffToml}`, "fictional.toml");
  context.mockReturnValue({ configuration, paths: { dataDirectory, configurationFile: "fictional.toml" }, logger: silentLogger });
  writePairingRecord(directory, { server_origin: origin, connector_id: "fictional-old-pc", public_key: "fictional-old", paired_at: "2026-10-29T10:00:00Z" });
  run.mockImplementation(() => {
    writePairingRecord(directory, { server_origin: origin, connector_id: "fictional-new-pc", public_key: "fictional-new", paired_at: "2026-10-30T00:00:00Z" });
    const logs = path.join(dataDirectory, "logs");
    fs.mkdirSync(logs);
    fs.writeFileSync(path.join(logs, "connector.jsonl"), [
      { event: "paired", server: origin, connector_id: "fictional-new-pc" },
      { event: "connector_stopping", server: origin, connector_id: "fictional-old-pc", reason },
    ].map((event) => JSON.stringify(event)).join("\n") + "\n");
    return Promise.resolve(reason);
  });
  expect(await runCommand({ tray: true })).toBe(1);
  expect(publish.mock.lastCall?.[0]).toMatchObject({ summary: { level: "error", label: "Disconnected", detail: null }, server: origin });
  expect(publish.mock.lastCall?.[0]).not.toHaveProperty("summary.action");
  run.mockResolvedValue("shutdown");
  expect(await runCommand({ tray: true })).toBe(0);
});
