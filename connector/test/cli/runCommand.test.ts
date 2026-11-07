import fs from "node:fs";
import path from "node:path";

import { expect, it, vi } from "vitest";

import { runCommand } from "../../src/cli/commands/runCommand.js";
import { parseConfiguration } from "../../src/config/loadConfiguration.js";
import { serverDataDirectory } from "../../src/config/paths.js";
import { parseServerOrigin } from "../../src/config/serverOrigin.js";
import { DeviceIdentity } from "../../src/identity/deviceIdentity.js";
import { recordPairingEnd, writeActiveServer } from "../../src/identity/pairingRecord.js";
import { silentLogger } from "../../src/logging/logger.js";
import { SecretStoreUnavailableError } from "../../src/secrets/secretStore.js";
import { builtInAgentsOffToml, temporaryDirectory } from "../support/fixtures.js";
import { InMemorySecretStore } from "../support/inMemorySecretStore.js";
import { pairThisPc } from "../support/pairingFixtures.js";

const { context, run, publish } = vi.hoisted(() => ({ context: vi.fn(), run: vi.fn(), publish: vi.fn() }));
vi.mock("../../src/cli/commandContext.js", async (original) => ({ ...await original<object>(), createCommandContext: context }));
vi.mock("../../src/runtime/connectorRuntime.js", async (original) => ({ ...await original<object>(), runConnector: run }));
vi.mock("../../src/cli/trayChannel.js", () => ({ TrayChannel: class { publish = publish; close() {} } }));
// The setup migration has its own tests (runCommandSetupMigration.test.ts); here it would write `fictional.toml`.
vi.mock("../../src/cli/setupMigrationAtStart.js", () => ({ migrateAgentSetupsAtStart: (context: { configuration: unknown }) => Promise.resolve(context.configuration) }));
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
  const deviceKeys = new InMemorySecretStore();
  const configuration = parseConfiguration(`[[servers]]\norigin = "${origin}"\n${builtInAgentsOffToml}`, "fictional.toml");
  context.mockReturnValue({ configuration, paths: { dataDirectory, configurationFile: "fictional.toml" }, deviceKeys, logger: silentLogger });
  pairThisPc(directory, origin, deviceKeys, "fictional-pc", { pairedAt: "2026-10-29T10:00:00Z" });
  run.mockImplementation(() => {
    fs.writeFileSync(path.join(directory, "pairing-ended-fictional-pc.json"), JSON.stringify({ reason: "authentication_refused", at: "2026-10-30T00:00:00Z" }));
    return Promise.resolve("authentication_refused");
  });
  expect(await runCommand({ tray: true })).toBe(1);
  const expected = { summary: { level: "needs_you", label, detail: null, action: "pair_again" }, server: origin };
  expect(publish.mock.lastCall?.[0]).toMatchObject(expected);

  await expect(runCommand({ tray: true })).rejects.toThrow("not paired");
  expect(publish.mock.lastCall?.[0]).toMatchObject(expected);

  pairThisPc(directory, origin, deviceKeys, "fictional-new-pc", { pairedAt: "2026-10-30T00:00:00Z" });
  run.mockResolvedValue("shutdown");
  expect(await runCommand({ tray: true })).toBe(0);
});

// Spec: F118/R3-S2: the tray describes the next selected server, with --server taking precedence.
it.each([[false, true], [false, false], [true, false]])("resolves final recovery through server selection (explicit: %s, already configured: %s)", async (explicit, configured) => {
  const dataDirectory = temporaryDirectory("run-active-server");
  const first = parseServerOrigin("https://first.example.invalid");
  const second = parseServerOrigin("https://second.example.invalid");
  const deviceKeys = new InMemorySecretStore();
  const servers = `[[servers]]\norigin = "${first}"\n[[servers]]\norigin = "${second}"\n`;
  const configuration = parseConfiguration(`${configured ? servers : `[[servers]]\norigin = "${first}"\n`}${builtInAgentsOffToml}`, "fictional.toml");
  context.mockReturnValue({ configuration, paths: { dataDirectory, configurationFile: "fictional.toml" }, deviceKeys, logger: silentLogger });
  pairThisPc(serverDataDirectory(dataDirectory, first), first, deviceKeys, "fictional-first-pc", { pairedAt: "2026-10-29T10:00:00Z" });
  writeActiveServer(dataDirectory, first);
  run.mockImplementation(() => {
    pairThisPc(serverDataDirectory(dataDirectory, second), second, deviceKeys, "fictional-second-pc", { pairedAt: "2026-10-30T00:00:00Z" });
    writeActiveServer(dataDirectory, second);
    context.mockReturnValue({ configuration: parseConfiguration(`${servers}${builtInAgentsOffToml}`, "fictional.toml"), paths: { dataDirectory, configurationFile: "fictional.toml" }, deviceKeys, logger: silentLogger });
    fs.writeFileSync(path.join(serverDataDirectory(dataDirectory, first), "pairing-ended-fictional-first-pc.json"), JSON.stringify({ reason: "revoked", at: "2026-10-30T00:00:00Z" }));
    return Promise.resolve("revoked");
  });
  const flags = { tray: true, ...(explicit ? { server: first } : {}) };
  expect(await runCommand(flags)).toBe(1);
  if (explicit) {
    expect(publish.mock.lastCall?.[0]).toMatchObject({ server: first, summary: { action: "pair_again" } });
    await expect(runCommand(flags)).rejects.toThrow("not paired");
  } else {
    expect(publish.mock.lastCall?.[0]).toMatchObject({ server: second });
    expect(publish.mock.lastCall?.[0]).not.toHaveProperty("summary.action");
    run.mockResolvedValue("shutdown");
    expect(await runCommand(flags)).toBe(0);
    expect(run.mock.lastCall?.[0]).toMatchObject({ origin: second });
  }
});

