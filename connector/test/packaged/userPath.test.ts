import { describe, expect, it } from "vitest";

import { addToUserPath, removeFromUserPath, type UserPath, type UserPathStore } from "../../src/packaged/userPath.js";

const installed = "C:\\Users\\Fictional\\AppData\\Local\\DMW Connector";

/** The user's PATH as the registry keeps it (or none), counting writes. Fictional paths only. */
function storeWith(initial: UserPath | null) {
  let stored = initial;
  const writes: UserPath[] = [];
  const store: UserPathStore = {
    read: () => stored,
    write: (userPath) => { writes.push(userPath); stored = userPath; },
  };
  return { store, writes, stored: () => stored };
}

describe("the installed connector on the user's PATH, for the console backup (F118)", () => {
  it("adds its folder once, keeping the other entries, their %VARIABLES%, their characters and the value's type", () => {
    const path = storeWith({ value: "%USERPROFILE%\\.local\\bin;C:\\Fictional\\Müller Werkzeuge;D:\\工具;", type: "ExpandString" });
    expect(addToUserPath(installed, path.store)).toBe(true);
    expect(path.stored()).toEqual({ value: `%USERPROFILE%\\.local\\bin;C:\\Fictional\\Müller Werkzeuge;D:\\工具;${installed}`, type: "ExpandString" });
    expect(addToUserPath(`${installed}\\`, path.store)).toBe(false);
    expect(path.writes).toHaveLength(1);
    // starts the value when the user has no PATH of their own.
    {
      const path = storeWith(null);
      expect(addToUserPath(installed, path.store)).toBe(true);
      expect(path.stored()).toEqual({ value: installed, type: "ExpandString" });
    }
  });

  it("removes only its own folder when uninstalled, and writes nothing when it isn't there", () => {
    const path = storeWith({ value: `C:\\Fictional\\Tools;${installed.toLowerCase()}\\;D:\\Ähnlich`, type: "String" });
    expect(removeFromUserPath(installed, path.store)).toBe(true);
    expect(path.stored()).toEqual({ value: "C:\\Fictional\\Tools;D:\\Ähnlich", type: "String" });
    expect(removeFromUserPath(installed, path.store)).toBe(false);
    expect(removeFromUserPath(installed, storeWith(null).store)).toBe(false);
    expect(path.writes).toHaveLength(1);
  });
});
