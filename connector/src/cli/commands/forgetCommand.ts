import fs from "node:fs";
import path from "node:path";

import { ConfigurationWriter } from "../../config/configurationWriter.js";
import { ConfigurationError } from "../../config/loadConfiguration.js";
import { serverDataDirectory } from "../../config/paths.js";
import { parseServerOrigin } from "../../config/serverOrigin.js";
import { clearActiveServer, removePairingRecord } from "../../identity/pairingRecord.js";
import { ProcessLock } from "../../runtime/processLock.js";
import { secretServices, SecretStoreUnavailableError } from "../../secrets/secretStore.js";
import { createCommandContext, selectServer, UsageError, type CommandContext, type CommonFlags } from "../commandContext.js";
import { confirm, printLine } from "../terminal.js";

/**
 * `dmw-connector forget`: deletes the local device key and removes what pairing added, the pairing
 * record and the server's `[[servers]]` entry (F118); revoking happens in the web app (CN-2).
 * With `--all`, everything the connector keeps on this PC: every pairing and device key, the
 * API keys, its configuration and its data, as the install script's `--uninstall` asks
 * (docs/connector-release.md RE-7); `--yes` answers its question.
 */
export async function forgetCommand(flags: CommonFlags & { readonly all?: boolean; readonly yes?: boolean }): Promise<number> {
  const context = createCommandContext(flags);
  if (flags.all === true) return await forgetEverything(context, flags.yes === true ? () => Promise.resolve(true) : confirm);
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
 * Deletes every device key of this installation and every API key from the keychain, then the
 * data folder (pairings, logs, journals, downloaded agent programs) and the configuration file.
 * Keys go first: a folder deleted before them would leave keys nobody can find again. Where the
 * keychain can't be reached (Q-48), as on a server that never paired, the files still go, and
 * it says which keychain entries it couldn't check.
 */
export async function forgetEverything(
  context: Pick<CommandContext, "paths" | "configuration" | "deviceKeys" | "apiKeys">,
  ask: (question: string) => Promise<boolean>,
): Promise<number> {
  const { dataDirectory, configurationFile } = context.paths;
  const keys = keysInKeychain(context);
  const origins = [...new Set([
    ...context.configuration.servers.map((server) => parseServerOrigin(server.origin)),
    ...(keys?.devices ?? []),
  ])].sort();
  if (origins.some((origin) => ProcessLock.holder(serverDataDirectory(dataDirectory, origin)) !== null)) {
    throw new UsageError("Stop the running connector first.");
  }
  const question = keys === null
    ? `The keychain can't be reached, so keys in it stay. Delete ${configurationFile} and ${dataDirectory}?`
    : `Delete everything the DMW Connector keeps on this PC: ${String(origins.length)} pairing(s) and their keys, ` +
      `${String(keys.api.length)} API key(s), ${configurationFile} and ${dataDirectory}?`;
  if (!(await ask(question))) return 1;
  if (keys !== null) {
    for (const origin of origins) context.deviceKeys.remove(origin);
    for (const account of keys.api) context.apiKeys.remove(account);
  } else {
    printLine(`Kept in the keychain, if any: the entries of ${secretServices.deviceKeys} and ${secretServices.apiKeys}.`);
  }
  fs.rmSync(dataDirectory, { recursive: true, force: true });
  fs.rmSync(configurationFile, { force: true });
  // The folders above them, DMW's, unless something else is kept there.
  for (const folder of [path.dirname(dataDirectory), path.dirname(configurationFile), path.dirname(path.dirname(configurationFile))]) removeIfEmpty(folder);
  printLine(`Deleted. Revoke ${origins.length === 1 ? "this PC" : "these pairings"} in the web app as well: ${origins.join(", ") || "none"}.`);
  return 0;
}

/** This installation's device keys and the API keys, or `null` where there is no keychain to ask. */
function keysInKeychain(context: Pick<CommandContext, "deviceKeys" | "apiKeys">): { readonly devices: string[]; readonly api: string[] } | null {
  try {
    return { devices: context.deviceKeys.listAccounts(), api: context.apiKeys.listAccounts() };
  } catch (error) {
    if (error instanceof SecretStoreUnavailableError) return null;
    throw error;
  }
}

function removeIfEmpty(folder: string): void {
  try {
    fs.rmdirSync(folder);
  } catch {
    // Not empty, or gone already: either way nothing of the connector's is left in it.
  }
}
