import path from "node:path";

import { temporaryDirectory } from "./fixtures.js";

/**
 * A fictional person's folders in a disposable root, named through the environment the connector's paths
 * read (`config/paths.ts`), so a test uses a platform's real layout and never this PC's own folders.
 */
export function fictionalUser(prefix: string): { readonly home: string; readonly environment: NodeJS.ProcessEnv } {
  const home = path.join(temporaryDirectory(prefix), "home");
  return {
    home,
    environment: {
      USERPROFILE: home,
      HOME: home,
      APPDATA: path.join(home, "AppData", "Roaming"),
      LOCALAPPDATA: path.join(home, "AppData", "Local"),
      XDG_CONFIG_HOME: path.join(home, ".config"),
      XDG_DATA_HOME: path.join(home, ".local", "share"),
    },
  };
}
