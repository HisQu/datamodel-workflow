import { execFileSync } from "node:child_process";
import path from "node:path";

/**
 * The installed connector's folder on the user's `PATH`, so the console backup `dmw-connector …`
 * is found in any new console (F118), as command-line tools' installers do. The Windows installer
 * adds it after installing and removes it before uninstalling (`__user-path`, the NSIS hooks in
 * `packaging/tray/src-tauri/windows/hooks.nsh`), and broadcasts the change itself.
 *
 * The value is read and written whole through `reg.exe`, never through a shell: it can be longer
 * than an installer's strings, its type stays (`REG_EXPAND_SZ` keeps other entries' `%VARIABLES%`),
 * and nothing in it is expanded.
 */
export type RegistryCall = (args: readonly string[]) => { readonly status: number; readonly stdout: string };

const environmentKey = "HKCU\\Environment";

interface UserPath {
  readonly value: string;
  readonly type: "REG_SZ" | "REG_EXPAND_SZ";
}

/** Adds `folder` to the user's `PATH` unless it is there; whether the value changed. */
export function addToUserPath(folder: string, call: RegistryCall = callRegistry): boolean {
  const current = readUserPath(call);
  if (entriesOf(current.value).some((entry) => sameFolder(entry, folder))) return false;
  const kept = current.value.replace(/;+$/, "");
  writeUserPath({ ...current, value: kept === "" ? folder : `${kept};${folder}` }, call);
  return true;
}

/** Removes every entry naming `folder` from the user's `PATH`; whether the value changed. */
export function removeFromUserPath(folder: string, call: RegistryCall = callRegistry): boolean {
  const current = readUserPath(call);
  const entries = current.value.split(";");
  const kept = entries.filter((entry) => !sameFolder(entry, folder));
  if (kept.length === entries.length) return false;
  writeUserPath({ ...current, value: kept.join(";") }, call);
  return true;
}

/** `__user-path add|remove <folder>`, run by the installer; an exit code. */
export function runUserPathCommand(args: readonly string[], call: RegistryCall = callRegistry): number {
  const [action, folder] = args;
  if (process.platform !== "win32" || folder === undefined || !path.win32.isAbsolute(folder)) return 2;
  if (action === "add") addToUserPath(folder, call);
  else if (action === "remove") removeFromUserPath(folder, call);
  else return 2;
  return 0;
}

function readUserPath(call: RegistryCall): UserPath {
  const answer = call(["query", environmentKey, "/v", "Path"]);
  // No Path value yet: reg.exe exits with 1.
  if (answer.status !== 0) return { value: "", type: "REG_EXPAND_SZ" };
  const match = /^\s*Path\s+(REG_EXPAND_SZ|REG_SZ)\s+(.*?)\s*$/im.exec(answer.stdout);
  if (match === null) throw new Error("reg.exe answered with a Path value it did not name as text.");
  return { type: match[1] === "REG_SZ" ? "REG_SZ" : "REG_EXPAND_SZ", value: match[2] ?? "" };
}

function writeUserPath(userPath: UserPath, call: RegistryCall): void {
  const answer = call(["add", environmentKey, "/v", "Path", "/t", userPath.type, "/d", userPath.value, "/f"]);
  if (answer.status !== 0) throw new Error("reg.exe could not write the user's Path.");
}

function entriesOf(value: string): string[] {
  return value.split(";").filter((entry) => entry.trim() !== "");
}

function sameFolder(entry: string, folder: string): boolean {
  const normal = (text: string) => text.trim().replace(/[\\/]+$/, "").toLowerCase();
  return entry.trim() !== "" && normal(entry) === normal(folder);
}

function callRegistry(args: readonly string[]): { status: number; stdout: string } {
  try {
    return { status: 0, stdout: execFileSync("reg.exe", [...args], { encoding: "utf8", windowsHide: true, stdio: ["ignore", "pipe", "ignore"] }) };
  } catch (error) {
    const status = (error as { status?: unknown }).status;
    return { status: typeof status === "number" ? status : 1, stdout: "" };
  }
}
