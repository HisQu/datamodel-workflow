import path from "node:path";

import { loadConfiguration, type ConnectorConfiguration } from "../config/loadConfiguration.js";
import { createConnectorGta } from "../gta/connectorGta.js";
import type { GtaSidecar } from "../gta/gtaSidecar.js";
import { defaultConnectorPaths, serverDataDirectory, type ConnectorPaths } from "../config/paths.js";
import { parseServerOrigin, type ServerOrigin } from "../config/serverOrigin.js";
import { InstallationDeviceKeyStore } from "../identity/installationDeviceKeyStore.js";
import { RotatingFileSink, StructuredLogger, type Logger } from "../logging/logger.js";
import { PinnedDownloads } from "../packaged/pinnedDownloads.js";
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

export class UsageError extends Error {}

export function createCommandContext(flags: CommonFlags): CommandContext {
  const defaults = defaultConnectorPaths();
  const paths: ConnectorPaths = {
    configurationFile: flags.config === undefined ? defaults.configurationFile : path.resolve(flags.config),
    dataDirectory: defaults.dataDirectory,
  };
  const configuration = loadConfiguration(paths.configurationFile);
  const logger = new StructuredLogger(
    new RotatingFileSink(
      path.join(paths.dataDirectory, "logs", "connector.jsonl"),
      configuration.logging.maximum_file_bytes,
      configuration.logging.files_kept,
    ),
  );
  return {
    paths,
    configuration,
    apiKeys: new OsKeychainSecretStore(secretServices.apiKeys),
    deviceKeys: new InstallationDeviceKeyStore(new OsKeychainSecretStore(secretServices.deviceKeys), paths.dataDirectory),
    logger,
  };
}

/** The server a command is about: `--server`, or the only one in connector.toml. */
export function selectServer(context: CommandContext, flags: CommonFlags): { origin: ServerOrigin; directory: string } {
  const candidates = flags.server !== undefined ? [flags.server] : context.configuration.servers.map((server) => server.origin);
  if (candidates.length !== 1 || candidates[0] === undefined) {
    throw new UsageError(
      candidates.length === 0
        ? "No server: pass --server <url> or pair first."
        : "Several servers are configured: pass --server <url>.",
    );
  }
  const origin = parseServerOrigin(candidates[0]);
  return { origin, directory: serverDataDirectory(context.paths.dataDirectory, origin) };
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
