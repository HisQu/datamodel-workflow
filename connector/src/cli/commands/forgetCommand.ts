import fs from "node:fs";
import path from "node:path";

import { ConfigurationWriter } from "../../config/configurationWriter.js";
import { ConfigurationError, configuredAgents } from "../../config/loadConfiguration.js";
import { serverDataDirectories, type ConnectorLayout, type ConnectorPaths } from "../../config/paths.js";
import { clearActiveServer, readPairingRecord, removePairingRecord } from "../../identity/pairingRecord.js";
import { agentProfileDirectory } from "../../routes/acp/adapterLaunch.js";
import { ConnectorAlreadyRunningError, ProcessLock } from "../../runtime/processLock.js";
import { secretServices, SecretStoreUnavailableError } from "../../secrets/secretStore.js";
import { atomicWriteLeftovers } from "../../storage/atomicJsonFile.js";
import { isSameOrInside, isSamePath, removeEmptyFolder, removeOwnedFile, removeOwnedTree, type OwnedRemoval } from "../../storage/folderRemoval.js";
import { createCommandContext, createErasureContext, selectServer, UsageError, type CommonFlags, type DedicatedSignOut, type ErasureContext } from "../commandContext.js";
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
  | { readonly kind: "sign_out_unconfirmed"; readonly agent_id: string; readonly folder: string; readonly reason: string; readonly remedy: "even_if_signed_in" }
  | { readonly kind: "sign_in_may_remain"; readonly agent_id: string; readonly reason: string; readonly remedy: "none" }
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
  const servers = serverDataDirectories(paths.dataDirectory);
  if (servers.some((directory) => ProcessLock.holder(directory) !== null)) throw new UsageError("Stop the running connector first.");
  const keys = keysInKeychain(context);
  const pairings = pairedOrigins(servers, keys?.devices ?? []);
  const files = installationFiles(paths, layout);
  if (!(await ask(erasureQuestion(request.scope, pairings, keys, files)))) return "declined";
  const locks = holdServers(servers);
  try {
    const leftovers: Leftover[] = [];
    const kept: Kept[] = [];
    const signOut = await signOutDedicatedProfiles(context, request.evenIfSignedIn);
    leftovers.push(...signOut.leftovers);
    leftovers.push(...removeKeys(context, request.scope, keys, pairings, kept));
    // An unconfirmed sign-out keeps every file: the agent's program and profile are what a second try needs.
    if (!signOut.filesStay) leftovers.push(...await removeFiles(files, layout));
    if (files.sharedConfigurationFile !== null && fs.existsSync(files.sharedConfigurationFile)) kept.push({ kind: "shared_configuration", path: files.sharedConfigurationFile });
    return { scope: request.scope, outcome: leftovers.length === 0 ? "complete" : "partial", pairings, leftovers, kept };
  } finally {
    for (const lock of locks) lock.release();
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

/** Holds every server's lock while the erasure runs, so no connector starts in between. */
function holdServers(servers: readonly string[]): ProcessLock[] {
  const locks: ProcessLock[] = [];
  try {
    for (const directory of servers) locks.push(ProcessLock.acquire(directory));
    return locks;
  } catch (error) {
    for (const lock of locks) lock.release();
    if (error instanceof ConnectorAlreadyRunningError) throw new UsageError("Stop the running connector first.");
    throw error;
  }
}

/**
 * Signs out each DMW-only profile of the data folder in its own folder (agent-profiles.md AP-1): only
 * real folders there, never through a link and never an extend agent's own profile. A sign-out not
 * confirmed keeps every file for a second try, unless `--even-if-signed-in` removes them anyway.
 */
async function signOutDedicatedProfiles(context: ErasureContext, evenIfSignedIn: boolean): Promise<{ readonly leftovers: Leftover[]; readonly filesStay: boolean }> {
  const folders = dedicatedProfileFolders(context.paths.dataDirectory);
  if (folders.length === 0) return { leftovers: [], filesStay: false };
  const agents = configuredAgents([context.paths.configurationFile, ...(context.layout.legacyConfigurationFile === null ? [] : [context.layout.legacyConfigurationFile])]);
  const leftovers: Leftover[] = [];
  let filesStay = false;
  for (const folder of folders) {
    const agentId = path.basename(folder);
    let outcome: DedicatedSignOut;
    try {
      outcome = await context.signOutDedicatedProfile({ agentId, profileDirectory: folder, setup: "dmw_only", agent: agents[agentId] ?? null });
    } catch (error) {
      // The port answers rather than throws; one that throws signed nothing out that DMW knows of.
      outcome = { kind: "not_signed_out", reason: `signing out failed (${error instanceof Error ? error.name : "unknown"})` };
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

/** The DMW-only profiles' folders: real folders only, so a profile reached through a link is never signed out. */
function dedicatedProfileFolders(dataDirectory: string): string[] {
  // The profiles' folder as `agentProfileDirectory` names it (C1-P1 is asked to export it by name).
  const folder = path.dirname(agentProfileDirectory(dataDirectory, "agent"));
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

/** Deletes this installation's device keys, and with `--all` every API key; the keychain going away midway is a leftover. */
function removeKeys(context: ErasureContext, scope: ErasureScope, keys: { readonly api: readonly string[] } | null, pairings: readonly string[], kept: Kept[]): Leftover[] {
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
    leftovers.push(unreachable(secretServices.deviceKeys));
    if (scope === "everything") leftovers.push(unreachable(secretServices.apiKeys));
    return leftovers;
  }
  removing(secretServices.deviceKeys, () => { for (const origin of pairings) context.deviceKeys.remove(origin); });
  if (scope === "everything") removing(secretServices.apiKeys, () => { for (const account of keys.api) context.apiKeys.remove(account); });
  else if (keys.api.length > 0) kept.push({ kind: "api_keys", count: keys.api.length });
  return leftovers;
}

/** Deletes the data folder, the configuration files and their unfinished writes, then DMW's empty folders above them. */
async function removeFiles(files: InstallationFiles, layout: ConnectorLayout): Promise<Leftover[]> {
  const leftovers: Leftover[] = [];
  const note = (target: string, removal: OwnedRemoval): void => {
    if (removal.kind !== "kept") return;
    leftovers.push({ kind: "not_removed", path: target, reason: removal.reason, ...(removal.code === undefined ? {} : { code: removal.code }), remedy: removal.reason === "in_use" ? "retry" : "by_hand" });
  };
  note(files.dataDirectory, await removeOwnedTree(files.dataDirectory, layout.protectedFolders));
  for (const file of separateFiles(files)) {
    for (const target of [file, ...atomicWriteLeftovers(file)]) note(target, await removeOwnedFile(target));
  }
  for (const folder of layout.ownParentFolders) removeEmptyFolder(folder);
  return leftovers;
}

/** The outcome in the person's words. */
function erasureLines(result: ErasureResult): string[] {
  const revoke = `Revoke ${result.pairings.length === 1 ? "this PC" : "these pairings"} in the web app as well: ${result.pairings.join(", ") || "none"}.`;
  const lines = [result.outcome === "complete" ? `Deleted. ${revoke}` : `Deleted what it could; some things stay. ${revoke}`];
  for (const item of result.kept) {
    lines.push(item.kind === "api_keys"
      ? `Kept ${String(item.count)} API key(s): every DMW Connector of this user account shares them. \`dmw-connector forget --all\` deletes them too.`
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
      return `${leftover.agent_id}'s sign-in for DMW (${leftover.folder}): ${leftover.reason}. Its files stay so it can be signed out: run this again, or add --even-if-signed-in to delete them anyway; its login may then stay in the OS keychain.`;
    case "sign_in_may_remain":
      return `${leftover.agent_id}'s sign-in for DMW may stay in the OS keychain (${leftover.reason}); its files are deleted.`;
    case "not_removed":
      return `${leftover.path}: ${notRemovedReason(leftover)}`;
  }
}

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
