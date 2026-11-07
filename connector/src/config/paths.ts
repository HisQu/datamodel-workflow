import fs from "node:fs";
import os from "node:os";
import path from "node:path";

/** Where the connector keeps its configuration and its data (connector.md CN-3). */
export interface ConnectorPaths {
  readonly configurationFile: string;
  readonly dataDirectory: string;
}

/**
 * The platform's layout of the connector's files, before `--config` and the data folder's override: where
 * an older connector kept its configuration, and what `forget` may and may not remove (connector.md CN-3).
 */
export interface ConnectorLayout extends ConnectorPaths {
  /**
   * `connector.toml` where connectors before 7 Nov kept it on Windows, `%APPDATA%\DMW\connector`; it moves
   * beside the data on start (C1-I2). `null` on other platforms.
   */
  readonly legacyConfigurationFile: string | null;
  /** DMW's own folders above those files, deepest first: `forget` removes each only when it is empty. */
  readonly ownParentFolders: readonly string[];
  /** Folders `forget` never removes, nor any folder that holds one: the person's own and DMW's shared ones. */
  readonly protectedFolders: readonly string[];
}

/** Overrides the data folder, for a second installation or for trying the connector out. */
export const dataDirectoryVariable = "DMW_CONNECTOR_DATA_DIRECTORY";

export function defaultConnectorPaths(environment: NodeJS.ProcessEnv = process.env, platform: NodeJS.Platform = process.platform): ConnectorPaths {
  const { configurationFile, dataDirectory } = connectorLayout(environment, platform);
  const override = environment[dataDirectoryVariable];
  return { configurationFile, dataDirectory: override === undefined || override === "" ? dataDirectory : path.resolve(override) };
}

export function connectorLayout(environment: NodeJS.ProcessEnv = process.env, platform: NodeJS.Platform = process.platform): ConnectorLayout {
  switch (platform) {
    case "win32": {
      const home = environment["USERPROFILE"] ?? os.homedir();
      const roaming = environment["APPDATA"] ?? path.join(home, "AppData", "Roaming");
      const local = environment["LOCALAPPDATA"] ?? path.join(home, "AppData", "Local");
      const dataDirectory = path.join(local, "DMW", "connector");
      const legacyFolder = path.join(roaming, "DMW", "connector");
      return {
        // Beside the data, so the connector's files are one folder to keep or to remove (C1-I2, built
        // provisionally). The data folder, which names this installation's device keys, stays where it was.
        configurationFile: path.join(dataDirectory, "connector.toml"),
        dataDirectory,
        legacyConfigurationFile: path.join(legacyFolder, "connector.toml"),
        ownParentFolders: [path.join(local, "DMW"), legacyFolder, path.join(roaming, "DMW")],
        protectedFolders: [home, roaming, local, path.join(local, "DMW"), path.join(roaming, "DMW")],
      };
    }
    case "darwin": {
      const home = environment["HOME"] ?? os.homedir();
      const applicationSupport = path.join(home, "Library", "Application Support");
      const support = path.join(applicationSupport, "DMW", "connector");
      return {
        configurationFile: path.join(support, "connector.toml"),
        dataDirectory: path.join(support, "data"),
        legacyConfigurationFile: null,
        ownParentFolders: [support, path.dirname(support)],
        protectedFolders: [home, applicationSupport, path.dirname(support)],
      };
    }
    default: {
      const home = environment["HOME"] ?? os.homedir();
      const configHome = environment["XDG_CONFIG_HOME"] ?? path.join(home, ".config");
      const dataHome = environment["XDG_DATA_HOME"] ?? path.join(home, ".local", "share");
      const configurationFolder = path.join(configHome, "dmw", "connector");
      return {
        configurationFile: path.join(configurationFolder, "connector.toml"),
        dataDirectory: path.join(dataHome, "dmw", "connector"),
        legacyConfigurationFile: null,
        ownParentFolders: [path.join(dataHome, "dmw"), configurationFolder, path.join(configHome, "dmw")],
        protectedFolders: [home, configHome, dataHome, path.join(configHome, "dmw"), path.join(dataHome, "dmw")],
      };
    }
  }
}

/** Per-server state lives in a folder named after the origin's host and port. */
export function serverDataDirectory(dataDirectory: string, serverOrigin: string): string {
  const url = new URL(serverOrigin);
  const folderName = `${url.protocol.replace(":", "")}_${url.hostname}_${url.port || "default"}`;
  return path.join(serversFolder(dataDirectory), folderName.replace(/[^A-Za-z0-9_.-]/g, "_"));
}

/**
 * Every server's folder the data folder holds, paired or not: `forget` finds them without `connector.toml`.
 * Real folders only, and none through a `servers` folder that is a link: those are not this data folder's.
 */
export function serverDataDirectories(dataDirectory: string): string[] {
  try {
    if (fs.lstatSync(serversFolder(dataDirectory)).isSymbolicLink()) return [];
    return fs.readdirSync(serversFolder(dataDirectory), { withFileTypes: true })
      .filter((entry) => entry.isDirectory())
      .map((entry) => path.join(serversFolder(dataDirectory), entry.name))
      .sort();
  } catch (error) {
    if (["ENOENT", "ENOTDIR"].includes((error as NodeJS.ErrnoException).code ?? "")) return [];
    throw error;
  }
}

function serversFolder(dataDirectory: string): string {
  return path.join(dataDirectory, "servers");
}
