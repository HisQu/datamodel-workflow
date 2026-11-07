import { beforeEach, expect, it, vi } from "vitest";

import { runCommand } from "../../src/cli/commands/runCommand.js";
import { parseConfiguration } from "../../src/config/loadConfiguration.js";
import { serverDataDirectory } from "../../src/config/paths.js";
import { parseServerOrigin } from "../../src/config/serverOrigin.js";
import { silentLogger } from "../../src/logging/logger.js";
import { builtInAgentsOffToml, temporaryDirectory } from "../support/fixtures.js";
import { InMemorySecretStore } from "../support/inMemorySecretStore.js";
import { pairThisPc } from "../support/pairingFixtures.js";

const { context, run, migrate } = vi.hoisted(() => ({ context: vi.fn(), run: vi.fn(), migrate: vi.fn() }));
vi.mock("../../src/cli/commandContext.js", async (original) => ({ ...await original<object>(), createCommandContext: context }));
vi.mock("../../src/runtime/connectorRuntime.js", async (original) => ({ ...await original<object>(), runConnector: run }));
vi.mock("../../src/cli/setupMigrationAtStart.js", () => ({ migrateAgentSetupsAtStart: migrate }));
vi.mock("../../src/cli/terminal.js", () => ({ printLine: vi.fn(), printError: vi.fn() }));

const origin = parseServerOrigin("https://dmw.example.invalid");

function fictionalPc(paired: boolean) {
  const dataDirectory = temporaryDirectory("run-setup-migration");
  const deviceKeys = new InMemorySecretStore();
  const configuration = parseConfiguration(`[[servers]]\norigin = "${origin}"\n${builtInAgentsOffToml}`, "fictional.toml");
  if (paired) pairThisPc(serverDataDirectory(dataDirectory, origin), origin, deviceKeys, "fictional-pc", { pairedAt: "2026-11-07T08:00:00Z" });
  context.mockReturnValue({ configuration, paths: { dataDirectory, configurationFile: "fictional.toml" }, deviceKeys, logger: silentLogger });
  return configuration;
}

beforeEach(() => {
  migrate.mockReset();
  run.mockReset();
});

// Spec: decision 1 A and the lead (7 Nov 09:56): `run` migrates the agents' setup once, before the runtime
// starts any agent, and the runtime runs with the configuration the migration leaves, not the one loaded before.
it("migrates the agents' setup before the runtime starts, and runs with the configuration it leaves", async () => {
  const loaded = fictionalPc(true);
  const migrated = { ...loaded };
  migrate.mockResolvedValue(migrated);
  run.mockResolvedValue("shutdown");
  expect(await runCommand({})).toBe(0);
  expect(migrate).toHaveBeenCalledTimes(1);
  const runOptions = run.mock.lastCall?.[0] as { readonly configuration?: unknown } | undefined;
  expect(runOptions?.configuration).toBe(migrated);
  expect(migrate.mock.invocationCallOrder[0]).toBeLessThan(run.mock.invocationCallOrder[0] ?? 0);
});

// Spec: the lead (7 Nov 10:16): a PC whose pairing doesn't count never reaches the migration; it migrates at its
// first run after pairing again (design note A25).
it("never migrates on a PC whose pairing doesn't count", async () => {
  fictionalPc(false);
  await expect(runCommand({})).rejects.toThrow("not paired");
  expect(migrate).not.toHaveBeenCalled();
});
