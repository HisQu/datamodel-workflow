import { describe, expect, it, vi } from "vitest";

import { environmentValue } from "../../src/childProcess/environment.js";
import { takeInSystemPath } from "../../src/childProcess/systemPath.js";

/**
 * "Check again" after an install made while the connector ran (4 Nov): npm, WinGet and Node's
 * installer write the PATH to the registry, which a program started before keeps without.
 * Windows gives a program it starts the machine's PATH, then the user's; the connector takes in
 * the folders of those it lacks, as a connector started anew would have them.
 */
describe("the connector's PATH, taken in again from Windows on Check again", () => {
  it("adds the folders Windows gives a new program, the machine's then the user's, and removes or reorders none", async () => {
    const environment: NodeJS.ProcessEnv = { Path: "C:\\Windows\\system32;C:\\Old\\", USERPROFILE: "C:\\Users\\Fictional" };
    const added = await takeInSystemPath(environment, "win32", () => Promise.resolve({
      machine: "C:\\Windows\\System32;C:\\Program Files\\nodejs\\",
      // The user's, as the registry keeps it: variables unexpanded, an empty entry, one that names no folder.
      user: "%USERPROFILE%\\AppData\\Local\\Microsoft\\WinGet\\Links;c:\\old;;%NOT_SET%\\bin",
    }));
    expect(added).toEqual(["C:\\Program Files\\nodejs\\", "C:\\Users\\Fictional\\AppData\\Local\\Microsoft\\WinGet\\Links"]);
    expect(environmentValue(environment, "PATH")).toBe("C:\\Windows\\system32;C:\\Old\\;C:\\Program Files\\nodejs\\;C:\\Users\\Fictional\\AppData\\Local\\Microsoft\\WinGet\\Links");
    // Asked again with nothing new: the same PATH.
    expect(await takeInSystemPath(environment, "win32", () => Promise.resolve({ machine: "C:\\Program Files\\nodejs", user: null }))).toEqual([]);
  });

  it("changes nothing on macOS and Linux, nor when Windows can't be asked", async () => {
    const environment: NodeJS.ProcessEnv = { PATH: "/usr/bin" };
    const read = vi.fn(() => Promise.resolve({ machine: "/opt/new", user: null }));
    expect(await takeInSystemPath(environment, "darwin", read)).toEqual([]);
    expect(read).not.toHaveBeenCalled();
    const windows: NodeJS.ProcessEnv = { Path: "C:\\Windows" };
    expect(await takeInSystemPath(windows, "win32", () => Promise.reject(new Error("no registry")))).toEqual([]);
    expect(windows).toEqual({ Path: "C:\\Windows" });
  });
});
