import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import type { Logger } from "../logging/logger.js";
import { connectorVersion } from "../config/connectorVersion.js";
import type { ApiKeyResolver } from "../secrets/apiKeyResolver.js";
import type { UvCommand } from "../tools/python/pythonEnvironments.js";
import { gtaCacheDirectory, gtaInstaller } from "./gtaInstallation.js";
import { gtaRouteConfigs } from "./gtaRoutes.js";
import type { GtaInstaller } from "./gtaInstallation.js";
import { GtaSidecar } from "./gtaSidecar.js";

/**
 * The connector's GTA sidecar: the pinned GTA from `[gta]`, installed with the connector's
 * `uv`, its cache under the data folder, and the configured API routes with their keys from
 * `apiKeys`.
 */
export function createConnectorGta(
  configuration: ConnectorConfiguration,
  dataDirectory: string,
  apiKeys: ApiKeyResolver,
  logger: Logger,
  uv: UvCommand,
  /** Shared by every GTA of one connector, so two never install into the same folder at once. */
  install: GtaInstaller = gtaInstaller(configuration, dataDirectory, logger.child({ component: "gta" }), uv),
): GtaSidecar {
  const gtaLogger = logger.child({ component: "gta" });
  return new GtaSidecar({
    gta: configuration.gta,
    cacheDirectory: gtaCacheDirectory(dataDirectory),
    install,
    routes: () => gtaRouteConfigs(configuration, apiKeys),
    connectorVersion,
    logger: gtaLogger,
  });
}
