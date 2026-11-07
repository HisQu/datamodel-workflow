import path from "node:path";

import { moveLegacyConfiguration } from "../config/legacyConfigurationMove.js";
import { loadConfiguration, type ConnectorConfiguration } from "../config/loadConfiguration.js";
import { createConnectorGta } from "../gta/connectorGta.js";
import type { GtaSidecar } from "../gta/gtaSidecar.js";
import { connectorLayout, defaultConnectorPaths, serverDataDirectory, type ConnectorLayout, type ConnectorPaths } from "../config/paths.js";
import { parseServerOrigin, type ServerOrigin } from "../config/serverOrigin.js";
import { InstallationDeviceKeyStore } from "../identity/installationDeviceKeyStore.js";
import { readActiveServer, readPairingRecord } from "../identity/pairingRecord.js";
import { RotatingFileSink, StructuredLogger, type Logger } from "../logging/logger.js";
import { PinnedDownloads } from "../packaged/pinnedDownloads.js";
import type { SignOutAgentProfile } from "../routes/acp/agentAccount/profileSignOut.js";
import { LocalFirstApiKeyResolver, type ApiKeyResolver } from "../secrets/apiKeyResolver.js";
import { OsKeychainSecretStore } from "../secrets/osKeychainSecretStore.js";
import { secretServices, type SecretStore } from "../secrets/secretStore.js";
import { UvProgram } from "../tools/python/uvProgram.js";

/** Flags every command understands. */
export interface CommonFlags {
  readonly config?: string | undefined;
  readonly server?: string | undefined;
}

export interface CommandContext {
  readonly paths: ConnectorPaths;
  readonly configuration: ConnectorConfiguration;
  readonly apiKeys: SecretStore;
  readonly deviceKeys: SecretStore;
  readonly logger: Logger;
}

/**
 * What `forget --installation` and `--all` work with: the files and keys, without a `connector.toml` that
 * must load and without a logger, whose folder they delete (C1-I2), and C1-P1's native sign-out of a
 * DMW-only profile.
 */
export interface ErasureContext {
  readonly paths: ConnectorPaths;
  readonly layout: ConnectorLayout;
  readonly apiKeys: SecretStore;
  readonly deviceKeys: SecretStore;
  readonly signOutAgentProfile: SignOutAgentProfile;
}

export class UsageError extends Error {}

/**
 * A command's context. Before the configuration loads, an older connector's `connector.toml` moves beside
 * the data (`moveLegacyConfiguration`, C1-I2); a file named with `--config` stays where it is.
 */
export function createCommandContext(flags: CommonFlags): CommandContext {
  const paths = commandPaths(flags);
  moveLegacyConfiguration(connectorLayout(), paths.configurationFile);
  const configuration = loadConfiguration(paths.configurationFile);
  const logger = new StructuredLogger(
    new RotatingFileSink(
      path.join(paths.dataDirectory, "logs", "connector.jsonl"),
      configuration.logging.maximum_file_bytes,
      configuration.logging.files_kept,
    ),
  );
  return { paths, configuration, ...keyStores(paths), logger };
}

/**
 * Until C1-P1's native sign-out is wired here, no DMW-only profile counts as signed out: `forget` keeps their
 * files and says so, unless `--even-if-signed-in`.
 */
const signOutNotYetAvailable: SignOutAgentProfile = () => Promise.resolve({ kind: "not_signed_out", reason: "no_sign_out" });

/** The erasure's context: every command's paths and keys, and the native sign-out of DMW-only profiles. */
export function createErasureContext(flags: CommonFlags): ErasureContext {
  const paths = commandPaths(flags);
  return { paths, layout: connectorLayout(), ...keyStores(paths), signOutAgentProfile: signOutNotYetAvailable };
}

/** The configuration file in use, `--config` or the platform's, and the data folder. */
function commandPaths(flags: CommonFlags): ConnectorPaths {
  const defaults = defaultConnectorPaths();
  return {
    configurationFile: flags.config === undefined ? defaults.configurationFile : path.resolve(flags.config),
    dataDirectory: defaults.dataDirectory,
  };
}

function keyStores(paths: ConnectorPaths): Pick<CommandContext, "apiKeys" | "deviceKeys"> {
  return {
    apiKeys: new OsKeychainSecretStore(secretServices.apiKeys),
    deviceKeys: new InstallationDeviceKeyStore(new OsKeychainSecretStore(secretServices.deviceKeys), paths.dataDirectory),
  };
}

/**
 * The server a command is about (F118): `--server`; else the only one in connector.toml; else, of
 * several, the one this PC paired with last, as signing in to another account makes it the active
 * one (`gh auth login`, Tailscale). Pairing records it (`writeActiveServer`); pairings from before
 * that record, as with connector 0.1.0, fall back to their pairing times. One rule for every command
 * and for the tray, which starts `run` without `--server` right after pairing.
 */
export function selectServer(context: Pick<CommandContext, "paths" | "configuration">, flags: CommonFlags): { origin: ServerOrigin; directory: string } {
  const serverOf = (url: string) => {
    const origin = parseServerOrigin(url);
    return { origin, directory: serverDataDirectory(context.paths.dataDirectory, origin) };
  };
  if (flags.server !== undefined) return serverOf(flags.server);
  const configured = context.configuration.servers.map((server) => serverOf(server.origin));
  const [only] = configured;
  if (only === undefined) throw new UsageError("No server: pass --server <url> or pair first.");
  if (configured.length === 1) return only;
  const paired = configured.filter((server) => readPairingRecord(server.directory) !== null);
  const active = readActiveServer(context.paths.dataDirectory);
  const recorded = configured.find((server) => server.origin === active);
  if (recorded !== undefined) return recorded;
  const latest = paired
    .map((server) => ({ server, pairedAt: Date.parse(readPairingRecord(server.directory)?.paired_at ?? "") }))
    .filter(({ pairedAt }) => !Number.isNaN(pairedAt))
    .sort((first, second) => second.pairedAt - first.pairedAt)[0];
  if (latest === undefined) throw new UsageError("Several servers are configured and this PC is paired with none of them: pair first, or pass --server <url>.");
  return latest.server;
}

/**
 * A GTA sidecar for one command, stopped when it is done (ADR-0020). `keys set` passes the
 * routes of the key it checks and that key, before it is stored.
 */
export async function withCommandGta<T>(
  context: CommandContext,
  use: (gta: GtaSidecar) => Promise<T>,
  routes: { readonly configuration: ConnectorConfiguration; readonly apiKeys: ApiKeyResolver } = {
    configuration: context.configuration,
    apiKeys: new LocalFirstApiKeyResolver(context.apiKeys),
  },
): Promise<T> {
  // The command's own process gets its own uv owner; a pinned uv's folder appears whole or not at all.
  const downloads = new PinnedDownloads({ logger: context.logger.child({ component: "downloads" }) });
  const uv = await UvProgram.ofConnector(routes.configuration.tool_runtimes.python, context.paths.dataDirectory, downloads);
  const gta = createConnectorGta(routes.configuration, context.paths.dataDirectory, routes.apiKeys, context.logger, uv);
  try {
    return await use(gta);
  } finally {
    await gta.stop();
    await downloads.stop();
  }
}
