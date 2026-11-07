import fs from "node:fs";
import path from "node:path";

import { afterEach, describe, expect, it, vi } from "vitest";

import { pairCommand, pairingPageToOpen } from "../../src/cli/commands/pairCommand.js";
import { parseConfiguration } from "../../src/config/loadConfiguration.js";
import { serverDataDirectory } from "../../src/config/paths.js";
import { parseServerOrigin } from "../../src/config/serverOrigin.js";
import { DeviceIdentity } from "../../src/identity/deviceIdentity.js";
import { readPairingEndReason, readPairingRecord, recordPairingEnd } from "../../src/identity/pairingRecord.js";
import { silentLogger } from "../../src/logging/logger.js";
import { PairingRequestError } from "../../src/pairing/deviceAuthorizationClient.js";
import { ProcessLock } from "../../src/runtime/processLock.js";
import { builtInAgentsOffToml, temporaryDirectory } from "../support/fixtures.js";
import { InMemorySecretStore } from "../support/inMemorySecretStore.js";
import { pairThisPc } from "../support/pairingFixtures.js";

const { context, lines, browserOpened } = vi.hoisted(() => ({ context: vi.fn(), lines: vi.fn(), browserOpened: vi.fn() }));
vi.mock("../../src/cli/commandContext.js", async (original) => ({ ...await original<object>(), createCommandContext: context }));
vi.mock("../../src/cli/terminal.js", async (original) => ({ ...await original<object>(), printLine: lines, printError: lines }));
vi.mock("../../src/approvalPage/pageAddress.js", async (original) => ({ ...await original<object>(), openInBrowser: browserOpened }));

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

const authorization = {
  device_code: "dmwd_fictional",
  user_code: "BCDF-GHJK",
  verification_uri: `${origin}/connectors/pair`,
  verification_uri_complete: `${origin}/connectors/pair?user_code=BCDF-GHJK`,
  expires_in: 600,
  interval: 0,
};

/** A fictional PC: its own folders, an in-memory keychain, and the server's folder. */
function fictionalPc() {
  const dataDirectory = temporaryDirectory("pair");
  const configurationFile = path.join(dataDirectory, "connector.toml");
  fs.writeFileSync(configurationFile, builtInAgentsOffToml);
  const deviceKeys = new InMemorySecretStore();
  lines.mockClear();
  browserOpened.mockClear();
  context.mockReturnValue({
    configuration: parseConfiguration(builtInAgentsOffToml, configurationFile),
    paths: { dataDirectory, configurationFile },
    apiKeys: new InMemorySecretStore(),
    deviceKeys,
    logger: silentLogger,
  });
  return { serverDirectory: serverDataDirectory(dataDirectory, parseServerOrigin(origin)), deviceKeys };
}

/** The server's device authorization routes, answering every poll with `poll`; returns the public keys it was asked to approve. */
function deviceAuthorizationServer(poll: { readonly status: string; readonly connector_id?: string }): string[] {
  const approvalsAsked: string[] = [];
  const answer = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
  vi.stubGlobal("fetch", (url: string | URL, init?: RequestInit) => {
    const route = new URL(url).pathname;
    if (route === "/api/connectors/device-authorizations") {
      approvalsAsked.push((JSON.parse(init?.body as string) as { readonly public_key: string }).public_key);
      return Promise.resolve(answer(201, authorization));
    }
    if (route === "/api/connectors/device-authorizations/poll") return Promise.resolve(answer(200, { interval: 0, ...poll }));
    return Promise.reject(new Error(`unexpected request to ${route}`));
  });
  return approvalsAsked;
}

/** The pairing's own files (its record and ending facts) and its keychain entry, byte for byte; the connector lock's files are not the pairing's. */
function pairingBytes(serverDirectory: string, deviceKeys: InMemorySecretStore) {
  const names = fs.readdirSync(serverDirectory).filter((name) => name === "pairing.json" || name.startsWith("pairing-ended-"));
  const files = Object.fromEntries(names.map((name) => [name, fs.readFileSync(path.join(serverDirectory, name), "utf8")]));
  return { files, key: deviceKeys.read(origin) };
}

function printed(): string[] {
  return lines.mock.calls.flat() as string[];
}

/** The PC now holds the key the server approved, and a record of the new connector that names it, with no ending. */
function expectNewPairing(serverDirectory: string, deviceKeys: InMemorySecretStore, approvalsAsked: readonly string[], connectorId: string): void {
  const record = readPairingRecord(serverDirectory);
  expect(approvalsAsked).toHaveLength(1);
  expect(record).toMatchObject({ server_origin: origin, connector_id: connectorId, public_key: approvalsAsked[0] });
  expect(DeviceIdentity.load(deviceKeys, origin)?.publicKeyBase64Url()).toBe(approvalsAsked[0]);
  expect(readPairingEndReason(serverDirectory, connectorId)).toBeNull();
}

