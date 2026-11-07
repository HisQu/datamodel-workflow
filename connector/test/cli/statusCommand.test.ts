import fs from "node:fs";
import path from "node:path";

import { expect, it, vi } from "vitest";

import { statusCommand } from "../../src/cli/commands/statusCommand.js";
import { parseConfiguration } from "../../src/config/loadConfiguration.js";
import { serverDataDirectory } from "../../src/config/paths.js";
import { DeviceIdentity } from "../../src/identity/deviceIdentity.js";
import { writePairingRecord } from "../../src/identity/pairingRecord.js";
import { ProcessLock } from "../../src/runtime/processLock.js";
import { SecretStoreUnavailableError } from "../../src/secrets/secretStore.js";
import { builtInAgentsOffToml, temporaryDirectory, testConfiguration, useFakeAgent } from "../support/fixtures.js";
import { InMemorySecretStore } from "../support/inMemorySecretStore.js";
import { pairThisPc } from "../support/pairingFixtures.js";

const { context, lines } = vi.hoisted(() => ({ context: vi.fn(), lines: vi.fn() }));
vi.mock("../../src/cli/commandContext.js", () => ({ createCommandContext: context, withCommandGta: (_context: unknown, read: (gta: { identity: null }) => unknown) => Promise.resolve(read({ identity: null })) }));
vi.mock("../../src/cli/terminal.js", () => ({ printLine: lines }));

/** The status line of `origin`'s pairing. */
function serverLine(origin: string): string | undefined {
  return (lines.mock.calls.flat() as string[]).find((line) => line.startsWith(`  ${origin}:`));
}

// Spec: CW-4 says the connector's recorded revocation is shown as revoked; a new pairing supersedes it.
it("shows a durable revocation without logs and ignores an old runtime's mark after re-pairing", async () => {
  const dataDirectory = temporaryDirectory("status-revoked");
  const origin = "https://dmw.example.invalid";
  const deviceKeys = new InMemorySecretStore();
  const configuration = parseConfiguration(`[[servers]]\norigin = "${origin}"\n${builtInAgentsOffToml}`, "fictional.toml");
  context.mockReturnValue({ configuration, paths: { dataDirectory, configurationFile: "fictional.toml" }, deviceKeys });
  const directory = serverDataDirectory(dataDirectory, origin);
  const oldPairing = { server_origin: origin, connector_id: "fictional-old", public_key: "fictional", paired_at: "2026-10-29T10:00:00Z" };
  writePairingRecord(directory, oldPairing);
  fs.writeFileSync(path.join(directory, "pairing-ended-fictional-old.json"), JSON.stringify({ reason: "revoked", at: "2026-10-30T00:00:00Z" }));
  // The stop reason is known before the revoked process finishes closing its agents.
  const lock = ProcessLock.acquire(serverDataDirectory(dataDirectory, origin));
  try {
    lines.mockClear();
    await statusCommand({});
    expect(serverLine(origin)).toContain("revoked; pair again");
  } finally {
    lock.release();
  }
  lines.mockClear();
  pairThisPc(directory, origin, deviceKeys, "fictional-new");
  fs.writeFileSync(path.join(directory, "pairing-ended-fictional-old.json"), JSON.stringify({ reason: "revoked", at: "2026-10-30T00:00:00Z" }));
  await statusCommand({});
  expect(serverLine(origin)).toContain("paired as fictional-new");
});

// Spec: C1-F4: status answers as pair and run do: a pairing whose key this PC doesn't hold is not "paired"; status still answers without a keychain.
it.each([
  ["the key it holds is not the paired one", (): DeviceIdentity | null | undefined => DeviceIdentity.generate(), false, "this PC's device key is not the paired one; pair again"],
  ["it holds no key for the pairing", (): DeviceIdentity | null | undefined => null, false, "no device key on this PC; pair again"],
  ["the keychain can't be read", (): DeviceIdentity | null | undefined => undefined, true, "paired, but no usable keychain to check its device key"],
] as const)("says so where %s", async (_case, heldKey, keychainUnavailable, expected) => {
  const dataDirectory = temporaryDirectory("status-key");
  const origin = "https://dmw.example.invalid";
  const deviceKeys = new InMemorySecretStore();
  const configuration = parseConfiguration(`[[servers]]\norigin = "${origin}"\n${builtInAgentsOffToml}`, "fictional.toml");
  context.mockReturnValue({ configuration, paths: { dataDirectory, configurationFile: "fictional.toml" }, deviceKeys });
  pairThisPc(serverDataDirectory(dataDirectory, origin), origin, deviceKeys, "fictional-pc", { heldKey: heldKey() });
  if (keychainUnavailable) vi.spyOn(deviceKeys, "read").mockImplementation(() => { throw new SecretStoreUnavailableError(new Error("fictional: no keychain")); });
  lines.mockClear();

  expect(await statusCommand({})).toBe(0);

  expect(serverLine(origin)).toContain(expected);
  expect(serverLine(origin)).not.toContain("paired as");
});

// Spec: CW-2. An agent whose login expired answers `initialize` as ever; status opens the session that tells, and never says it is ready.
it("says an agent whose session asks for a login is not signed in, not ready", async () => {
  const configuration = testConfiguration();
  configuration.api_routes = {};
  context.mockReturnValue({ configuration, paths: { dataDirectory: temporaryDirectory("status-login"), configurationFile: "fictional.toml" } });
  useFakeAgent("auth_required");
  lines.mockClear();
  await statusCommand({});
  const agentLine = (lines.mock.calls.flat() as string[]).find((line) => line.startsWith("  fake ("));
  expect(agentLine).toContain("not signed in");
  expect(agentLine).not.toContain("ready");
});
