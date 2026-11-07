import fs from "node:fs";

import { writeFileAtomically } from "../storage/atomicJsonFile.js";
import { isSameOrInside, isSamePath, linkedFolderAbove, removeEmptyFolder } from "../storage/folderRemoval.js";
import { withConfigurationLock } from "./configurationWriter.js";
import { ConfigurationError, parseConfiguration } from "./loadConfiguration.js";
import type { ConnectorLayout } from "./paths.js";

/** What moving an older connector's configuration did: nothing to move, moved, or an identical copy removed. */
export type LegacyConfigurationMove = "none" | "moved" | "duplicate_removed";

/**
 * Moves the `connector.toml` an older connector kept in the layout's legacy place (Windows' Roaming folder)
 * to the configuration file in use, beside the data (C1-I2, built provisionally). Only the default file
 * moves: `--config` names a file that stays where it is. It moves only into an absent destination, byte for
 * byte, once it loads, and the old file goes only after the new one reads back the same; an identical copy
 * in both places is removed. Two different files, or an old one that does not load, change neither and
 * stop with what to do: no file wins by its age. Commands starting at once take turns on one lock.
 */
export function moveLegacyConfiguration(layout: ConnectorLayout, configurationFile: string): LegacyConfigurationMove {
  const legacyFile = layout.legacyConfigurationFile;
  if (legacyFile === null || !isSamePath(configurationFile, layout.configurationFile) || !fs.existsSync(legacyFile)) return "none";
  // A file reached through a link at DMW's own folder is not DMW's to move out of.
  const linked = linkedFolderAbove(legacyFile, layout.ownParentFolders);
  if (linked !== null) {
    throw new ConfigurationError(legacyFile, [`${linked} is a link, so DMW doesn't move the configuration out of it; move this file to ${configurationFile} by hand`]);
  }
  const moved = withConfigurationLock(configurationFile, () => moveHeld(legacyFile, configurationFile));
  // The old folder and DMW's above it, once nothing else is kept there.
  if (moved !== "none") for (const folder of layout.ownParentFolders.filter((parent) => isSameOrInside(legacyFile, parent))) removeEmptyFolder(folder, { ownFolders: layout.ownParentFolders });
  return moved;
}

function moveHeld(legacyFile: string, configurationFile: string): LegacyConfigurationMove {
  // Read again under the lock: another start may have moved it meanwhile.
  const legacy = regularFileBytes(legacyFile);
  if (legacy === null) return "none";
  // Reports a file that would not load under its own name, and leaves both where they are.
  parseConfiguration(legacy.toString("utf8"), legacyFile);
  const current = regularFileBytes(configurationFile);
  if (current !== null) {
    if (!current.equals(legacy)) {
      throw new ConfigurationError(configurationFile, [
        `${legacyFile}, where an older DMW Connector kept its configuration, says something else than this file. ` +
          "DMW won't pick one by its age: keep the one you want here, delete the other, and start the connector again",
      ]);
    }
    removeLegacy(legacyFile, configurationFile);
    return "duplicate_removed";
  }
  writeFileAtomically(configurationFile, legacy);
  if (!(regularFileBytes(configurationFile)?.equals(legacy) ?? false)) {
    throw new ConfigurationError(configurationFile, [`the configuration moved from ${legacyFile} did not read back the same; ${legacyFile} is kept`]);
  }
  removeLegacy(legacyFile, configurationFile);
  return "moved";
}

/**
 * Deletes the old file once the configuration is in place. One that stays would later differ from the
 * configuration in use and stop the connector, so a failure says so now; both files then hold the same.
 */
function removeLegacy(legacyFile: string, configurationFile: string): void {
  try {
    fs.rmSync(legacyFile);
  } catch (error) {
    const code = (error as NodeJS.ErrnoException).code ?? "unknown";
    throw new ConfigurationError(configurationFile, [`the configuration is here now, but ${legacyFile} could not be deleted (${code}); delete it by hand, or start again once nothing holds it`]);
  }
}

/** The file's bytes, or `null` when there is none; anything but a plain file is left to the person. */
function regularFileBytes(file: string): Buffer | null {
  let stats: fs.Stats;
  try {
    stats = fs.lstatSync(file);
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") return null;
    throw error;
  }
  if (!stats.isFile()) throw new ConfigurationError(file, ["is not a plain file, so DMW does not move it; move or remove it by hand"]);
  return fs.readFileSync(file);
}
