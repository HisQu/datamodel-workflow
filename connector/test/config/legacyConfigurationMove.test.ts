import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { configurationLockFile } from "../../src/config/configurationWriter.js";
import { moveLegacyConfiguration } from "../../src/config/legacyConfigurationMove.js";
import { ConfigurationError, loadConfiguration } from "../../src/config/loadConfiguration.js";
import { connectorLayout, defaultConnectorPaths } from "../../src/config/paths.js";
import { InstallationDeviceKeyStore } from "../../src/identity/installationDeviceKeyStore.js";
import { fictionalUser } from "../support/fictionalUser.js";
import { holdLock } from "../support/heldLock.js";
import { InMemorySecretStore } from "../support/inMemorySecretStore.js";

const origin = "https://dmw.example.invalid";

/** A connector.toml an older connector wrote in Roaming: a server, a user-profile agent and the owner's comment. */
const olderConfiguration = `# the PC owner's note\n[[servers]]\norigin = "${origin}"\n\n[agents.claude-code]\nprofile = "user"\n`;

/** A fictional Windows user whose older connector kept its configuration in Roaming. */
function olderWindowsInstallation(legacyText: string | null = olderConfiguration) {
  const { environment } = fictionalUser("legacy-move");
  const layout = connectorLayout(environment, "win32");
  const legacyFile = layout.legacyConfigurationFile ?? "";
  if (legacyText !== null) {
    fs.mkdirSync(path.dirname(legacyFile), { recursive: true });
    fs.writeFileSync(legacyFile, legacyText, "utf8");
  }
  return { environment, layout, legacyFile };
}

function writeFile(file: string, text: string): void {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, text, "utf8");
}

