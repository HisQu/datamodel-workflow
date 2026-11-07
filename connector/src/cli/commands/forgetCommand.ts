import fs from "node:fs";
import path from "node:path";

import { configurationLockFile, ConfigurationWriter } from "../../config/configurationWriter.js";
import { connectorVersion } from "../../config/connectorVersion.js";
import { ConfigurationError, firstLoadableConfiguration } from "../../config/loadConfiguration.js";
import { serverDataDirectories, type ConnectorLayout, type ConnectorPaths } from "../../config/paths.js";
import { clearActiveServer, readPairingRecord, removePairingRecord } from "../../identity/pairingRecord.js";
import { agentProfilesFolder } from "../../routes/acp/adapterLaunch.js";
import { accountScopesFolder, holdAccountScopes } from "../../routes/acp/agentAccount/accountScopes.js";
import type { ProfileSignOutOutcome, ProfileSignOutProblem } from "../../routes/acp/agentAccount/profileSignOut.js";
import { ConnectorAlreadyRunningError, ProcessLock } from "../../runtime/processLock.js";
import { secretServices, SecretStoreUnavailableError } from "../../secrets/secretStore.js";
import { atomicWriteLeftovers } from "../../storage/atomicJsonFile.js";
import {
  isSameOrInside,
  isSamePath,
  linkedFolderAbove,
  ownedFolder,
  removeEmptyFolder,
  removeOwnedFile,
  removeOwnedTree,
  type KeptEntry,
  type OwnedRemoval,
  type RemovalGuard,
} from "../../storage/folderRemoval.js";
import { createCommandContext, createErasureContext, selectServer, UsageError, type CommonFlags, type ErasureContext } from "../commandContext.js";
import { confirm, printLine } from "../terminal.js";

/** `--installation`: this installation's keys, sign-ins for DMW, configuration and data. `--all` adds the API keys. */
export type ErasureScope = "installation" | "everything";

export interface ErasureRequest {
  readonly scope: ErasureScope;
  /** Removes a DMW-only profile's files even where its sign-out isn't confirmed (`--even-if-signed-in`). */
  readonly evenIfSignedIn: boolean;
}

/** What the person can do about a leftover: run it again, add `--even-if-signed-in`, remove it by hand, or nothing more DMW can do. */
export type Remedy = "retry" | "even_if_signed_in" | "by_hand" | "none";

/** What stays after `forget`, and why (connector.md, "Removing the connector"). */
export type Leftover =
  | { readonly kind: "keychain_unreachable"; readonly service: string; readonly remedy: "retry" }
  | { readonly kind: "sign_out_unconfirmed"; readonly agent_id: string; readonly folder: string; readonly reason: ProfileSignOutProblem; readonly remedy: "even_if_signed_in" }
  | { readonly kind: "sign_in_may_remain"; readonly agent_id: string; readonly reason: ProfileSignOutProblem; readonly remedy: "none" }
  | { readonly kind: "not_removed"; readonly path: string; readonly reason: "link" | "protected" | "unexpected_entry" | "in_use"; readonly code?: string; readonly remedy: "retry" | "by_hand" };

/** What stays on purpose: the OS account's shared API keys, or the default installation's configuration. */
export type Kept =
  | { readonly kind: "api_keys"; readonly count: number }
  | { readonly kind: "shared_configuration"; readonly path: string };

/** The erasure's outcome; `complete` only when nothing of the scope is left (C1-I2). */
export interface ErasureResult {
  readonly scope: ErasureScope;
  readonly outcome: "complete" | "partial";
  /** The servers this PC was paired with: revoke it there as well. */
  readonly pairings: readonly string[];
  readonly leftovers: readonly Leftover[];
  readonly kept: readonly Kept[];
}

/** Exit codes of `forget --installation` and `--all`: 0 complete, 3 partial, 1 declined; 2 refused (an expected error). */
const partialExitCode = 3;

