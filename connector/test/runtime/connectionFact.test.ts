import fs from "node:fs";
import path from "node:path";

import { afterEach, describe, expect, it } from "vitest";

import { parseConfiguration } from "../../src/config/loadConfiguration.js";
import { parseServerOrigin } from "../../src/config/serverOrigin.js";
import { DeviceIdentity } from "../../src/identity/deviceIdentity.js";
import { writePairingRecord, type PairingRecord } from "../../src/identity/pairingRecord.js";
import { RotatingFileSink, StructuredLogger } from "../../src/logging/logger.js";
import { runConnector } from "../../src/runtime/connectorRuntime.js";
import { FakeHubServer } from "../fakes/fakeHubServer.js";
import { builtInAgentsOffToml, eventually, temporaryDirectory } from "../support/fixtures.js";
import { InMemorySecretStore } from "../support/inMemorySecretStore.js";

const connectorId = "0192f0d0-9999-7000-8000-000000000019";

const stops: (() => Promise<void>)[] = [];

afterEach(async () => {
  for (const stop of stops.splice(0)) await stop();
});

/** The record `status --wait-connected` reads, as the file the running connector keeps (C1-F4). */
function recordIn(serverDirectory: string): Record<string, unknown> | null {
  const file = path.join(serverDirectory, "connection.json");
  return fs.existsSync(file) ? (JSON.parse(fs.readFileSync(file, "utf8")) as Record<string, unknown>) : null;
}

/** The real connector runtime against a scripted hub: a fictional pairing, no agents. */
async function startConnector(before?: (serverDirectory: string) => void) {
  const identity = DeviceIdentity.generate();
  const hub = new FakeHubServer({ connectorId, publicKeyBase64Url: identity.publicKeyBase64Url() });
  const origin = parseServerOrigin(await hub.origin());
  const deviceKeys = new InMemorySecretStore();
  identity.save(deviceKeys, origin);
  const dataDirectory = temporaryDirectory("connection-fact");
  const serverDirectory = path.join(dataDirectory, "server");
  fs.mkdirSync(serverDirectory, { recursive: true });
  const pairing: PairingRecord = { server_origin: origin, connector_id: connectorId, public_key: identity.publicKeyBase64Url(), paired_at: "2026-11-07T08:00:00.000Z" };
  writePairingRecord(serverDirectory, pairing);
  before?.(serverDirectory);
  const configuration = parseConfiguration(`[tool_consent.page]\nopen_browser = "never"\n\n${builtInAgentsOffToml}`, "connection.toml");
  const stop = new AbortController();
  const sink = new RotatingFileSink(path.join(dataDirectory, "logs", "connector.jsonl"), configuration.logging.maximum_file_bytes, configuration.logging.files_kept);
  const stopped = runConnector(
    {
      configuration,
      configurationFile: path.join(dataDirectory, "connector.toml"),
      origin,
      pairing,
      dataDirectory,
      serverDirectory,
      apiKeyStore: new InMemorySecretStore(),
      deviceKeyStore: deviceKeys,
      logger: new StructuredLogger(sink, { server: origin }),
    },
    stop.signal,
  );
  // What the runtime left while it started, before any connection.
  const atStart = recordIn(serverDirectory);
  let ended = false;
  const end = async (): Promise<void> => {
    if (ended) return;
    ended = true;
    stop.abort();
    await stopped;
    await hub.stop();
  };
  stops.push(end);
  return { hub, serverDirectory, atStart, end };
}

describe("the running connector's record of its own connection (C1-F4)", () => {
  // Spec: design note I1: "connected" is what this process's hub said, for this pairing's
  // connector ID; the record goes when the process stops, so a stopped one never reads as connected.
  it("records its ready connection with its connector ID and process, and removes it when it stops", async () => {
    const { serverDirectory, end } = await startConnector();
    await eventually(() => recordIn(serverDirectory)?.["hub"] === "ready", 10_000);
    expect(recordIn(serverDirectory)).toMatchObject({ format: "dmw-connector-connection/1", connector_id: connectorId, process_id: process.pid, hub: "ready", at: expect.any(String) as unknown });
    await end();
    expect(recordIn(serverDirectory)).toBeNull();
  });

  // Spec: design note A3: a connector that crashed left "ready" under a process ID the next one
  // happens to get; that record never stands for the next process before its own hub is ready.
  it("never lets a crashed connector's ready record stand for the next one", async () => {
    const leftover = { format: "dmw-connector-connection/1", connector_id: connectorId, process_id: process.pid, hub: "ready", at: "2026-11-07T07:00:00.000Z" };
    const { atStart, serverDirectory } = await startConnector((directory) => {
      fs.writeFileSync(path.join(directory, "connection.json"), JSON.stringify(leftover));
    });
    expect(atStart?.["hub"] === "ready").toBe(false);
    await eventually(() => recordIn(serverDirectory)?.["hub"] === "ready", 10_000);
    expect(recordIn(serverDirectory)?.["at"]).not.toBe(leftover.at);
  });
});
