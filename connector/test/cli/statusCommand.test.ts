import fs from "node:fs";
import path from "node:path";

import { expect, it, vi } from "vitest";

import { statusCommand } from "../../src/cli/commands/statusCommand.js";
import { parseConfiguration } from "../../src/config/loadConfiguration.js";
import { serverDataDirectory } from "../../src/config/paths.js";
import { writePairingRecord } from "../../src/identity/pairingRecord.js";
import { ProcessLock } from "../../src/runtime/processLock.js";
import { builtInAgentsOffToml, temporaryDirectory, testConfiguration, useFakeAgent } from "../support/fixtures.js";

const { context, lines } = vi.hoisted(() => ({ context: vi.fn(), lines: vi.fn() }));
vi.mock("../../src/cli/commandContext.js", () => ({ createCommandContext: context, withCommandGta: (_context: unknown, read: (gta: { identity: null }) => unknown) => Promise.resolve(read({ identity: null })) }));
vi.mock("../../src/cli/terminal.js", () => ({ printLine: lines }));

// Spec: CW-4 says the connector's recorded revocation is shown as revoked; a new pairing supersedes it.
it("shows a durable revocation without logs and ignores an old runtime's mark after re-pairing", async () => {
  const dataDirectory = temporaryDirectory("status-revoked");
  const origin = "https://dmw.example.invalid";
  const configuration = parseConfiguration(`[[servers]]\norigin = "${origin}"\n${builtInAgentsOffToml}`, "fictional.toml");
  context.mockReturnValue({ configuration, paths: { dataDirectory, configurationFile: "fictional.toml" } });
  const directory = serverDataDirectory(dataDirectory, origin);
  const oldPairing = { server_origin: origin, connector_id: "fictional-old", public_key: "fictional", paired_at: "2026-10-29T10:00:00Z" };
  writePairingRecord(directory, oldPairing);
  fs.writeFileSync(path.join(directory, "pairing-ended-fictional-old.json"), JSON.stringify({ reason: "revoked", at: "2026-10-30T00:00:00Z" }));
  // The stop reason is known before the revoked process finishes closing its agents.
  const lock = ProcessLock.acquire(serverDataDirectory(dataDirectory, origin));
  try {
    await statusCommand({});
    expect(lines.mock.calls.flat().find((line: string) => line.startsWith(`  ${origin}:`))).toContain("revoked; pair again");
  } finally {
    lock.release();
  }
  lines.mockClear();
  const newPairing = { ...oldPairing, connector_id: "fictional-new" };
  writePairingRecord(serverDataDirectory(dataDirectory, origin), newPairing);
  fs.writeFileSync(path.join(directory, "pairing-ended-fictional-old.json"), JSON.stringify({ reason: "revoked", at: "2026-10-30T00:00:00Z" }));
  await statusCommand({});
  expect(lines.mock.calls.flat().find((line: string) => line.startsWith(`  ${origin}:`))).toContain("paired as fictional-new");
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
