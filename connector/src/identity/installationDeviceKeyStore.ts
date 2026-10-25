import { createHash } from "node:crypto";
import fs from "node:fs";

import { serverDataDirectory } from "../config/paths.js";
import type { SecretStore } from "../secrets/secretStore.js";
import { DeviceIdentity } from "./deviceIdentity.js";
import { readPairingRecord } from "./pairingRecord.js";

/** Device keys of one data folder; API keys keep their account-wide store (CN-9). */
export class InstallationDeviceKeyStore implements SecretStore {
  private readonly prefix: string;
  private readonly dataDirectory: string;

  constructor(private readonly store: SecretStore, dataDirectory: string) {
    fs.mkdirSync(dataDirectory, { recursive: true });
    // Resolve relative paths and filesystem aliases before naming the installation.
    this.dataDirectory = fs.realpathSync.native(dataDirectory);
    const canonicalPath = process.platform === "win32" ? this.dataDirectory.toLowerCase() : this.dataDirectory;
    this.prefix = `installation:${createHash("sha256").update(canonicalPath).digest("hex")}:`;
  }

  read(origin: string): string | null {
    const account = this.account(origin);
    const stored = this.store.read(account);
    if (stored !== null) return stored;

    const legacy = this.matchingLegacyIdentity(origin);
    if (legacy === null) return null;
    // Save first: a failed write must leave the working legacy key available.
    legacy.save(this.store, account);
    this.store.remove(origin);
    return this.store.read(account);
  }

  write(origin: string, secret: string): void {
    this.store.write(this.account(origin), secret);
  }

  remove(origin: string): boolean {
    // `forget` also works before an old installation has run its first migration.
    const legacyRemoved = this.matchingLegacyIdentity(origin) !== null && this.store.remove(origin);
    return this.store.remove(this.account(origin)) || legacyRemoved;
  }

  listAccounts(): string[] {
    return this.store.listAccounts()
      .filter((account) => account.startsWith(this.prefix))
      .map((account) => account.slice(this.prefix.length))
      .sort();
  }

  private account(origin: string): string {
    return `${this.prefix}${origin}`;
  }

  private matchingLegacyIdentity(origin: string): DeviceIdentity | null {
    const pairing = readPairingRecord(serverDataDirectory(this.dataDirectory, origin));
    if (pairing === null || pairing.server_origin !== origin) return null;
    const legacy = DeviceIdentity.load(this.store, origin);
    return legacy?.publicKeyBase64Url() === pairing.public_key ? legacy : null;
  }
}
