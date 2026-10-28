import path from "node:path";
import { fileURLToPath } from "node:url";

import { parseConfiguration } from "../../src/config/loadConfiguration.js";
import type { GtaRouteConfig } from "../../src/gta/gtaContract.js";
import { gtaInstaller, type GtaInstallation } from "../../src/gta/gtaInstallation.js";
import { GtaSidecar } from "../../src/gta/gtaSidecar.js";
import { silentLogger } from "../../src/logging/logger.js";
import { systemUv, temporaryDirectory } from "./fixtures.js";

export { uvIsInstalled } from "./fixtures.js";

/**
 * The pinned GTA from the configuration defaults, installed once for every test run into a
 * cache under `node_modules`, by the connector's own installer (`gtaGlobalSetup.ts` does it
 * before the tests start, so test files never install it concurrently).
 */
export const gtaTestDataDirectory = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../node_modules/.cache/dmw-gta-test");

export const defaultConfiguration = parseConfiguration("", "defaults.toml");

export async function installTestGta(): Promise<GtaInstallation> {
  return gtaInstaller(defaultConfiguration, gtaTestDataDirectory, silentLogger, await systemUv())(new AbortController().signal);
}

/** A real `gta serve --stdio` of the pinned GTA, with its own capability cache. */
export function testGtaSidecar(routes: () => Promise<GtaRouteConfig[]>): GtaSidecar {
  return new GtaSidecar({
    gta: { ...defaultConfiguration.gta, restart_initial_delay_milliseconds: 50, restart_maximum_delay_milliseconds: 200 },
    cacheDirectory: temporaryDirectory("gta-cache"),
    install: () => installTestGta(),
    routes,
    connectorVersion: "0.0.0-test",
    logger: silentLogger,
  });
}