/**
 * `dmw-connector forget`: deletes the local device key and removes what pairing added, the pairing
 * record and the server's `[[servers]]` entry (F118); revoking happens in the web app (CN-2).
 * With `--installation` or `--all`, everything this installation keeps on this PC, as an uninstall asks
 * (docs/connector-release.md RE-7); `--all` deletes the OS account's API keys too. `--yes` answers its
 * question, `--even-if-signed-in` removes a DMW-only profile whose sign-out isn't confirmed, and `--json`
 * prints the outcome as one line for an installer.
 */
export async function forgetCommand(flags: CommonFlags & {
  readonly all?: boolean;
  readonly installation?: boolean;
  readonly yes?: boolean;
  readonly evenIfSignedIn?: boolean;
  readonly json?: boolean;
}): Promise<number> {
  if (flags.all === true || flags.installation === true) {
    if (flags.all === true && flags.installation === true) throw new UsageError("Choose one: --installation keeps the API keys, --all deletes them too.");
    if (flags.server !== undefined) throw new UsageError("--server forgets one server; --installation and --all forget every one.");
    const request: ErasureRequest = { scope: flags.all === true ? "everything" : "installation", evenIfSignedIn: flags.evenIfSignedIn === true };
    const result = await forgetEverything(createErasureContext(flags), request, flags.yes === true ? () => Promise.resolve(true) : confirm);
    if (result === "declined") return 1;
    if (flags.json === true) printLine(JSON.stringify(erasureReport(result)));
    else for (const line of erasureLines(result)) printLine(line);
    return result.outcome === "complete" ? 0 : partialExitCode;
  }
  if (flags.evenIfSignedIn === true || flags.json === true) throw new UsageError("--even-if-signed-in and --json go with --installation or --all.");
  const context = createCommandContext(flags);
  const server = selectServer(context, flags);
  if (ProcessLock.holder(server.directory) !== null) throw new UsageError("Stop the running connector first.");
  if (!(await confirm(`Delete this PC's key for ${server.origin}? It must be paired again afterwards.`))) return 1;
  context.deviceKeys.remove(server.origin);
  removePairingRecord(server.directory);
  clearActiveServer(context.paths.dataDirectory, server.origin);
  context.logger.log("info", "pairing_forgotten", { server: server.origin });
  try {
    new ConfigurationWriter(context.paths.configurationFile).removeServer(server.origin);
  } catch (error) {
    if (!(error instanceof ConfigurationError)) throw error;
    printLine(`Deleted the key, but ${error.problems.join("; ")} (${error.configurationFile}).`);
    return 1;
  }
  printLine("Deleted. Revoke the device in the web app as well.");
  return 0;
}

/**
 * The one eraser of an installation (C1-I2, built provisionally), for `forget --installation` and
 * `--all` and so for every uninstall. It needs no `connector.toml` that loads: pairings come from the
 * keychain and the data folder. In order: refuse while a connector runs; ask; sign out each DMW-only
 * agent profile natively (never an extend agent's own); delete the keys, which a deleted folder would
 * leave unfindable; then the exact files the layout names, links removed and never followed, and DMW's
 * own folders above them once empty. Anything left is named with what to do about it.
 */