// Spec: the no-delete steer/R2-S1: A's late refusal leaves replacement B startable in the tray.
it.each(["authentication_refused", "revoked"])("keeps a replacement startable after the old runtime reports %s", async (reason) => {
  const dataDirectory = temporaryDirectory("run-replaced");
  const origin = parseServerOrigin("https://dmw.example.invalid");
  const directory = serverDataDirectory(dataDirectory, origin);
  const deviceKeys = new InMemorySecretStore();
  const configuration = parseConfiguration(`[[servers]]\norigin = "${origin}"\n${builtInAgentsOffToml}`, "fictional.toml");
  context.mockReturnValue({ configuration, paths: { dataDirectory, configurationFile: "fictional.toml" }, deviceKeys, logger: silentLogger });
  pairThisPc(directory, origin, deviceKeys, "fictional-old-pc", { pairedAt: "2026-10-29T10:00:00Z" });
  run.mockImplementation(() => {
    pairThisPc(directory, origin, deviceKeys, "fictional-new-pc", { pairedAt: "2026-10-30T00:00:00Z" });
    fs.writeFileSync(path.join(directory, "pairing-ended-fictional-old-pc.json"), JSON.stringify({ reason, at: "2026-10-30T00:00:00Z" }));
    return Promise.resolve(reason);
  });
  expect(await runCommand({ tray: true })).toBe(1);
  expect(publish.mock.lastCall?.[0]).toMatchObject({ summary: { level: "error", label: "Disconnected", detail: null }, server: origin });
  expect(publish.mock.lastCall?.[0]).not.toHaveProperty("summary.action");
  run.mockResolvedValue("shutdown");
  expect(await runCommand({ tray: true })).toBe(0);
});

// Spec: C1-F4: run starts only with a pairing that counts; without the paired key it says to pair again and never connects.
it.each([
  ["the key it holds is not the paired one", () => DeviceIdentity.generate()],
  ["it holds no key for the pairing", () => null],
])("does not start where %s", async (_case, heldKey) => {
  const dataDirectory = temporaryDirectory("run-key");
  const origin = parseServerOrigin("https://dmw.example.invalid");
  const deviceKeys = new InMemorySecretStore();
  const configuration = parseConfiguration(`[[servers]]\norigin = "${origin}"\n${builtInAgentsOffToml}`, "fictional.toml");
  context.mockReturnValue({ configuration, paths: { dataDirectory, configurationFile: "fictional.toml" }, deviceKeys, logger: silentLogger });
  pairThisPc(serverDataDirectory(dataDirectory, origin), origin, deviceKeys, "fictional-pc", { heldKey: heldKey() });
  run.mockClear();
  run.mockResolvedValue("shutdown");

  await expect(runCommand({ tray: true })).rejects.toThrow(`Run: dmw-connector pair ${origin}`);

  expect(run).not.toHaveBeenCalled();
  expect(publish.mock.lastCall?.[0]).toMatchObject({ summary: { level: "needs_you", label: "Not connected to DMW yet" }, server: origin });
});

// Spec: CN-2 / Q-48: an ended pairing is explained without the keychain, so a PC without one still learns to pair again.
it("explains an ended pairing without asking the keychain", async () => {
  const dataDirectory = temporaryDirectory("run-no-keychain");
  const origin = parseServerOrigin("https://dmw.example.invalid");
  const directory = serverDataDirectory(dataDirectory, origin);
  const deviceKeys = new InMemorySecretStore();
  pairThisPc(directory, origin, deviceKeys, "fictional-pc");
  recordPairingEnd(directory, "fictional-pc", "revoked");
  vi.spyOn(deviceKeys, "read").mockImplementation(() => { throw new SecretStoreUnavailableError(new Error("fictional: no keychain")); });
  const configuration = parseConfiguration(`[[servers]]\norigin = "${origin}"\n${builtInAgentsOffToml}`, "fictional.toml");
  context.mockReturnValue({ configuration, paths: { dataDirectory, configurationFile: "fictional.toml" }, deviceKeys, logger: silentLogger });

  await expect(runCommand({ tray: true })).rejects.toThrow("not paired");

  expect(publish.mock.lastCall?.[0]).toMatchObject({ summary: { action: "pair_again" }, server: origin });
});