describe("pair keeps only a pairing that still counts (CN-2, C1-F4)", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    expect(browserOpened).not.toHaveBeenCalled();
  });

  // Spec: C1-F4 / CN-2: a pairing recorded as revoked or refused is not "already paired"; the install script's rerun pairs again.
  it.each(["revoked", "authentication_refused"] as const)("pairs again where the PC still holds the key of a %s pairing", async (reason) => {
    const { serverDirectory, deviceKeys } = fictionalPc();
    pairThisPc(serverDirectory, origin, deviceKeys, "fictional-old");
    recordPairingEnd(serverDirectory, "fictional-old", reason);
    const approvalsAsked = deviceAuthorizationServer({ status: "approved", connector_id: "fictional-new" });

    expect(await pairCommand(origin, { ifNotPaired: true, noBrowser: true, noRunHint: true })).toBe(0);

    expect(printed().some((line) => line.startsWith("Already paired"))).toBe(false);
    expectNewPairing(serverDirectory, deviceKeys, approvalsAsked, "fictional-new");
  });

  // Spec: C1-F4: a held key whose public key is not the record's can't sign for that pairing, so it is not kept.
  it("pairs again where the key the PC holds is not the paired one", async () => {
    const { serverDirectory, deviceKeys } = fictionalPc();
    pairThisPc(serverDirectory, origin, deviceKeys, "fictional-old", { heldKey: DeviceIdentity.generate() });
    const approvalsAsked = deviceAuthorizationServer({ status: "approved", connector_id: "fictional-new" });

    expect(await pairCommand(origin, { ifNotPaired: true, noBrowser: true, noRunHint: true })).toBe(0);

    expect(printed().some((line) => line.startsWith("Already paired"))).toBe(false);
    expectNewPairing(serverDirectory, deviceKeys, approvalsAsked, "fictional-new");
  });

  // Spec: RE-7: the install script's rerun keeps a pairing that counts, while the service that uses it runs.
  it("keeps a pairing that counts as it is, while its connector runs", async () => {
    const { serverDirectory, deviceKeys } = fictionalPc();
    pairThisPc(serverDirectory, origin, deviceKeys, "fictional-current");
    const approvalsAsked = deviceAuthorizationServer({ status: "approved", connector_id: "fictional-other" });
    const running = ProcessLock.acquire(serverDirectory);
    try {
      const before = pairingBytes(serverDirectory, deviceKeys);

      expect(await pairCommand(origin, { ifNotPaired: true, noBrowser: true, noRunHint: true })).toBe(0);

      expect(printed()).toContain(`Already paired with ${origin} as fictional-current.`);
      expect(approvalsAsked).toEqual([]);
      expect(pairingBytes(serverDirectory, deviceKeys)).toEqual(before);
    } finally {
      running.release();
    }
  });

  // Spec: C1-F4: replacing a pairing is serialised; while the connector that uses it runs, pair says busy and changes nothing.
  it.each([
    ["an explicit pair of a pairing that counts", false, null],
    ["pair --if-not-paired of a revoked pairing", true, "revoked"],
  ] as const)("answers busy for %s while the connector runs", async (_case, ifNotPaired, ended) => {
    const { serverDirectory, deviceKeys } = fictionalPc();
    pairThisPc(serverDirectory, origin, deviceKeys, "fictional-current");
    if (ended !== null) recordPairingEnd(serverDirectory, "fictional-current", ended);
    const approvalsAsked = deviceAuthorizationServer({ status: "approved", connector_id: "fictional-other" });
    const running = ProcessLock.acquire(serverDirectory);
    try {
      const before = pairingBytes(serverDirectory, deviceKeys);

      expect(await pairCommand(origin, { ifNotPaired, noBrowser: true, noRunHint: true })).toBe(75);

      expect(printed()).toContain(`The connector for ${origin} is running (process ${String(process.pid)}). Stop it, then pair again.`);
      expect(approvalsAsked).toEqual([]);
      expect(pairingBytes(serverDirectory, deviceKeys)).toEqual(before);
    } finally {
      running.release();
    }
  });

  // Spec: C1-F4: a replacement that isn't approved keeps the old pairing's bytes: key, record and ending facts.
  it.each(["denied", "expired"])("keeps the old pairing's bytes when its replacement is %s", async (status) => {
    const { serverDirectory, deviceKeys } = fictionalPc();
    pairThisPc(serverDirectory, origin, deviceKeys, "fictional-current");
    recordPairingEnd(serverDirectory, "fictional-earlier", "revoked");
    const approvalsAsked = deviceAuthorizationServer({ status });
    const before = pairingBytes(serverDirectory, deviceKeys);

    expect(await pairCommand(origin, { noBrowser: true, noRunHint: true })).toBe(1);

    expect(approvalsAsked).toHaveLength(1);
    expect(pairingBytes(serverDirectory, deviceKeys)).toEqual(before);
  });

  // Spec: C1-F4: a replacement the server never answers keeps the old pairing, and leaves the connector free to start.
  it("keeps the old pairing's bytes when the server can't be reached", async () => {
    const { serverDirectory, deviceKeys } = fictionalPc();
    pairThisPc(serverDirectory, origin, deviceKeys, "fictional-current");
    vi.stubGlobal("fetch", () => Promise.reject(new Error("fictional: offline")));
    const before = pairingBytes(serverDirectory, deviceKeys);

    await expect(pairCommand(origin, { noBrowser: true, noRunHint: true })).rejects.toThrow(PairingRequestError);

    expect(pairingBytes(serverDirectory, deviceKeys)).toEqual(before);
  });
});
