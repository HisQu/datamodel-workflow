import { describe, expect, it } from "vitest";

import { addToUserPath, removeFromUserPath, type RegistryCall } from "../../src/packaged/userPath.js";

const installed = "C:\\Users\\Fictional\\AppData\\Local\\DMW Connector";

/** reg.exe for HKCU\Environment, holding one Path value (or none), as it prints and stores it. Fictional paths only. */
function registryWith(initial: { value: string; type: string } | null) {
  let stored = initial;
  const writes: string[][] = [];
  const call: RegistryCall = (args) => {
    if (args[0] === "query") {
      return stored === null
        ? { status: 1, stdout: "" }
        : { status: 0, stdout: `\r\nHKEY_CURRENT_USER\\Environment\r\n    Path    ${stored.type}    ${stored.value}\r\n\r\n` };
    }
    writes.push([...args]);
    stored = { type: args[args.indexOf("/t") + 1] ?? "", value: args[args.indexOf("/d") + 1] ?? "" };
    return { status: 0, stdout: "" };
  };
  return { call, writes, stored: () => stored };
}

describe("the installed connector on the user's PATH, for the console backup (F118)", () => {
  it("adds its folder once, keeping the other entries, their %VARIABLES% and the value's type", () => {
    const registry = registryWith({ value: "%USERPROFILE%\\.local\\bin;C:\\Fictional\\Tools;", type: "REG_EXPAND_SZ" });
    expect(addToUserPath(installed, registry.call)).toBe(true);
    expect(registry.stored()).toEqual({ value: `%USERPROFILE%\\.local\\bin;C:\\Fictional\\Tools;${installed}`, type: "REG_EXPAND_SZ" });
    expect(addToUserPath(`${installed}\\`, registry.call)).toBe(false);
    expect(registry.writes).toHaveLength(1);
  });

  it("starts the value when the user has no PATH of their own", () => {
    const registry = registryWith(null);
    expect(addToUserPath(installed, registry.call)).toBe(true);
    expect(registry.stored()).toEqual({ value: installed, type: "REG_EXPAND_SZ" });
  });

  it("removes only its own folder when uninstalled, and writes nothing when it isn't there", () => {
    const registry = registryWith({ value: `C:\\Fictional\\Tools;${installed.toLowerCase()}\\;D:\\Other`, type: "REG_SZ" });
    expect(removeFromUserPath(installed, registry.call)).toBe(true);
    expect(registry.stored()).toEqual({ value: "C:\\Fictional\\Tools;D:\\Other", type: "REG_SZ" });
    expect(removeFromUserPath(installed, registry.call)).toBe(false);
    expect(registry.writes).toHaveLength(1);
  });
});
