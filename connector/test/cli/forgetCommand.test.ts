import fs from "node:fs";
import path from "node:path";

import { describe, expect, it, vi } from "vitest";

import { UsageError, type ErasureContext } from "../../src/cli/commandContext.js";
import { erasureLines, erasureReport, forgetEverything, type ErasureRequest, type ErasureResult } from "../../src/cli/commands/forgetCommand.js";
import { connectorLayout, dataDirectoryVariable, defaultConnectorPaths, serverDataDirectory } from "../../src/config/paths.js";
import { InstallationDeviceKeyStore } from "../../src/identity/installationDeviceKeyStore.js";
import { writePairingRecord } from "../../src/identity/pairingRecord.js";
import { accountScopesFolder, beginScopeChange } from "../../src/routes/acp/agentAccount/accountScopes.js";
import type { ProfileSignOutOutcome, ProfileSignOutRequest } from "../../src/routes/acp/agentAccount/profileSignOut.js";
import { ProcessLock } from "../../src/runtime/processLock.js";
import { SecretStoreUnavailableError, type SecretStore } from "../../src/secrets/secretStore.js";
import { fictionalUser } from "../support/fictionalUser.js";
import { InMemorySecretStore } from "../support/inMemorySecretStore.js";

const origin = "https://dmw.example.invalid";
const everything: ErasureRequest = { scope: "everything", evenIfSignedIn: false };
const installationOnly: ErasureRequest = { scope: "installation", evenIfSignedIn: false };
const yes = (): Promise<boolean> => Promise.resolve(true);

function writeFile(file: string, text: string): void {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, text, "utf8");
}

/** Every file under `folder`, relative to it, sorted: what a test expects to stay byte for byte. */
function filesUnder(folder: string): Record<string, string> {
  const files: Record<string, string> = {};
  for (const entry of fs.readdirSync(folder, { recursive: true, withFileTypes: true })) {
    if (entry.isFile()) files[path.relative(folder, path.join(entry.parentPath, entry.name))] = fs.readFileSync(path.join(entry.parentPath, entry.name), "utf8");
  }
  return files;
}

/** A sign-out port that answers per agent (`signed_out` unless told) and records what it was asked. */
function signOutAnswering(answers: Readonly<Record<string, ProfileSignOutOutcome>> = {}) {
  const asked: ProfileSignOutRequest[] = [];
  const port = (request: ProfileSignOutRequest): Promise<ProfileSignOutOutcome> => {
    asked.push(request);
    return Promise.resolve(answers[request.agentId] ?? { kind: "signed_out" });
  };
  return { asked, port };
}

/**
 * A fictional Windows user with a paired connector in the default layout: its configuration beside the
 * data, a device key, an API key, Claude Code's DMW-only profile, and the person's own Claude Code profile
 * beside it all; another installation's key shares the keychain.
 */
function windowsInstallation(options: { readonly environment?: NodeJS.ProcessEnv; readonly answers?: Readonly<Record<string, ProfileSignOutOutcome>> } = {}) {
  const user = fictionalUser("forget");
  const environment = { ...user.environment, ...options.environment };
  const layout = connectorLayout(environment, "win32");
  const paths = defaultConnectorPaths(environment, "win32");
  writeFile(paths.configurationFile, `[[servers]]\norigin = "${origin}"\n`);
  const keychain = new InMemorySecretStore();
  const deviceKeys = new InstallationDeviceKeyStore(keychain, paths.dataDirectory);
  deviceKeys.write(origin, "fictional device key");
  new InstallationDeviceKeyStore(keychain, path.join(user.home, "another-installation")).write(origin, "the other installation's key");
  writePairingRecord(serverDataDirectory(paths.dataDirectory, origin), {
    server_origin: origin,
    connector_id: "0192f0d0-7777-7000-8000-000000000007",
    public_key: "fictional",
    paired_at: "2026-10-29T12:00:00Z",
  });
  writeFile(path.join(paths.dataDirectory, "agent-profiles", "claude-code", ".credentials.json"), "fictional DMW-only login");
  writeFile(path.join(paths.dataDirectory, "logs", "connector.jsonl"), "{}\n");
  writeFile(path.join(user.home, ".claude", ".credentials.json"), "the person's own fictional login");
  const apiKeys = new InMemorySecretStore();
  apiKeys.write("anthropic", "fictional api key");
  const signOut = signOutAnswering(options.answers);
  const context: ErasureContext = { paths, layout, deviceKeys, apiKeys, signOutAgentProfile: signOut.port };
  return { context, keychain, apiKeys, home: user.home, environment, signOut };
}