export async function forgetEverything(context: ErasureContext, request: ErasureRequest, ask: (question: string) => Promise<boolean>): Promise<ErasureResult | "declined"> {
  const { paths, layout } = context;
  const guard: RemovalGuard = { protectedFolders: layout.protectedFolders, ownFolders: layout.ownParentFolders };
  const files = installationFiles(paths, layout);
  // Nothing reached through a link, or in a folder that holds the person's own, counts as this
  // installation's: no profile there is signed out, no key named after it removed, nothing listed.
  const root = ownedFolder(files.dataDirectory, guard);
  const rootProblem = root === "folder" || root === "absent" ? null : root;
  const ownRoot = rootProblem === null;
  if (ownRoot && serverDataDirectories(files.dataDirectory).some((directory) => ProcessLock.holder(directory) !== null)) throw runningConnector();
  // An agent's sign-in for DMW being changed, or used by a turn, refuses it too (C1-P1's account scopes).
  if (ownRoot) {
    const scopes = holdAccountScopes(files.dataDirectory);
    if (scopes.kind === "busy") throw new UsageError("An agent's sign-in for DMW is being changed or used; let it finish first.");
    scopes.release();
  }
  const preview = keysInKeychain(context);
  if (!(await ask(erasureQuestion(request.scope, ownRoot ? pairedOrigins(serverDataDirectories(files.dataDirectory), preview?.devices ?? []) : [], preview, files)))) return "declined";
  // What runs and what is paired is read again after the answer: a start meanwhile refuses it.
  const servers = ownRoot ? HeldServers.of(files.dataDirectory) : null;
  let scopes: ReturnType<typeof holdAccountScopes> | null = null;
  try {
    const leftovers: Leftover[] = [];
    const kept: Kept[] = [];
    if (rootProblem !== null) leftovers.push(notRemoved(rootProblem));
    const signOut = servers === null ? { leftovers: [], filesStay: false } : await signOutDedicatedProfiles(context, request.evenIfSignedIn);
    leftovers.push(...signOut.leftovers);
    // Servers paired or started while signing out are taken now, before the keys are read: a pairing
    // finished meanwhile loses its key with the rest. One a connector runs for keeps every file, as an
    // unconfirmed sign-out does: the agent's program and profile are what a second try needs.
    const startedMeanwhile = servers?.holdNew() ?? [];
    for (const directory of startedMeanwhile) leftovers.push({ kind: "not_removed", path: directory, reason: "in_use", remedy: "retry" });
    // Every agent sign-in's scope is held from here until the files go, after the sign-outs, which take
    // their own: one being changed or used meanwhile keeps every file too.
    scopes = servers === null ? null : holdAccountScopes(files.dataDirectory);
    const busyScopes = scopes?.kind === "busy" ? scopes.scopeKeys : [];
    for (const scopeKey of busyScopes) leftovers.push({ kind: "not_removed", path: path.join(accountScopesFolder(files.dataDirectory), scopeKey), reason: "in_use", remedy: "retry" });
    const keys = keysInKeychain(context);
    const pairings = servers === null ? [] : pairedOrigins(servers.directories, keys?.devices ?? []);
    // While a connector runs, its installation's device keys stay with its files.
    leftovers.push(...removeKeys(context, request.scope, keys, servers === null || startedMeanwhile.length > 0 ? null : pairings, kept));
    // A held lock file can't be deleted on Windows; nothing starts in the moment until the files go.
    servers?.release();
    if (scopes?.kind === "held") scopes.release();
    if (!signOut.filesStay && startedMeanwhile.length === 0 && busyScopes.length === 0) leftovers.push(...await removeFiles(files, guard, ownRoot));
    if (files.sharedConfigurationFile !== null && fs.existsSync(files.sharedConfigurationFile)) kept.push({ kind: "shared_configuration", path: files.sharedConfigurationFile });
    return { scope: request.scope, outcome: leftovers.length === 0 ? "complete" : "partial", pairings, leftovers, kept };
  } finally {
    servers?.release();
    if (scopes?.kind === "held") scopes.release();
  }
}

function runningConnector(): UsageError {
  return new UsageError("Stop the running connector first.");
}

function notRemoved(kept: KeptEntry): Leftover {
  return { kind: "not_removed", path: kept.path, reason: kept.reason, ...(kept.code === undefined ? {} : { code: kept.code }), remedy: kept.reason === "in_use" ? "retry" : "by_hand" };
}

/** The process locks of the data folder's servers, held while the erasure runs, so no connector starts for them. */
class HeldServers {
  private readonly locks = new Map<string, ProcessLock>();

  private constructor(private readonly dataDirectory: string) {}

  /** Takes every server's lock; refuses, holding none, when a connector runs for one. */
  static of(dataDirectory: string): HeldServers {
    const held = new HeldServers(dataDirectory);
    if (held.holdNew().length > 0) {
      held.release();
      throw runningConnector();
    }
    return held;
  }

  get directories(): string[] {
    return [...this.locks.keys()];
  }

