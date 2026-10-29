import fs from "node:fs";
import path from "node:path";

import { expect, it, vi } from "vitest";

import { statusCommand } from "../../src/cli/commands/statusCommand.js";
import { parseConfiguration } from "../../src/config/loadConfiguration.js";
import { serverDataDirectory } from "../../src/config/paths.js";
import { writePairingRecord } from "../../src/identity/pairingRecord.js";
import { ProcessLock } from "../../src/runtime/processLock.js";
import { builtInAgentsOffToml, temporaryDirectory } from "../support/fixtures.js";

const { context, lines } = vi.hoisted(() => ({ context: vi.fn(), lines: vi.fn() }));
vi.mock("../../src/cli/commandContext.js", () => ({ createCommandContext: context, withCommandGta: (_context: unknown, read: (gta: { identity: null }) => unknown) => Promise.resolve(read({ identity: null })) }));
vi.mock("../../src/cli/terminal.js", () => ({ printLine: lines }));

// Spec: CW-4 says the connector's recorded revocation is shown as revoked; a new pairing supersedes it.
it("reads revocation from the existing rotated stop log, scoped to the server and current pairing", async () => {
  const dataDirectory = temporaryDirectory("status-revoked");
  const origin = "https://dmw.example.invalid";
  const configuration = parseConfiguration(`[[servers]]\norigin = "${origin}"\n${builtInAgentsOffToml}`, "fictional.toml");
  context.mockReturnValue({ configuration, paths: { dataDirectory, configurationFile: "fictional.toml" } });
  const logs = path.join(dataDirectory, "logs");
  fs.mkdirSync(logs);
  const oldPairing = { server_origin: origin, connector_id: "fictional-old", public_key: "fictional", paired_at: "2026-10-29T10:00:00Z" };
  writePairingRecord(serverDataDirectory(dataDirectory, origin), oldPairing);
  fs.writeFileSync(path.join(logs, "connector.jsonl.1"), JSON.stringify({ event: "connector_stopping", server: origin, reason: "revoked" }) + "\n");
  fs.writeFileSync(path.join(logs, "connector.jsonl"), JSON.stringify({ event: "connector_stopping", server: "https://other.example.invalid", reason: "shutdown" }) + "\npartial");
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
  fs.writeFileSync(path.join(logs, "connector.jsonl"), JSON.stringify({ event: "paired", connector_id: newPairing.connector_id }) + "\n");
  fs.appendFileSync(path.join(logs, "connector.jsonl"), JSON.stringify({ event: "connector_stopping", server: origin, connector_id: oldPairing.connector_id, reason: "revoked" }) + "\n");
  await statusCommand({});
  expect(lines.mock.calls.flat().find((line: string) => line.startsWith(`  ${origin}:`))).toContain("paired as fictional-new");
});
