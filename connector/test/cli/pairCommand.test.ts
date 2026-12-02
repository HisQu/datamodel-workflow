import path from "node:path";

import { beforeEach, describe, expect, it, vi } from "vitest";

import { pairCommand, pairingPageToOpen } from "../../src/cli/commands/pairCommand.js";
import { parseConfiguration } from "../../src/config/loadConfiguration.js";
import { serverDataDirectory } from "../../src/config/paths.js";
import { parseServerOrigin } from "../../src/config/serverOrigin.js";
import { readActiveServer, recordPairingEnd, writeActiveServer, writePairingRecord, type PairingEndReason } from "../../src/identity/pairingRecord.js";
import { silentLogger } from "../../src/logging/logger.js";
import { builtInAgentsOffToml, temporaryDirectory } from "../support/fixtures.js";
import { InMemorySecretStore } from "../support/inMemorySecretStore.js";

const { context, pair } = vi.hoisted(() => ({ context: vi.fn(), pair: vi.fn() }));
vi.mock("../../src/cli/commandContext.js", async (original) => ({ ...await original<object>(), createCommandContext: context }));
vi.mock("../../src/pairing/pairDevice.js", () => ({ pairDevice: pair }));
vi.mock("../../src/cli/terminal.js", () => ({ printLine: vi.fn(), printError: vi.fn(), readPipedLine: vi.fn() }));

const origin = "https://dmw.example.invalid";
const page = `${origin}/connectors/pair?code=FICT-IONA`;

describe("the consent page pair opens in the browser (connector.md CN-2)", () => {
  it("opens the paired server's page by default, marked as opened on this PC (W-06)", () => {
    expect(pairingPageToOpen(page, origin, { noBrowser: false, openBrowser: "on_request" })).toBe(`${page}&on_this_pc=1`);
  });

  it("only prints it with --no-browser or open_browser = never", () => {
    expect(pairingPageToOpen(page, origin, { noBrowser: true, openBrowser: "on_request" })).toBeNull();
    expect(pairingPageToOpen(page, origin, { noBrowser: false, openBrowser: "never" })).toBeNull();
  });

  it("never opens a page of another server", () => {
    expect(pairingPageToOpen("https://attacker.example.invalid/pair", origin, { noBrowser: false, openBrowser: "on_request" })).toBeNull();
    expect(pairingPageToOpen("not a url", origin, { noBrowser: false, openBrowser: "on_request" })).toBeNull();
  });
});

// Spec: #233, RE-7: the install script's `pair --if-not-paired` keeps a pairing the server still
// accepts, and pairs again when this PC holds a pairing whose end it has recorded.
describe("pair --if-not-paired (RE-7, #233)", () => {
  const serverOrigin = parseServerOrigin(origin);
  let dataDirectory: string;
  let directory: string;

  beforeEach(() => {
    pair.mockReset();
    dataDirectory = temporaryDirectory("pair-if-not-paired");
    directory = serverDataDirectory(dataDirectory, serverOrigin);
    const deviceKeys = new InMemorySecretStore();
    deviceKeys.write(serverOrigin, "fictional-device-key");
    const configuration = parseConfiguration(`[[servers]]\norigin = "${serverOrigin}"\n${builtInAgentsOffToml}`, "fictional.toml");
    context.mockReturnValue({ configuration, paths: { dataDirectory, configurationFile: path.join(dataDirectory, "fictional.toml") }, deviceKeys, logger: silentLogger });
    writePairingRecord(directory, { server_origin: serverOrigin, connector_id: "fictional-pc", public_key: "fictional", paired_at: "2026-11-20T10:00:00Z" });
    pair.mockResolvedValue({ kind: "paired", record: { server_origin: serverOrigin, connector_id: "fictional-new-pc", public_key: "fictional-new", paired_at: "2026-11-26T10:00:00Z" } });
  });

  it("leaves a pairing the server has not ended untouched, and serves that server next (F118)", async () => {
    writeActiveServer(dataDirectory, "https://other.example.invalid");
    expect(await pairCommand(origin, { ifNotPaired: true, noRunHint: true })).toBe(0);
    expect(pair).not.toHaveBeenCalled();
    expect(readActiveServer(dataDirectory)).toBe(serverOrigin);
  });

  it.each<PairingEndReason>(["revoked", "authentication_refused"])("pairs again when the held pairing was %s", async (reason) => {
    recordPairingEnd(directory, "fictional-pc", reason);
    expect(await pairCommand(origin, { ifNotPaired: true, noRunHint: true, noBrowser: true })).toBe(0);
    expect(pair).toHaveBeenCalledOnce();
  });
});
