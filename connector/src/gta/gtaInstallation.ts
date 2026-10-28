import path from "node:path";

import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import type { Logger } from "../logging/logger.js";
import { pythonEnvironmentsOf, type UvCommand } from "../tools/python/pythonEnvironments.js";

/** The pinned GTA, installed and ready to start. */
export interface GtaInstallation {
  readonly interpreter: string;
  /** `sha256:` of the environment's lock file, GTA's commit and every dependency's hash. */
  readonly environmentDigest: string;
}

export type GtaInstaller = (signal: AbortSignal) => Promise<GtaInstallation>;

/** Where GTA's environments are kept, beside the tools' own. */
export function gtaEnvironmentsDirectory(dataDirectory: string): string {
  return path.join(dataDirectory, "gta-environments");
}

/** GTA's capability cache (`--cache-dir`), kept across restarts. */
export function gtaCacheDirectory(dataDirectory: string): string {
  return path.join(dataDirectory, "gta-cache");
}

/**
 * Installs the pinned GTA (`[gta] requirement`) into a locked, cached environment with the
 * Python tool runtime's environment manager and uv settings (ADR-0020): the same installer,
 * so a changed pin gets a new environment and an unchanged one is installed once. `uv` is
 * the connector's one (`UvProgram`), fetched when GTA first needs it on a PC without one.
 */
export function gtaInstaller(configuration: ConnectorConfiguration, dataDirectory: string, logger: Logger, uv: UvCommand): GtaInstaller {
  const environments = pythonEnvironmentsOf(
    configuration.tool_runtimes.python,
    gtaEnvironmentsDirectory(dataDirectory),
    logger.child({ component: "gta_environment" }),
    "connector",
    { uv, findLinks: [] },
  );
  const { gta } = configuration;
  return async (signal) => {
    const environment = await environments.ensure(
      { requiresPython: gta.requires_python, dependencies: [gta.requirement], excludeNewer: gta.exclude_newer, hashCheck: "verify" },
      signal,
    );
    return { interpreter: environment.interpreter, environmentDigest: environment.environmentDigest };
  };
}
