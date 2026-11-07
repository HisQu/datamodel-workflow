import path from "node:path";

import { describe, expect, it } from "vitest";

import { connectorLayout, dataDirectoryVariable, defaultConnectorPaths } from "../../src/config/paths.js";

/** Fictional roots, as the environment names them; nothing here is a real folder. */
const home = path.resolve("fictional-home");
const windows = { USERPROFILE: home, APPDATA: path.join(home, "Roaming"), LOCALAPPDATA: path.join(home, "Local") };
const unix = { HOME: home, XDG_CONFIG_HOME: path.join(home, "config"), XDG_DATA_HOME: path.join(home, "data") };

describe("where the connector keeps its files (CN-3)", () => {
  // Spec: C1-I2 (Johannes, 5 Nov 11:06), built provisionally: on Windows the configuration sits beside
  // the data folder it always had, so one folder holds the connector's files; the data folder, which
  // names the installation's device keys, does not move.
  it("puts connector.toml beside the unchanged data folder on Windows, and names the old Roaming place", () => {
    const local = path.join(home, "Local", "DMW", "connector");
    expect(defaultConnectorPaths(windows, "win32")).toEqual({ configurationFile: path.join(local, "connector.toml"), dataDirectory: local });
    expect(connectorLayout(windows, "win32").legacyConfigurationFile).toBe(path.join(home, "Roaming", "DMW", "connector", "connector.toml"));
  });

  // Spec: the brief's "macOS and XDG unchanged".
  it("keeps the macOS and XDG places, with nothing to move", () => {
    const support = path.join(home, "Library", "Application Support", "DMW", "connector");
    expect(connectorLayout(unix, "darwin")).toMatchObject({
      configurationFile: path.join(support, "connector.toml"),
      dataDirectory: path.join(support, "data"),
      legacyConfigurationFile: null,
    });
    expect(connectorLayout(unix, "linux")).toMatchObject({
      configurationFile: path.join(home, "config", "dmw", "connector", "connector.toml"),
      dataDirectory: path.join(home, "data", "dmw", "connector"),
      legacyConfigurationFile: null,
    });
  });

  // Spec: the brief's "explicit test and custom paths respected": the override names a data folder only.
  it("moves only the data folder for the data override, on every platform", () => {
    const second = path.resolve("fictional-second-installation");
    for (const [environment, platform] of [[windows, "win32"], [unix, "darwin"], [unix, "linux"]] as const) {
      const overridden = defaultConnectorPaths({ ...environment, [dataDirectoryVariable]: second }, platform);
      expect(overridden).toEqual({ configurationFile: connectorLayout(environment, platform).configurationFile, dataDirectory: second });
    }
  });
});
