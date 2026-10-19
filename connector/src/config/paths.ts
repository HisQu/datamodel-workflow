import os from "node:os";
import path from "node:path";

/** Where the connector keeps its configuration and its data (connector.md CN-3). */
export interface ConnectorPaths {
  readonly configurationFile: string;
  readonly dataDirectory: string;
}

/** Overrides the data folder, for a second installation or for trying the connector out. */
export const dataDirectoryVariable = "DMW_CONNECTOR_DATA_DIRECTORY";

export function defaultConnectorPaths(environment: NodeJS.ProcessEnv = process.env): ConnectorPaths {
  const paths = platformConnectorPaths(environment);
  const override = environment[dataDirectoryVariable];
  return override === undefined || override === "" ? paths : { ...paths, dataDirectory: path.resolve(override) };
}

function platformConnectorPaths(environment: NodeJS.ProcessEnv): ConnectorPaths {
  const home = os.homedir();
  switch (process.platform) {
    case "win32": {
      const roaming = environment["APPDATA"] ?? path.join(home, "AppData", "Roaming");
      const local = environment["LOCALAPPDATA"] ?? path.join(home, "AppData", "Local");
      return {
        configurationFile: path.join(roaming, "DMW", "connector", "connector.toml"),
        dataDirectory: path.join(local, "DMW", "connector"),
      };
    }
    case "darwin": {
      const support = path.join(home, "Library", "Application Support", "DMW", "connector");
      return { configurationFile: path.join(support, "connector.toml"), dataDirectory: path.join(support, "data") };
    }
    default: {
      const configHome = environment["XDG_CONFIG_HOME"] ?? path.join(home, ".config");
      const dataHome = environment["XDG_DATA_HOME"] ?? path.join(home, ".local", "share");
      return {
        configurationFile: path.join(configHome, "dmw", "connector", "connector.toml"),
        dataDirectory: path.join(dataHome, "dmw", "connector"),
      };
    }
  }
}

/** Per-server state lives in a folder named after the origin's host and port. */
export function serverDataDirectory(dataDirectory: string, serverOrigin: string): string {
  const url = new URL(serverOrigin);
  const folderName = `${url.protocol.replace(":", "")}_${url.hostname}_${url.port || "default"}`;
  return path.join(dataDirectory, "servers", folderName.replace(/[^A-Za-z0-9_.-]/g, "_"));
}
