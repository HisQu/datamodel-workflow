import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { UsageError } from "../../src/cli/commandContext.js";
import { forgetEverything } from "../../src/cli/commands/forgetCommand.js";
import { loadConfiguration } from "../../src/config/loadConfiguration.js";
import { serverDataDirectory } from "../../src/config/paths.js";
import { InstallationDeviceKeyStore } from "../../src/identity/installationDeviceKeyStore.js";
import { writePairingRecord } from "../../src/identity/pairingRecord.js";
import { ProcessLock } from "../../src/runtime/processLock.js";
import { SecretStoreUnavailableError, type SecretStore } from "../../src/secrets/secretStore.js";
import { temporaryDirectory } from "../support/fixtures.js";
import { InMemorySecretStore } from "../support/inMemorySecretStore.js";

const origin = "https://dmw.example.invalid";

/** A paired installation in its own folders: a configuration naming the server, its key, an API key. */
function pairedInstallation() {
  const configurationFile = path.join(temporaryDirectory("forget-all-configuration"), "dmw", "connector", "connector.toml");
  fs.mkdirSync(path.dirname(configurationFile), { recursive: true });
  fs.writeFileSync(configurationFile, `[[servers]]\norigin = "${origin}"\n`, "utf8");
  const dataDirectory = path.join(temporaryDirectory("forget-all-data"), "connector");
  const keychain = new InMemorySecretStore();
  const deviceKeys = new InstallationDeviceKeyStore(keychain, dataDirectory);
  deviceKeys.write(origin, "fictional device key");
  // Another installation's key on the same keychain stays.
  new InstallationDeviceKeyStore(keychain, temporaryDirectory("forget-all-other")).write(origin, "the other installation's key");
  writePairingRecord(serverDataDirectory(dataDirectory, origin), {
    server_origin: origin,
    connector_id: "0192f0d0-7777-7000-8000-000000000007",
    public_key: "fictional",
    paired_at: "2026-10-29T12:00:00Z",
  });
  const apiKeys = new InMemorySecretStore();
  apiKeys.write("anthropic", "fictional api key");
  const context = { paths: { configurationFile, dataDirectory }, configuration: loadConfiguration(configurationFile), deviceKeys, apiKeys };
  return { context, keychain, apiKeys };
}

describe("forget --all, the uninstall's half the connector owns (RE-7)", () => {
  it("deletes this installation's keys, the API keys, the data and the configuration once confirmed", async () => {
    const { context, keychain, apiKeys } = pairedInstallation();
    const questions: string[] = [];
    expect(await forgetEverything(context, (question) => { questions.push(question); return Promise.resolve(true); })).toBe(0);
    expect(questions[0]).toContain("1 pairing(s)");
    expect(context.deviceKeys.listAccounts()).toEqual([]);
    expect(keychain.listAccounts()).toHaveLength(1);
    expect(apiKeys.listAccounts()).toEqual([]);
    expect(fs.existsSync(path.dirname(context.paths.dataDirectory))).toBe(false);
    expect(fs.existsSync(path.dirname(path.dirname(context.paths.configurationFile)))).toBe(false);
  });

  it("still deletes the configuration and data where the keychain can't be reached (Q-48)", async () => {
    const { context } = pairedInstallation();
    const noKeychain: SecretStore = {
      read: () => { throw new SecretStoreUnavailableError("fictional: no Secret Service"); },
      write: () => { throw new SecretStoreUnavailableError("fictional: no Secret Service"); },
      remove: () => { throw new SecretStoreUnavailableError("fictional: no Secret Service"); },
      listAccounts: () => { throw new SecretStoreUnavailableError("fictional: no Secret Service"); },
    };
    const questions: string[] = [];
    const headless = { ...context, deviceKeys: noKeychain, apiKeys: noKeychain };
    expect(await forgetEverything(headless, (question) => { questions.push(question); return Promise.resolve(true); })).toBe(0);
    expect(questions[0]).toContain("can't be reached");
    expect(fs.existsSync(context.paths.dataDirectory)).toBe(false);
    expect(fs.existsSync(context.paths.configurationFile)).toBe(false);
  });

  it("changes nothing when the answer is no, or while the connector runs", async () => {
    const { context, apiKeys } = pairedInstallation();
    expect(await forgetEverything(context, () => Promise.resolve(false))).toBe(1);
    expect(context.deviceKeys.listAccounts()).toEqual([origin]);
    expect(apiKeys.listAccounts()).toEqual(["anthropic"]);
    const lock = ProcessLock.acquire(serverDataDirectory(context.paths.dataDirectory, origin));
    try {
      await expect(forgetEverything(context, () => Promise.resolve(true))).rejects.toThrow(UsageError);
    } finally {
      lock.release();
    }
    expect(fs.existsSync(context.paths.configurationFile)).toBe(true);
  });
});