function leftoverKinds(result: ErasureResult | "declined"): string[] {
  return result === "declined" ? ["declined"] : result.leftovers.map((leftover) => leftover.kind);
}

describe("forget --all and --installation, the uninstall's half the connector owns (RE-7, C1-I2)", () => {
  // Spec: RE-7 (`--all` deletes keys, pairings, API keys, configuration and data) and C1-I2: both roots go.
  it("deletes this installation's keys, the API keys, the data with its configuration, and DMW's empty folders", async () => {
    const { context, keychain, apiKeys, home } = windowsInstallation();
    const questions: string[] = [];

    const result = await forgetEverything(context, everything, (question) => { questions.push(question); return Promise.resolve(true); });

    expect(result).toMatchObject({ outcome: "complete", scope: "everything", pairings: [origin], leftovers: [] });
    expect(questions[0]).toContain("1 pairing(s)");
    expect(context.deviceKeys.listAccounts()).toEqual([]);
    expect(keychain.listAccounts()).toHaveLength(1);
    expect(apiKeys.listAccounts()).toEqual([]);
    expect(fs.existsSync(path.join(home, "AppData", "Local", "DMW"))).toBe(false);
    expect(filesUnder(path.join(home, ".claude"))).toEqual({ ".credentials.json": "the person's own fictional login" });
  });

  // Spec: the plan's P5 row: an installer's scope keeps the OS account's shared API keys, and says so.
  it("keeps the shared API keys for --installation and reports them", async () => {
    const { context, apiKeys } = windowsInstallation();

    const result = await forgetEverything(context, installationOnly, yes);

    expect(result).toMatchObject({ outcome: "complete", scope: "installation", kept: [{ kind: "api_keys", count: 1 }] });
    expect(apiKeys.listAccounts()).toEqual(["anthropic"]);
    expect(context.deviceKeys.listAccounts()).toEqual([]);
    expect(fs.existsSync(context.paths.dataDirectory)).toBe(false);
  });

  // Spec: C1-P6 (lead, 7 Nov 15:52): `--installation` is the installers' scope, and the installer removes the
  // program next. So its line about the kept API keys says that they stay and where, and names no command of
  // the program; the installer says how to delete them without it.
  it("says the kept API keys stay in the OS keychain for --installation, naming no command the uninstall removes", async () => {
    const { context } = windowsInstallation();
    const result = await forgetEverything(context, installationOnly, yes);
    if (result === "declined") throw new Error("not asked");

    const kept = erasureLines(result).filter((line) => line.includes("API key"));

    expect(kept).toHaveLength(1);
    expect(kept[0]).toContain("Kept 1 API key(s)");
    expect(kept[0]).toContain("OS keychain");
    expect(kept[0]).not.toContain("dmw-connector");
  });

  // Spec: the brief: erasure works with malformed configuration, in both roots.
  it("erases with a broken connector.toml beside the data and in Roaming, still finding the pairing", async () => {
    const { context, home } = windowsInstallation();
    const legacyFile = context.layout.legacyConfigurationFile ?? "";
    writeFile(context.paths.configurationFile, "[[servers]\norigin = ");
    writeFile(legacyFile, "not = [toml");

    const result = await forgetEverything(context, everything, yes);

    expect(result).toMatchObject({ outcome: "complete", pairings: [origin] });
    expect(context.deviceKeys.listAccounts()).toEqual([]);
    expect(fs.existsSync(path.join(home, "AppData", "Local", "DMW"))).toBe(false);
    expect(fs.existsSync(path.join(home, "AppData", "Roaming", "DMW"))).toBe(false);
  });

  // Spec: the brief: only exact owned targets and empty parents; neighbouring DMW content stays.
  it("leaves everything else in DMW's Roaming and Local folders, removing only the connector's own files", async () => {
    const { context, home } = windowsInstallation();
    const roaming = path.join(home, "AppData", "Roaming", "DMW");
    const local = path.join(home, "AppData", "Local", "DMW");
    writeFile(path.join(roaming, "connector", "connector.toml"), `[[servers]]\norigin = "${origin}"\n`);
    writeFile(path.join(roaming, "connector", "connector.toml.4242.tmp"), "an older connector's unfinished write");
    writeFile(path.join(roaming, "connector", "connector.toml.bak"), "the person's copy");
    writeFile(path.join(roaming, "another-product", "settings.json"), "{}");
    writeFile(path.join(local, "another-product", "cache.bin"), "fictional");

    expect(await forgetEverything(context, everything, yes)).toMatchObject({ outcome: "complete" });

    expect(filesUnder(roaming)).toEqual({
      [path.join("connector", "connector.toml.bak")]: "the person's copy",
      [path.join("another-product", "settings.json")]: "{}",
    });
    expect(filesUnder(local)).toEqual({ [path.join("another-product", "cache.bin")]: "fictional" });
  });

  // Spec: the brief: dmw_only profiles are signed out natively before they go, an extend agent never.
  it("signs out each DMW-only profile in its own folder before removing it, and never the person's own profile", async () => {
    const { context, home, signOut } = windowsInstallation({ answers: { codex: { kind: "files_only" } } });
    writeFile(context.paths.configurationFile, `[[servers]]\norigin = "${origin}"\n\n[agents.claude-code]\nprofile = "user"\n\n[agents.opencode]\nprofile = "user"\n`);
    writeFile(path.join(context.paths.dataDirectory, "agent-profiles", "codex", "auth.json"), "fictional");

    expect(await forgetEverything(context, installationOnly, yes)).toMatchObject({ outcome: "complete" });

    const profiles = path.join(context.paths.dataDirectory, "agent-profiles");
    const { dataDirectory } = context.paths;
    expect(signOut.asked.map(({ agentId, dataDirectory: folder, setup }) => ({ agentId, folder, setup }))).toEqual([
      { agentId: "claude-code", folder: dataDirectory, setup: "dmw_only" },
      { agentId: "codex", folder: dataDirectory, setup: "dmw_only" },
    ]);
    expect(signOut.asked[0]?.agent?.profile).toBe("user");
    expect(fs.existsSync(profiles)).toBe(false);
    expect(filesUnder(path.join(home, ".claude"))).toEqual({ ".credentials.json": "the person's own fictional login" });
  });

  // Spec: the brief: an unconfirmed sign-out is a partial result with a recovery path; the files a retry
  // needs stay, keys of the scope still go.
  it("keeps every file when a DMW-only sign-out isn't confirmed, and says how to finish", async () => {
    const { context } = windowsInstallation({ answers: { "claude-code": { kind: "not_signed_out", reason: "not_verified" } } });
    const before = filesUnder(context.paths.dataDirectory);

    const result = await forgetEverything(context, installationOnly, yes);

    expect(result).toMatchObject({
      outcome: "partial",
      leftovers: [{ kind: "sign_out_unconfirmed", agent_id: "claude-code", reason: "not_verified", remedy: "even_if_signed_in" }],
    });
    // Holding a server's process lock leaves its two files, as every connector run does (C1-P1, 267ae324a);
    // nothing else in the data folder changes.
    const held = ProcessLock.filesOf(serverDataDirectory(context.paths.dataDirectory, origin));
    const lockFiles = [held.lock, held.processId].map((file) => path.relative(context.paths.dataDirectory, file));
    const after = Object.fromEntries(Object.entries(filesUnder(context.paths.dataDirectory)).filter(([file]) => !lockFiles.includes(file)));
    expect(after).toEqual(before);
    expect(context.deviceKeys.listAccounts()).toEqual([]);
  });

  // Spec: the lead's I-6: an agent nobody configures any more is never confirmed signed out; the person's
  // explicit choice removes its files anyway and reports the login that may remain.
  it("removes an unknown agent's DMW-only profile with --even-if-signed-in, reporting that its login may remain", async () => {
    const { context, signOut } = windowsInstallation({ answers: { "retired-agent": { kind: "not_signed_out", reason: "unknown_agent" } } });
    writeFile(path.join(context.paths.dataDirectory, "agent-profiles", "retired-agent", "login.json"), "fictional");

    expect(leftoverKinds(await forgetEverything(context, installationOnly, yes))).toEqual(["sign_out_unconfirmed"]);
    expect(signOut.asked.find((profile) => profile.agentId === "retired-agent")?.agent).toBeNull();

    const result = await forgetEverything(context, { scope: "installation", evenIfSignedIn: true }, yes);

    expect(result).toMatchObject({ outcome: "partial", leftovers: [{ kind: "sign_in_may_remain", agent_id: "retired-agent", remedy: "none" }] });
    expect(fs.existsSync(context.paths.dataDirectory)).toBe(false);
  });

  // Spec: the brief: a link is never followed; a profile reached through one is not signed out.
  it("removes a link inside the data folder without touching or signing out what it points to", async () => {
    const { context, home, signOut } = windowsInstallation();
    fs.rmSync(path.join(context.paths.dataDirectory, "agent-profiles", "claude-code"), { recursive: true });
    fs.symlinkSync(path.join(home, ".claude"), path.join(context.paths.dataDirectory, "agent-profiles", "claude-code"), "junction");

    expect(await forgetEverything(context, everything, yes)).toMatchObject({ outcome: "complete" });

    expect(signOut.asked).toEqual([]);
    expect(fs.existsSync(context.paths.dataDirectory)).toBe(false);
    expect(filesUnder(path.join(home, ".claude"))).toEqual({ ".credentials.json": "the person's own fictional login" });
  });

  // Spec: the brief: validate reparse points before recursive operations; unknown ownership is partial.
  // Sol-loop round 1, S2: nothing reached through the link counts as this installation's: no profile in it is
  // signed out and the keys named after its target stay.
  it("keeps a data folder that is itself a link, signing out nothing in it, and reports it", async () => {
    const { home, environment } = fictionalUser("forget-linked");
    const elsewhere = path.join(home, "Documents", "connector-data");
    writeFile(path.join(elsewhere, "notes.txt"), "the person's notes");
    writeFile(path.join(elsewhere, "agent-profiles", "claude-code", ".credentials.json"), "another installation's fictional login");
    const layout = connectorLayout(environment, "win32");
    fs.mkdirSync(path.dirname(layout.dataDirectory), { recursive: true });
    fs.symlinkSync(elsewhere, layout.dataDirectory, "junction");
    const keychain = new InMemorySecretStore();
    const deviceKeys = new InstallationDeviceKeyStore(keychain, layout.dataDirectory);
    deviceKeys.write(origin, "the linked folder's fictional key");
    const signOut = signOutAnswering();
    const context: ErasureContext = { paths: defaultConnectorPaths(environment, "win32"), layout, deviceKeys, apiKeys: new InMemorySecretStore(), signOutAgentProfile:signOut.port };
    const before = filesUnder(elsewhere);

    const result = await forgetEverything(context, everything, yes);

    expect(result).toMatchObject({ outcome: "partial", leftovers: [{ kind: "not_removed", path: layout.dataDirectory, reason: "link", remedy: "by_hand" }] });
    expect(filesUnder(elsewhere)).toEqual(before);
    expect(signOut.asked).toEqual([]);
    expect(keychain.listAccounts()).toHaveLength(1);
  });

  // Sol-loop round 1, S2: a linked profiles folder holds no DMW-only profile of this installation.
  it("signs out nothing in a profiles folder that is a link, and leaves what it points to", async () => {
    const { context, home, signOut } = windowsInstallation();
    const profiles = path.join(context.paths.dataDirectory, "agent-profiles");
    const otherProfiles = path.join(home, "other-installation", "agent-profiles");
    writeFile(path.join(otherProfiles, "codex", "auth.json"), "another installation's fictional login");
    fs.rmSync(profiles, { recursive: true });
    fs.symlinkSync(otherProfiles, profiles, "junction");

    expect(await forgetEverything(context, everything, yes)).toMatchObject({ outcome: "complete" });

    expect(signOut.asked).toEqual([]);
    expect(filesUnder(otherProfiles)).toEqual({ [path.join("codex", "auth.json")]: "another installation's fictional login" });
  });

  // Sol-loop round 2, S1: DMW's empty folders are removed only where no folder of DMW's above them is a link.
  it("leaves an empty folder in what a linked DMW Roaming folder points to", async () => {
    const { context, home } = windowsInstallation();
    const roamingDmw = path.join(home, "AppData", "Roaming", "DMW");
    const elsewhere = path.join(home, "Documents", "dmw-elsewhere");
    fs.mkdirSync(path.join(elsewhere, "connector"), { recursive: true });
    fs.mkdirSync(path.dirname(roamingDmw), { recursive: true });
    fs.symlinkSync(elsewhere, roamingDmw, "junction");

    const result = await forgetEverything(context, everything, yes);

    expect(result).toMatchObject({ outcome: "partial", leftovers: [{ kind: "not_removed", path: roamingDmw, reason: "link", remedy: "by_hand" }] });
    expect(fs.existsSync(path.join(elsewhere, "connector"))).toBe(true);
  });

  // Sol-loop round 2, S3: a pairing finished while the profiles were signed out is erased with the rest,
  // its key included, or the erasure is not complete.
  it("deletes the key of a pairing finished while signing out", async () => {
    const { context } = windowsInstallation();
    const lateOrigin = "https://late.example.invalid";
    const signOut = context.signOutAgentProfile;
    const pairedDuringSignOut: ErasureContext = {
      ...context,
      signOutAgentProfile: async (request) => {
        writePairingRecord(serverDataDirectory(context.paths.dataDirectory, lateOrigin), {
          server_origin: lateOrigin,
          connector_id: "0192f0d0-7777-7000-8000-000000000008",
          public_key: "fictional",
          paired_at: "2026-11-07T09:40:00Z",
        });
        context.deviceKeys.write(lateOrigin, "the late pairing's fictional key");
        return await signOut(request);
      },
    };

    const result = await forgetEverything(pairedDuringSignOut, installationOnly, yes);

    expect(result).toMatchObject({ outcome: "complete", pairings: [origin, lateOrigin] });
    expect(context.deviceKeys.listAccounts()).toEqual([]);
  });

  // Sol-loop round 1, S1: DMW's own Roaming folder that is a link isn't followed; its target's files stay.
  it("removes nothing through a Roaming connector folder that is a link", async () => {
    const { context, home } = windowsInstallation();
    const legacyFolder = path.dirname(context.layout.legacyConfigurationFile ?? "");
    const elsewhere = path.join(home, "Documents", "configs");
    writeFile(path.join(elsewhere, "connector.toml"), "the person's own connector.toml");
    writeFile(path.join(elsewhere, "connector.toml.7.tmp"), "the person's own file");
    fs.mkdirSync(path.dirname(legacyFolder), { recursive: true });
    fs.symlinkSync(elsewhere, legacyFolder, "junction");

    const result = await forgetEverything(context, everything, yes);

    expect(result).toMatchObject({ outcome: "partial", leftovers: [{ kind: "not_removed", path: legacyFolder, reason: "link", remedy: "by_hand" }] });
    expect(filesUnder(elsewhere)).toEqual({ "connector.toml": "the person's own connector.toml", "connector.toml.7.tmp": "the person's own file" });
    expect(fs.existsSync(context.paths.dataDirectory)).toBe(false);
  });

  // Sol-loop round 1, S3: what runs is decided after the answer, not before the question.
  it("refuses when a connector starts for another server while the question is open, and changes nothing", async () => {
    const { context, apiKeys } = windowsInstallation();
    let started: ProcessLock | undefined;
    const answerAfterAStart = (): Promise<boolean> => {
      started = ProcessLock.acquire(serverDataDirectory(context.paths.dataDirectory, "https://other.example.invalid"));
      return Promise.resolve(true);
    };
    try {
      await expect(forgetEverything(context, everything, answerAfterAStart)).rejects.toThrow(UsageError);
    } finally {
      started?.release();
    }
    expect(context.deviceKeys.listAccounts()).toEqual([origin]);
    expect(apiKeys.listAccounts()).toEqual(["anthropic"]);
    expect(fs.existsSync(context.paths.configurationFile)).toBe(true);
  });

  // Spec: the lead, 7 Nov 09:18: a held lock is a running connector. An agent's sign-in being changed
  // (C1-P1's account scope) refuses the erasure before it asks.
  it("refuses while an agent's sign-in for DMW is being changed, and changes nothing", async () => {
    const { context, apiKeys } = windowsInstallation();
    const changing = beginScopeChange(context.paths.dataDirectory, "0".repeat(32));
    if (changing.kind !== "held") throw new Error("the fictional scope was busy already");
    try {
      await expect(forgetEverything(context, everything, yes)).rejects.toThrow(UsageError);
    } finally {
      changing.change.release();
    }
    expect(context.deviceKeys.listAccounts()).toEqual([origin]);
    expect(apiKeys.listAccounts()).toEqual(["anthropic"]);
    expect(fs.existsSync(context.paths.configurationFile)).toBe(true);
  });

  // Spec: the same, for a change that starts while the profiles are signed out: every file stays for a
  // second try, and the result names the account scope in use.
  it("keeps every file when an agent's sign-in starts changing while signing out", async () => {
    const { context } = windowsInstallation();
    const scopeKey = "a".repeat(32);
    let changing: ReturnType<typeof beginScopeChange> | undefined;
    const signOut = context.signOutAgentProfile;
    const changedDuringSignOut: ErasureContext = {
      ...context,
      signOutAgentProfile: async (request) => {
        changing ??= beginScopeChange(context.paths.dataDirectory, scopeKey);
        return await signOut(request);
      },
    };
    const before = filesUnder(context.paths.dataDirectory);
    try {
      const result = await forgetEverything(changedDuringSignOut, installationOnly, yes);

      expect(result).toMatchObject({
        outcome: "partial",
        leftovers: [{ kind: "not_removed", path: path.join(accountScopesFolder(context.paths.dataDirectory), scopeKey), reason: "in_use", remedy: "retry" }],
      });
    } finally {
      if (changing?.kind === "held") changing.change.release();
    }
    expect(Object.keys(filesUnder(context.paths.dataDirectory))).toEqual(expect.arrayContaining(Object.keys(before)));
  });

  // Spec: the brief: never the person's folders: a data override naming home is refused, not emptied.
  it("removes nothing of a home folder named as the data folder", async () => {
    const { home, environment } = fictionalUser("forget-home");
    writeFile(path.join(home, "Documents", "thesis.txt"), "fictional");
    const overridden = { ...environment, [dataDirectoryVariable]: home };
    const context: ErasureContext = { paths: defaultConnectorPaths(overridden, "win32"), layout: connectorLayout(overridden, "win32"), deviceKeys: new InMemorySecretStore(), apiKeys: new InMemorySecretStore(), signOutAgentProfile:signOutAnswering().port };

    const result = await forgetEverything(context, everything, yes);

    expect(result).toMatchObject({ outcome: "partial", leftovers: [{ kind: "not_removed", path: home, reason: "protected" }] });
    expect(filesUnder(path.join(home, "Documents"))).toEqual({ "thesis.txt": "fictional" });
  });

  // Spec: CN-2 as built (device keys per data folder) and the brief: a second installation's erasure
  // leaves the default installation's configuration, data and key.
  it("leaves the default installation alone when a second installation with its own data folder is erased", async () => {
    const first = windowsInstallation();
    const secondData = path.join(first.home, "second-installation");
    const environment = { ...first.environment, [dataDirectoryVariable]: secondData };
    const second: ErasureContext = {
      paths: defaultConnectorPaths(environment, "win32"),
      layout: connectorLayout(environment, "win32"),
      deviceKeys: new InstallationDeviceKeyStore(first.keychain, secondData),
      apiKeys: first.apiKeys,
      signOutAgentProfile:signOutAnswering().port,
    };
    second.deviceKeys.write(origin, "the second installation's key");
    const firstFiles = filesUnder(first.context.paths.dataDirectory);

    const result = await forgetEverything(second, installationOnly, yes);

    expect(result).toMatchObject({ outcome: "complete", kept: expect.arrayContaining([{ kind: "shared_configuration", path: first.context.paths.configurationFile }]) as unknown });
    expect(fs.existsSync(secondData)).toBe(false);
    expect(filesUnder(first.context.paths.dataDirectory)).toEqual(firstFiles);
    expect(first.context.deviceKeys.listAccounts()).toEqual([origin]);
  });

  // Spec: the brief and Q-48: an unreachable keychain is a partial result, never full erasure.
  it("still deletes the files where the keychain can't be reached, and says the keys may remain", async () => {
    const { context } = windowsInstallation();
    const noKeychain: SecretStore = {
      read: () => { throw new SecretStoreUnavailableError("fictional: no Secret Service"); },
      write: () => { throw new SecretStoreUnavailableError("fictional: no Secret Service"); },
      remove: () => { throw new SecretStoreUnavailableError("fictional: no Secret Service"); },
      listAccounts: () => { throw new SecretStoreUnavailableError("fictional: no Secret Service"); },
    };
    const questions: string[] = [];

    const result = await forgetEverything({ ...context, deviceKeys: noKeychain, apiKeys: noKeychain }, everything, (question) => { questions.push(question); return Promise.resolve(true); });

    expect(questions[0]).toContain("can't be reached");
    expect(result).toMatchObject({ outcome: "partial" });
    expect(leftoverKinds(result)).toEqual(["keychain_unreachable", "keychain_unreachable"]);
    expect(fs.existsSync(context.paths.dataDirectory)).toBe(false);
  });

  // Spec: the brief: a locked file is a partial result naming it; the rest still goes.
  it("reports a data folder still in use and removes the rest", async () => {
    const { context } = windowsInstallation();
    const legacyFile = context.layout.legacyConfigurationFile ?? "";
    writeFile(legacyFile, "");
    const remove = fs.promises.rm.bind(fs.promises);
    vi.spyOn(fs.promises, "rm").mockImplementation((target, options) => {
      if (String(target) === context.paths.dataDirectory) return Promise.reject(Object.assign(new Error("EBUSY, fictional"), { code: "EBUSY" }));
      return remove(target, options);
    });

    const result = await forgetEverything(context, everything, yes);

    expect(result).toMatchObject({ outcome: "partial", leftovers: [{ kind: "not_removed", path: context.paths.dataDirectory, reason: "in_use", code: "EBUSY", remedy: "retry" }] });
    expect(fs.existsSync(legacyFile)).toBe(false);
  });

  // Spec: RE-7 (asks first) and connector-protocol "Authentication" 5 (one process per server).
  it("changes nothing when the answer is no, or while the connector runs, even with a broken configuration", async () => {
    const { context, apiKeys } = windowsInstallation();
    writeFile(context.paths.configurationFile, "[[servers]\norigin = ");
    expect(await forgetEverything(context, everything, () => Promise.resolve(false))).toBe("declined");
    expect(context.deviceKeys.listAccounts()).toEqual([origin]);
    expect(apiKeys.listAccounts()).toEqual(["anthropic"]);
    const lock = ProcessLock.acquire(serverDataDirectory(context.paths.dataDirectory, origin));
    try {
      await expect(forgetEverything(context, everything, yes)).rejects.toThrow(UsageError);
    } finally {
      lock.release();
    }
    expect(fs.existsSync(context.paths.configurationFile)).toBe(true);
    expect(context.deviceKeys.listAccounts()).toEqual([origin]);
  });

  // Spec: the plan's P6 row: the installer reads the outcome; `--json` is its documented, versioned form.
  it("reports the outcome for an installer as one versioned JSON object", async () => {
    const { context } = windowsInstallation({ answers: { "claude-code": { kind: "not_signed_out", reason: "not_verified" } } });
    const result = await forgetEverything(context, installationOnly, yes);
    if (result === "declined") throw new Error("not asked");

    expect(JSON.parse(JSON.stringify(erasureReport(result)))).toMatchObject({
      format: "dmw-connector-erasure/1",
      scope: "installation",
      outcome: "partial",
      pairings: [origin],
      leftovers: [{ kind: "sign_out_unconfirmed", agent_id: "claude-code", remedy: "even_if_signed_in" }],
      kept: [{ kind: "api_keys", count: 1 }],
    });
  });
});
