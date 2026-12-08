import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { selectServer, UsageError } from "../../src/cli/commandContext.js";
import { loadConfiguration } from "../../src/config/loadConfiguration.js";
import { serverDataDirectory } from "../../src/config/paths.js";
import { parseServerOrigin } from "../../src/config/serverOrigin.js";
import { clearActiveServer, readActiveServer, writeActiveServer, writePairingRecord } from "../../src/identity/pairingRecord.js";
import { temporaryDirectory } from "../support/fixtures.js";

const demo = "http://localhost:5173";
const hosted = "https://dmw.example.invalid";

/**
 * A connector.toml listing `servers`, each paired at the given time or not at all, and the server
 * pairing recorded as active, if any. Fictional servers only.
 */
function connectorWith(servers: readonly { origin: string; pairedAt: string | null }[], active: string | null = null) {
  const directory = temporaryDirectory("select-server");
  const configurationFile = path.join(directory, "connector.toml");
  fs.writeFileSync(configurationFile, servers.map(({ origin }) => `[[servers]]\norigin = "${origin}"\n`).join("\n"), "utf8");
  const paths = { configurationFile, dataDirectory: path.join(directory, "data") };
  for (const { origin, pairedAt } of servers) {
    if (pairedAt === null) continue;
    writePairingRecord(serverDataDirectory(paths.dataDirectory, parseServerOrigin(origin)), { server_origin: origin, connector_id: "fictional-connector", public_key: "fictional-key", paired_at: pairedAt });
  }
  if (active !== null) writeActiveServer(paths.dataDirectory, active);
  return { paths, configuration: loadConfiguration(configurationFile) };
}

describe("the server a command serves (F118)", () => {
  it("is the one pairing recorded last, even when a clock that ran ahead dated another pairing later", () => {
    const aheadThenFixed = connectorWith([{ origin: demo, pairedAt: "2026-11-30T10:00:00.000Z" }, { origin: hosted, pairedAt: "2026-10-29T03:30:58.000Z" }], hosted);
    expect(selectServer(aheadThenFixed, {}).origin).toBe(hosted);
    const sameSecond = connectorWith([{ origin: demo, pairedAt: "2026-10-29T03:30:58.000Z" }, { origin: hosted, pairedAt: "2026-10-29T03:30:58.000Z" }], demo);
    expect(selectServer(sameSecond, {}).origin).toBe(demo);
    // Spec: a refused credential drops its pairing, but the tray still serves that server to pair again.
    // keeps serving the active server after its pairing was refused.
    {
      const context = connectorWith([{ origin: demo, pairedAt: "2026-10-27T10:00:00Z" }, { origin: hosted, pairedAt: null }], hosted);
      expect(selectServer(context, {}).origin).toBe(hosted);
    }
  });

  it("is the latest pairing time for pairings made before the record existed (connector 0.1.0), so the tray's run serves it", () => {
    const before = connectorWith([{ origin: demo, pairedAt: "2026-10-27T10:00:00.000Z" }, { origin: hosted, pairedAt: "2026-10-29T03:30:58.000Z" }]);
    expect(selectServer(before, {}).origin).toBe(hosted);
  });

  it("is --server when given, and the only one when one is configured, paired or not", () => {
    const context = connectorWith([{ origin: demo, pairedAt: "2026-10-27T10:00:00.000Z" }, { origin: hosted, pairedAt: "2026-10-29T03:30:58.000Z" }], hosted);
    expect(selectServer(context, { server: demo }).origin).toBe(demo);
    expect(selectServer(connectorWith([{ origin: hosted, pairedAt: null }]), {}).origin).toBe(hosted);
  });

  it("asks to pair when none is configured, or none is paired and no active server is recorded", () => {
    expect(() => selectServer(connectorWith([]), {})).toThrow(UsageError);
    expect(() => selectServer(connectorWith([{ origin: demo, pairedAt: null }, { origin: hosted, pairedAt: null }]), {})).toThrow(/paired with none/);
  });

  it("loses the record when its server is forgotten, not when another is", () => {
    const { paths } = connectorWith([], hosted);
    clearActiveServer(paths.dataDirectory, demo);
    expect(readActiveServer(paths.dataDirectory)).toBe(hosted);
    clearActiveServer(paths.dataDirectory, hosted);
    expect(readActiveServer(paths.dataDirectory)).toBeNull();
  });
});
