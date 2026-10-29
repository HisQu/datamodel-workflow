import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { selectServer, UsageError } from "../../src/cli/commandContext.js";
import { loadConfiguration } from "../../src/config/loadConfiguration.js";
import { serverDataDirectory } from "../../src/config/paths.js";
import { parseServerOrigin } from "../../src/config/serverOrigin.js";
import { writePairingRecord } from "../../src/identity/pairingRecord.js";
import { temporaryDirectory } from "../support/fixtures.js";

const demo = "http://localhost:5173";
const hosted = "https://dmw.example.invalid";

/** A connector.toml listing `servers`, each paired at the given time or not at all. Fictional servers only. */
function connectorWith(servers: readonly { origin: string; pairedAt: string | null }[]) {
  const directory = temporaryDirectory("select-server");
  const configurationFile = path.join(directory, "connector.toml");
  fs.writeFileSync(configurationFile, servers.map(({ origin }) => `[[servers]]\norigin = "${origin}"\n`).join("\n"), "utf8");
  const paths = { configurationFile, dataDirectory: path.join(directory, "data") };
  for (const { origin, pairedAt } of servers) {
    if (pairedAt === null) continue;
    writePairingRecord(serverDataDirectory(paths.dataDirectory, parseServerOrigin(origin)), { server_origin: origin, connector_id: "fictional-connector", public_key: "fictional-key", paired_at: pairedAt });
  }
  return { paths, configuration: loadConfiguration(configurationFile) };
}

describe("the server a command serves (F118)", () => {
  it("is the one paired last when several are configured, so the tray's run after pairing serves it", () => {
    const context = connectorWith([{ origin: demo, pairedAt: "2026-10-27T10:00:00.000Z" }, { origin: hosted, pairedAt: "2026-10-29T03:30:58.000Z" }]);
    expect(selectServer(context, {}).origin).toBe(hosted);
    const repaired = connectorWith([{ origin: demo, pairedAt: "2026-10-29T05:00:00.000Z" }, { origin: hosted, pairedAt: "2026-10-29T03:30:58.000Z" }]);
    expect(selectServer(repaired, {}).origin).toBe(demo);
  });

  it("is --server when given, and the only one when one is configured, paired or not", () => {
    const context = connectorWith([{ origin: demo, pairedAt: "2026-10-27T10:00:00.000Z" }, { origin: hosted, pairedAt: "2026-10-29T03:30:58.000Z" }]);
    expect(selectServer(context, { server: demo }).origin).toBe(demo);
    expect(selectServer(connectorWith([{ origin: hosted, pairedAt: null }]), {}).origin).toBe(hosted);
  });

  it("asks to pair when none is configured, or several are and none is paired", () => {
    expect(() => selectServer(connectorWith([]), {})).toThrow(UsageError);
    expect(() => selectServer(connectorWith([{ origin: demo, pairedAt: null }, { origin: hosted, pairedAt: null }]), {})).toThrow(/paired with none/);
  });
});