describe("moving an older connector's configuration beside the data (C1-I2, built provisionally)", () => {
  // Spec: C1-I2 and the brief: the exact legacy file moves when the destination is absent, is validated,
  // published, read back, then removed; the setup (`user` versus `dedicated`) and the owner's text survive.
  it("moves the Roaming connector.toml byte for byte, keeps the agent's setup, and leaves no Roaming folder", () => {
    const { layout, legacyFile } = olderWindowsInstallation();

    expect(moveLegacyConfiguration(layout, layout.configurationFile)).toBe("moved");

    expect(fs.readFileSync(layout.configurationFile, "utf8")).toBe(olderConfiguration);
    expect(loadConfiguration(layout.configurationFile).agents["claude-code"]?.profile).toBe("user");
    expect(fs.existsSync(legacyFile)).toBe(false);
    expect(fs.existsSync(path.dirname(path.dirname(legacyFile)))).toBe(false);
  });

  // Spec: the brief's "only when the destination is absent" and "never newest wins".
  it("changes neither file when both exist and differ, and says which two to choose from", () => {
    const { layout, legacyFile } = olderWindowsInstallation();
    const newer = `[[servers]]\norigin = "https://other.example.invalid"\n`;
    writeFile(layout.configurationFile, newer);
    // The older file is the newer one by its time: age decides nothing.
    fs.utimesSync(legacyFile, new Date(), new Date(Date.now() + 60_000));

    expect(() => moveLegacyConfiguration(layout, layout.configurationFile)).toThrow(ConfigurationError);
    expect(() => moveLegacyConfiguration(layout, layout.configurationFile)).toThrow(legacyFile);
    expect(fs.readFileSync(legacyFile, "utf8")).toBe(olderConfiguration);
    expect(fs.readFileSync(layout.configurationFile, "utf8")).toBe(newer);
  });

  // Spec: the brief's "same content in both is idempotent" (also a move that ended before its last step).
  it("removes the older copy when both hold the same bytes", () => {
    const { layout, legacyFile } = olderWindowsInstallation();
    writeFile(layout.configurationFile, olderConfiguration);

    expect(moveLegacyConfiguration(layout, layout.configurationFile)).toBe("duplicate_removed");
    expect(fs.existsSync(legacyFile)).toBe(false);
    expect(fs.readFileSync(layout.configurationFile, "utf8")).toBe(olderConfiguration);
  });

  // Spec: the brief's "malformed content gives a recoverable local error".
  it("moves nothing that would not load, and names the file to fix", () => {
    const broken = "[[servers]\norigin = ";
    const { layout, legacyFile } = olderWindowsInstallation(broken);

    expect(() => moveLegacyConfiguration(layout, layout.configurationFile)).toThrow(legacyFile);
    expect(fs.readFileSync(legacyFile, "utf8")).toBe(broken);
    expect(fs.existsSync(layout.configurationFile)).toBe(false);
  });

  // Spec: the same, when both places hold the same broken bytes (sol-loop round 1, S4).
  it("removes neither of two identical copies that would not load", () => {
    const broken = "[[servers]\norigin = ";
    const { layout, legacyFile } = olderWindowsInstallation(broken);
    writeFile(layout.configurationFile, broken);

    expect(() => moveLegacyConfiguration(layout, layout.configurationFile)).toThrow(legacyFile);
    expect(fs.readFileSync(legacyFile, "utf8")).toBe(broken);
    expect(fs.readFileSync(layout.configurationFile, "utf8")).toBe(broken);
  });

  // Spec: the design note's I-3 and sol-loop round 1, S1: DMW's own folder that is a link isn't DMW's to move
  // a file out of; the file in the link's target stays.
  it("moves nothing out of a Roaming connector folder that is a link", () => {
    const { environment, layout } = olderWindowsInstallation(null);
    const legacyFolder = path.dirname(layout.legacyConfigurationFile ?? "");
    const elsewhere = path.join(environment["USERPROFILE"] ?? "", "Documents", "configs");
    writeFile(path.join(elsewhere, "connector.toml"), olderConfiguration);
    fs.mkdirSync(path.dirname(legacyFolder), { recursive: true });
    fs.symlinkSync(elsewhere, legacyFolder, "junction");

    expect(() => moveLegacyConfiguration(layout, layout.configurationFile)).toThrow(ConfigurationError);
    expect(fs.readFileSync(path.join(elsewhere, "connector.toml"), "utf8")).toBe(olderConfiguration);
    expect(fs.existsSync(layout.configurationFile)).toBe(false);
  });

  // Spec: the brief's "explicit test and custom paths respected".
  it("leaves the Roaming file alone for a configuration named with --config", () => {
    const { layout, legacyFile } = olderWindowsInstallation();
    const named = path.join(path.dirname(path.dirname(legacyFile)), "elsewhere", "connector.toml");

    expect(moveLegacyConfiguration(layout, named)).toBe("none");
    expect(fs.readFileSync(legacyFile, "utf8")).toBe(olderConfiguration);
    expect(fs.existsSync(named)).toBe(false);
  });

  // Spec: the brief's "concurrent starts serialise": a start that waits for another's move finds it done. The
  // lock is the one every change of the file holds (C1-P9, agreed 7 Nov).
  it("waits for a move another start holds, then finds nothing left to move", async () => {
    const { layout, legacyFile } = olderWindowsInstallation();
    fs.mkdirSync(layout.dataDirectory, { recursive: true });
    const other = await holdLock(configurationLockFile(layout.configurationFile), {
      afterMilliseconds: 300,
      script: `fs.copyFileSync(${JSON.stringify(legacyFile)}, ${JSON.stringify(layout.configurationFile)}); fs.rmSync(${JSON.stringify(legacyFile)})`,
    });

    expect(moveLegacyConfiguration(layout, layout.configurationFile)).toBe("none");
    await other.ended;
    expect(fs.readFileSync(layout.configurationFile, "utf8")).toBe(olderConfiguration);
  });

  // Spec: the brief's "Device public identity is unchanged": the data folder that names the device keys stays.
  it("keeps this PC's device key readable after the move", () => {
    const { environment, layout } = olderWindowsInstallation();
    const keychain = new InMemorySecretStore();
    new InstallationDeviceKeyStore(keychain, layout.dataDirectory).write(origin, "fictional device key");

    moveLegacyConfiguration(layout, layout.configurationFile);

    const afterwards = new InstallationDeviceKeyStore(keychain, defaultConnectorPaths(environment, "win32").dataDirectory);
    expect(afterwards.read(origin)).toBe("fictional device key");
  });
});
