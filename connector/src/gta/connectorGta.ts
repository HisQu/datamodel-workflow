import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import type { Logger } from "../logging/logger.js";
import { connectorVersion } from "../runtime/connectorVersion.js";
import type { ApiKeyResolver } from "../secrets/apiKeyResolver.js";
import { gtaCacheDirectory, gtaInstaller } from "./gtaInstallation.js";
import { gtaRouteConfigs } from "./gtaRoutes.js";
import { GtaSidecar } from "./gtaSidecar.js";

/**
 * The connector's GTA sidecar: the pinned GTA from `[gta]`, its cache under the data folder,
 * and the configured API routes with their keys from `apiKeys`.
 */
export function createConnectorGta(configuration: ConnectorConfiguration, dataDirectory: string, apiKeys: ApiKeyResolver, logger: Logger): GtaSidecar {
  const gtaLogger = logger.child({ component: "gta" });
  return new GtaSidecar({
    gta: configuration.gta,
    cacheDirectory: gtaCacheDirectory(dataDirectory),
    install: gtaInstaller(configuration, dataDirectory, gtaLogger),
    routes: () => gtaRouteConfigs(configuration, apiKeys),
    connectorVersion,
    logger: gtaLogger,
  });
}