  /** Takes the locks of server folders that appeared since; returns those a running connector holds. */
  holdNew(): string[] {
    const running: string[] = [];
    for (const directory of serverDataDirectories(this.dataDirectory)) {
      if (this.locks.has(directory)) continue;
      try {
        this.locks.set(directory, ProcessLock.acquire(directory));
      } catch (error) {
        if (!(error instanceof ConnectorAlreadyRunningError)) throw error;
        running.push(directory);
      }
    }
    return running;
  }

  release(): void {
    for (const lock of this.locks.values()) lock.release();
    this.locks.clear();
  }
}

/** The result as `--json` prints it: one object, versioned, for the installers (P6). */
export function erasureReport(result: ErasureResult): { readonly format: "dmw-connector-erasure/1" } & ErasureResult {
  return { format: "dmw-connector-erasure/1", ...result };
}

/** The files of this installation: the data folder, the configuration where this installation owns it, and an older connector's. */
interface InstallationFiles {
  readonly dataDirectory: string;
  /** `connector.toml`, unless the default installation keeps it (a data override with the default file). */
  readonly configurationFile: string | null;
  readonly sharedConfigurationFile: string | null;
  readonly legacyConfigurationFile: string | null;
}

/** The configuration files outside the data folder, which go with it otherwise (Windows' default layout). */
function separateFiles(files: InstallationFiles): string[] {
  return [files.configurationFile, files.legacyConfigurationFile].filter((file): file is string => file !== null && !isSameOrInside(file, files.dataDirectory));
}

function installationFiles(paths: ConnectorPaths, layout: ConnectorLayout): InstallationFiles {
  const defaultConfiguration = isSamePath(paths.configurationFile, layout.configurationFile);
  const defaultData = isSamePath(paths.dataDirectory, layout.dataDirectory);
  const ownsConfiguration = !defaultConfiguration || defaultData;
  return {
    dataDirectory: paths.dataDirectory,
    configurationFile: ownsConfiguration ? paths.configurationFile : null,
    sharedConfigurationFile: ownsConfiguration ? null : paths.configurationFile,
    legacyConfigurationFile: defaultConfiguration && defaultData ? layout.legacyConfigurationFile : null,
  };
}

/** This installation's device keys and the API keys, or `null` where there is no keychain to ask. */
function keysInKeychain(context: Pick<ErasureContext, "deviceKeys" | "apiKeys">): { readonly devices: string[]; readonly api: string[] } | null {
  try {
    return { devices: context.deviceKeys.listAccounts(), api: context.apiKeys.listAccounts() };
  } catch (error) {
    if (error instanceof SecretStoreUnavailableError) return null;
    throw error;
  }
}

/** The servers with a key of this installation or a pairing record in its data folder. */
function pairedOrigins(servers: readonly string[], deviceAccounts: readonly string[]): string[] {
  const recorded = servers.flatMap((directory) => {
    try {
      const origin = readPairingRecord(directory)?.server_origin;
      return origin === undefined ? [] : [origin];
    } catch {
      // A record that doesn't read names no server; its key is still found in the keychain.
      return [];
    }
  });
  return [...new Set([...deviceAccounts, ...recorded])].sort();
}

function erasureQuestion(scope: ErasureScope, pairings: readonly string[], keys: { readonly api: readonly string[] } | null, files: InstallationFiles): string {
  const fileList = [files.dataDirectory, ...separateFiles(files)].join(", ");
  if (keys === null) return `The keychain can't be reached, so keys in it stay. Delete ${fileList}?`;
  const apiKeys = scope === "everything" ? `${String(keys.api.length)} API key(s), ` : "";
  const kept = scope === "installation" && keys.api.length > 0 ? ` The ${String(keys.api.length)} API key(s) stay.` : "";
  return `Delete what this DMW Connector keeps on this PC: ${String(pairings.length)} pairing(s) and their keys, its agents' sign-ins for DMW, ${apiKeys}${fileList}?${kept}`;
}

