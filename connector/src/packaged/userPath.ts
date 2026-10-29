import { execFileSync } from "node:child_process";
import path from "node:path";

/**
 * The installed connector's folder on the user's `PATH`, so the console backup `dmw-connector …`
 * is found in any new console (F118), as command-line tools' installers do. The Windows installer
 * adds it after installing and removes it before uninstalling (`__user-path`, the NSIS hooks in
 * `packaging/tray/src-tauri/windows/hooks.nsh`), and broadcasts the change itself.
 *
 * The value is read and written whole, through .NET's registry API: it can be longer than an
 * installer's strings, its type stays (`REG_EXPAND_SZ` keeps other entries' `%VARIABLES%`), nothing
 * in it is expanded, and it crosses the process boundary only as base64 of its UTF-16 text, so no
 * console code page can change a character of it.
 */
export interface UserPath {
  readonly value: string;
  readonly type: "String" | "ExpandString";
}

/** Where the user's `PATH` is kept: the registry, or a stand-in in tests. */
export interface UserPathStore {
  /** `null` when the user has no `PATH` of their own. */
  read(): UserPath | null;
  write(userPath: UserPath): void;
}

/** Adds `folder` to the user's `PATH` unless it is there; whether the value changed. */
export function addToUserPath(folder: string, store: UserPathStore = registryUserPath): boolean {
  const current = store.read() ?? { value: "", type: "ExpandString" };
  if (current.value.split(";").some((entry) => sameFolder(entry, folder))) return false;
  const kept = current.value.replace(/;+$/, "");
  store.write({ ...current, value: kept === "" ? folder : `${kept};${folder}` });
  return true;
}

/** Removes every entry naming `folder` from the user's `PATH`; whether the value changed. */
export function removeFromUserPath(folder: string, store: UserPathStore = registryUserPath): boolean {
  const current = store.read();
  if (current === null) return false;
  const entries = current.value.split(";");
  const kept = entries.filter((entry) => !sameFolder(entry, folder));
  if (kept.length === entries.length) return false;
  store.write({ ...current, value: kept.join(";") });
  return true;
}

/** `__user-path add|remove <folder>`, run by the installer; an exit code. */
export function runUserPathCommand(args: readonly string[], store: UserPathStore = registryUserPath): number {
  const [action, folder] = args;
  if (process.platform !== "win32" || folder === undefined || !path.win32.isAbsolute(folder)) return 2;
  if (action === "add") addToUserPath(folder, store);
  else if (action === "remove") removeFromUserPath(folder, store);
  else return 2;
  return 0;
}

function sameFolder(entry: string, folder: string): boolean {
  const normal = (text: string) => text.trim().replace(/[\\/]+$/, "").toLowerCase();
  return entry.trim() !== "" && normal(entry) === normal(folder);
}

const utf16Base64 = (text: string): string => Buffer.from(text, "utf16le").toString("base64");

/** Runs a PowerShell script given as `-EncodedCommand`; its output is ASCII by construction. */
function powershell(script: string): string {
  return execFileSync("powershell.exe", ["-NoProfile", "-NonInteractive", "-EncodedCommand", utf16Base64(script)], {
    encoding: "ascii",
    windowsHide: true,
    stdio: ["ignore", "pipe", "ignore"],
  }).trim();
}

const environmentKey = "[Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Environment'";

/** The user's `PATH` in HKCU\Environment. */
export const registryUserPath: UserPathStore = {
  read() {
    const answer = powershell(
      `$k = ${environmentKey}); $v = $k.GetValue('Path', $null, [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames); ` +
        "if ($null -eq $v) { 'none' } else { $k.GetValueKind('Path').ToString() + ' ' + [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes([string]$v)) }",
    );
    if (answer === "none") return null;
    const [type, encoded] = answer.split(" ");
    if ((type !== "String" && type !== "ExpandString") || encoded === undefined) {
      throw new Error(`The user's Path is a ${type ?? "missing"} value, not text; it was left as it is.`);
    }
    return { type, value: Buffer.from(encoded, "base64").toString("utf16le") };
  },
  write({ value, type }) {
    // Both values are base64 or one of two fixed words: nothing in the script comes from the PATH as text.
    powershell(
      `$k = ${environmentKey}, $true); ` +
        `$k.SetValue('Path', [Text.Encoding]::Unicode.GetString([Convert]::FromBase64String('${utf16Base64(value)}')), [Microsoft.Win32.RegistryValueKind]::${type})`,
    );
  },
};
