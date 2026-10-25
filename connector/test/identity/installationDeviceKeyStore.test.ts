import fs from "node:fs";
import path from "node:path";

import { describe, expect, it, vi } from "vitest";

import { serverDataDirectory } from "../../src/config/paths.js";
import { DeviceIdentity } from "../../src/identity/deviceIdentity.js";
import { InstallationDeviceKeyStore } from "../../src/identity/installationDeviceKeyStore.js";
import { writePairingRecord } from "../../src/identity/pairingRecord.js";
import { temporaryDirectory } from "../support/fixtures.js";
import { InMemorySecretStore } from "../support/inMemorySecretStore.js";

const origin = "https://dmw.example.invalid";

function rememberPairing(directory: string, identity: DeviceIdentity): void {
  writePairingRecord(serverDataDirectory(directory, origin), {
    server_origin: origin,
    connector_id: "0192f0d0-6666-7000-8000-000000000006",
    public_key: identity.publicKeyBase64Url(),
    paired_at: "2026-10-25T12:00:00Z",
  });
}

// Spec: M3-9-C2 and the demo-devkey brief require independent device credentials for
// two data folders on one origin, and migration without re-pairing the existing folder.
describe("installation device credentials (M3-9-C2)", () => {
  it("keeps both folders' identities across pairing, restart and forgetting the other folder", () => {
    const keychain = new InMemorySecretStore();
    const firstDirectory = temporaryDirectory("device-first");
    const secondDirectory = temporaryDirectory("device-second");
    const first = new InstallationDeviceKeyStore(keychain, firstDirectory);
    const second = new InstallationDeviceKeyStore(keychain, secondDirectory);
    const firstIdentity = DeviceIdentity.generate();
    const secondIdentity = DeviceIdentity.generate();
    firstIdentity.save(first, origin);
    secondIdentity.save(second, origin);

    const restarted = new InstallationDeviceKeyStore(keychain, firstDirectory);
    expect(DeviceIdentity.load(restarted, origin)?.publicKeyBase64Url()).toBe(firstIdentity.publicKeyBase64Url());
    expect(DeviceIdentity.load(second, origin)?.publicKeyBase64Url()).toBe(secondIdentity.publicKeyBase64Url());
    expect(second.remove(origin)).toBe(true);
    expect(DeviceIdentity.load(second, origin)).toBeNull();
    expect(DeviceIdentity.load(restarted, origin)?.publicKeyBase64Url()).toBe(firstIdentity.publicKeyBase64Url());
  });

  it("retains separate origins within one installation and lists only that installation", () => {
    const keychain = new InMemorySecretStore();
    const first = new InstallationDeviceKeyStore(keychain, temporaryDirectory("device-first"));
    const second = new InstallationDeviceKeyStore(keychain, temporaryDirectory("device-second"));
    const otherOrigin = "https://other.example.invalid";
    const identity = DeviceIdentity.generate();
    identity.save(first, origin);
    DeviceIdentity.generate().save(first, otherOrigin);
    DeviceIdentity.generate().save(second, "https://third.example.invalid");

    first.remove(otherOrigin);
    expect(DeviceIdentity.load(first, origin)?.publicKeyBase64Url()).toBe(identity.publicKeyBase64Url());
    expect(first.listAccounts()).toEqual([origin]);
  });

  it("uses the same identity through a filesystem alias of the data folder", () => {
    const root = temporaryDirectory("device-alias");
    const directory = path.join(root, "data");
    fs.mkdirSync(directory);
    const alias = path.join(root, "alias");
    fs.symlinkSync(directory, alias, process.platform === "win32" ? "junction" : "dir");
    const keychain = new InMemorySecretStore();
    const identity = DeviceIdentity.generate();
    identity.save(new InstallationDeviceKeyStore(keychain, directory), origin);

    const reopened = new InstallationDeviceKeyStore(keychain, path.join(alias, "."));
    expect(DeviceIdentity.load(reopened, origin)?.publicKeyBase64Url()).toBe(identity.publicKeyBase64Url());
  });

  it("migrates the matching legacy identity and removes the origin-only credential", () => {
    const keychain = new InMemorySecretStore();
    const directory = temporaryDirectory("device-legacy");
    const identity = DeviceIdentity.generate();
    identity.save(keychain, origin);
    rememberPairing(directory, identity);

    const scoped = new InstallationDeviceKeyStore(keychain, directory);
    expect(DeviceIdentity.load(scoped, origin)?.publicKeyBase64Url()).toBe(identity.publicKeyBase64Url());
    expect(keychain.read(origin) === null).toBe(true);
    expect(DeviceIdentity.load(new InstallationDeviceKeyStore(keychain, directory), origin)?.publicKeyBase64Url())
      .toBe(identity.publicKeyBase64Url());
  });

  it("preserves the old folder's legacy identity when the second folder pairs first", () => {
    const keychain = new InMemorySecretStore();
    const directory = temporaryDirectory("device-legacy");
    const legacyIdentity = DeviceIdentity.generate();
    legacyIdentity.save(keychain, origin);
    rememberPairing(directory, legacyIdentity);
    const second = new InstallationDeviceKeyStore(keychain, temporaryDirectory("device-second"));
    const secondIdentity = DeviceIdentity.generate();
    secondIdentity.save(second, origin);

    const first = new InstallationDeviceKeyStore(keychain, directory);
    expect(DeviceIdentity.load(first, origin)?.publicKeyBase64Url()).toBe(legacyIdentity.publicKeyBase64Url());
    second.remove(origin);
    expect(DeviceIdentity.load(first, origin)?.publicKeyBase64Url()).toBe(legacyIdentity.publicKeyBase64Url());
  });

  it("keeps the legacy key available if the migration write fails", () => {
    const keychain = new InMemorySecretStore();
    const directory = temporaryDirectory("device-legacy-failure");
    const identity = DeviceIdentity.generate();
    identity.save(keychain, origin);
    rememberPairing(directory, identity);
    const scoped = new InstallationDeviceKeyStore(keychain, directory);
    vi.spyOn(keychain, "write").mockImplementationOnce(() => { throw new Error("Fictional keychain write failure"); });

    expect(() => DeviceIdentity.load(scoped, origin)).toThrow("Fictional keychain write failure");
    expect(DeviceIdentity.load(keychain, origin)?.publicKeyBase64Url()).toBe(identity.publicKeyBase64Url());
    expect(DeviceIdentity.load(scoped, origin)?.publicKeyBase64Url()).toBe(identity.publicKeyBase64Url());
  });

  it.each(["unpaired", "different public key", "different origin"])("does not adopt or delete a legacy key for a folder with %s", (state) => {
    const keychain = new InMemorySecretStore();
    const directory = temporaryDirectory("device-unrelated");
    const identity = DeviceIdentity.generate();
    identity.save(keychain, origin);
    if (state !== "unpaired") {
      rememberPairing(directory, state === "different public key" ? DeviceIdentity.generate() : identity);
      if (state === "different origin") {
        const recordDirectory = serverDataDirectory(directory, origin);
        writePairingRecord(recordDirectory, {
          server_origin: "https://other.example.invalid",
          connector_id: "0192f0d0-6666-7000-8000-000000000006",
          public_key: identity.publicKeyBase64Url(),
          paired_at: "2026-10-25T12:00:00Z",
        });
      }
    }

    const scoped = new InstallationDeviceKeyStore(keychain, directory);
    expect(DeviceIdentity.load(scoped, origin)).toBeNull();
    expect(scoped.remove(origin)).toBe(false);
    expect(DeviceIdentity.load(keychain, origin)?.publicKeyBase64Url()).toBe(identity.publicKeyBase64Url());
  });

  it("forgets a matching legacy credential before its first run", () => {
    const keychain = new InMemorySecretStore();
    const directory = temporaryDirectory("device-forget-legacy");
    const identity = DeviceIdentity.generate();
    identity.save(keychain, origin);
    rememberPairing(directory, identity);

    const scoped = new InstallationDeviceKeyStore(keychain, directory);
    expect(scoped.remove(origin)).toBe(true);
    expect(DeviceIdentity.load(scoped, origin)).toBeNull();
    expect(keychain.listAccounts()).toEqual([]);
  });
});