/**
 * Signs out each DMW-only profile of the data folder in its own folder (agent-profiles.md AP-1): only
 * real folders there, never through a link and never an extend agent's own profile. A sign-out not
 * confirmed keeps every file for a second try, unless `--even-if-signed-in` removes them anyway.
 */
async function signOutDedicatedProfiles(context: ErasureContext, evenIfSignedIn: boolean): Promise<{ readonly leftovers: Leftover[]; readonly filesStay: boolean }> {
  const { dataDirectory } = context.paths;
  const folders = dedicatedProfileFolders(dataDirectory);
  if (folders.length === 0) return { leftovers: [], filesStay: false };
  const configuration = firstLoadableConfiguration([context.paths.configurationFile, ...(context.layout.legacyConfigurationFile === null ? [] : [context.layout.legacyConfigurationFile])]);
  const leftovers: Leftover[] = [];
  let filesStay = false;
  for (const folder of folders) {
    const agentId = path.basename(folder);
    let outcome: ProfileSignOutOutcome;
    try {
      outcome = await context.signOutAgentProfile({
        agentId,
        agent: configuration.agents[agentId] ?? null,
        dataDirectory,
        setup: "dmw_only",
        connectorVersion,
        initializeTimeoutMilliseconds: configuration.limits.agent_initialize_timeout_seconds * 1000,
      });
    } catch {
      // The port answers rather than throws; one that throws signed nothing out that DMW knows of.
      outcome = { kind: "not_signed_out", reason: "sign_out_failed" };
    }
    if (outcome.kind !== "not_signed_out") continue;
    if (evenIfSignedIn) {
      leftovers.push({ kind: "sign_in_may_remain", agent_id: agentId, reason: outcome.reason, remedy: "none" });
    } else {
      leftovers.push({ kind: "sign_out_unconfirmed", agent_id: agentId, folder, reason: outcome.reason, remedy: "even_if_signed_in" });
      filesStay = true;
    }
  }
  return { leftovers, filesStay };
}

/**
 * The DMW-only profiles' folders: real folders only, in a profiles folder that is not a link, so a
 * profile reached through a link is never signed out.
 */
function dedicatedProfileFolders(dataDirectory: string): string[] {
  const folder = agentProfilesFolder(dataDirectory);
  if (linkedFolderAbove(folder, [folder]) !== null) return [];
  try {
    return fs.readdirSync(folder, { withFileTypes: true })
      .filter((entry) => entry.isDirectory())
      .map((entry) => path.join(folder, entry.name))
      .sort();
  } catch (error) {
    if (["ENOENT", "ENOTDIR"].includes((error as NodeJS.ErrnoException).code ?? "")) return [];
    throw error;
  }
}

/**
 * Deletes this installation's device keys of `pairings`, none for `null` (a data folder that isn't this
 * installation's own), and with `--all` every API key; the keychain going away midway is a leftover.
 */
function removeKeys(context: ErasureContext, scope: ErasureScope, keys: { readonly api: readonly string[] } | null, pairings: readonly string[] | null, kept: Kept[]): Leftover[] {
  const unreachable = (service: string): Leftover => ({ kind: "keychain_unreachable", service, remedy: "retry" });
  const leftovers: Leftover[] = [];
  const removing = (service: string, remove: () => void): void => {
    try {
      remove();
    } catch (error) {
      if (!(error instanceof SecretStoreUnavailableError)) throw error;
      leftovers.push(unreachable(service));
    }
  };
  if (keys === null) {
    if (pairings !== null) leftovers.push(unreachable(secretServices.deviceKeys));
    if (scope === "everything") leftovers.push(unreachable(secretServices.apiKeys));
    return leftovers;
  }
  if (pairings !== null) removing(secretServices.deviceKeys, () => { for (const origin of pairings) context.deviceKeys.remove(origin); });
  if (scope === "everything") removing(secretServices.apiKeys, () => { for (const account of keys.api) context.apiKeys.remove(account); });
  else if (keys.api.length > 0) kept.push({ kind: "api_keys", count: keys.api.length });
  return leftovers;
}

/**
 * Deletes the data folder when it is this installation's own, the configuration files outside it with
 * their lock and unfinished writes, then DMW's empty folders above them. Nothing below a link at one of
 * DMW's own folders is listed or removed.
 */
async function removeFiles(files: InstallationFiles, guard: RemovalGuard, ownRoot: boolean): Promise<Leftover[]> {
  const leftovers: Leftover[] = [];
  const note = (removal: OwnedRemoval): void => {
    if (removal.kind === "kept") leftovers.push(notRemoved(removal));
  };
  if (ownRoot) note(await removeOwnedTree(files.dataDirectory, guard));
  for (const file of separateFiles(files)) {
    const linked = linkedFolderAbove(file, guard.ownFolders);
    if (linked !== null) {
      note({ kind: "kept", path: linked, reason: "link" });
      continue;
    }
    for (const target of [file, configurationLockFile(file), ...atomicWriteLeftovers(file)]) note(await removeOwnedFile(target, guard));
  }
  for (const folder of guard.ownFolders) removeEmptyFolder(folder, guard);
  return leftovers;
}

/** The outcome in the person's words, as `forget --installation` and `--all` print it without `--json`. */
export function erasureLines(result: ErasureResult): string[] {
  const revoke = `Revoke ${result.pairings.length === 1 ? "this PC" : "these pairings"} in the web app as well: ${result.pairings.join(", ") || "none"}.`;
  const lines = [result.outcome === "complete" ? `Deleted. ${revoke}` : `Deleted what it could; some things stay. ${revoke}`];
  for (const item of result.kept) {
    // Only `--installation`, the installers' scope, keeps API keys, and an installer removes the program
    // next: so no command of it here; the installers say how to delete the keys without it (C1-P6).
    lines.push(item.kind === "api_keys"
      ? `Kept ${String(item.count)} API key(s) in the OS keychain: every DMW Connector of this user account shares them.`
      : `Kept ${item.path}: the DMW Connector with the default data folder uses it too.`);
  }
  for (const leftover of result.leftovers) lines.push(`- ${leftoverLine(leftover)}`);
  return lines;
}

function leftoverLine(leftover: Leftover): string {
  switch (leftover.kind) {
    case "keychain_unreachable":
      return `Keys in the keychain (${leftover.service}): it can't be reached. Run this again once it can.`;
    case "sign_out_unconfirmed":
      return `${leftover.agent_id}'s sign-in for DMW (${leftover.folder}): ${signOutProblemText[leftover.reason]}. Its files stay so it can be signed out: run this again, or add --even-if-signed-in to delete them anyway; its login may then stay in the OS keychain.`;
    case "sign_in_may_remain":
      return `${leftover.agent_id}'s sign-in for DMW may stay in the OS keychain (${signOutProblemText[leftover.reason]}); its files are deleted.`;
    case "not_removed":
      return `${leftover.path}: ${notRemovedReason(leftover)}`;
  }
}

/** C1-P1's sign-out problems in the person's words. */
const signOutProblemText: Readonly<Record<ProfileSignOutProblem, string>> = {
  busy: "a DMW turn or another sign-in or sign-out uses it now",
  unknown_agent: "DMW no longer knows which agent it belongs to",
  no_sign_out: "the agent offers no sign-out DMW can run",
  sign_out_failed: "signing out failed",
  not_verified: "the agent couldn't confirm the sign-out",
  still_signed_in: "the agent still reports a sign-in",
};

function notRemovedReason(leftover: Extract<Leftover, { kind: "not_removed" }>): string {
  switch (leftover.reason) {
    case "in_use":
      return `in use${leftover.code === undefined ? "" : ` (${leftover.code})`}. Close what holds it and run this again.`;
    case "link":
      return "a link, which DMW doesn't follow. Remove it by hand if it is the connector's.";
    case "protected":
      return "it is or holds your own or DMW's shared folders, so DMW removes nothing there.";
    case "unexpected_entry":
      return "not the file or folder DMW expects there. Remove it by hand if it is the connector's.";
  }
}
