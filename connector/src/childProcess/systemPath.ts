import path from "node:path";

import { boundedOutput } from "./boundedOutput.js";
import { environmentValue, setEnvironmentValue } from "./environment.js";

/** Windows' PATH for a program started now, as the registry keeps it: variables unexpanded; `null` where unset. */
export interface WindowsPath {
  readonly machine: string | null;
  readonly user: string | null;
}

/**
 * Takes into the connector's PATH the folders Windows gives a program it starts now and the
 * connector lacks: the machine's PATH, then the user's, which npm, WinGet and Node's installer
 * write to the registry while a program started before keeps its own (4 Nov, "Check again").
 * The folders are added after the connector's own, none is removed or moved, so the connector's
 * PATH is the one a connector started anew would have, and every child gets it from there
 * (`childEnvironment`). Only on Windows; nothing changes when Windows can't be asked. The
 * folders added.
 */
export async function takeInSystemPath(
  environment: NodeJS.ProcessEnv = process.env,
  platform: NodeJS.Platform = process.platform,
  readPath: () => Promise<WindowsPath> = readWindowsPath,
): Promise<readonly string[]> {
  if (platform !== "win32") return [];
  let fresh: WindowsPath;
  try {
    fresh = await readPath();
  } catch {
    return [];
  }
  const current = (environmentValue(environment, "PATH") ?? "").split(";").filter((folder) => folder !== "");
  const known = new Set(current.map(folderKey));
  const added: string[] = [];
  for (const entry of [fresh.machine, fresh.user].flatMap((value) => (value ?? "").split(";"))) {
    const folder = expandVariables(entry.trim(), environment);
    // An empty entry, or one whose variable this PC doesn't set, names no folder.
    if (folder === null || folder === "" || known.has(folderKey(folder))) continue;
    known.add(folderKey(folder));
    added.push(folder);
  }
  if (added.length > 0) setEnvironmentValue(environment, "PATH", [...current, ...added].join(";"));
  return added;
}

/** Windows compares folder names without case, and `C:\a\` names `C:\a`. */
function folderKey(folder: string): string {
  return path.win32.normalize(folder).replace(/\\+$/, "").toLowerCase();
}

/** `%NAME%` replaced by the connector's value of it; `null` when one isn't set. */
function expandVariables(entry: string, environment: NodeJS.ProcessEnv): string | null {
  const variable = /%([^%;]+)%/g;
  if ([...entry.matchAll(variable)].some((match) => environmentValue(environment, match[1] ?? "") === undefined)) return null;
  return entry.replace(variable, (_whole, name: string) => environmentValue(environment, name) ?? "");
}

const windowsPathTimeoutMilliseconds = 10_000;

/**
 * Asks Windows for its PATH through PowerShell, which reads the registry's values unexpanded
 * and writes them as UTF-8 (a user folder may hold an umlaut). One line each: the machine's,
 * then the user's.
 */
async function readWindowsPath(): Promise<WindowsPath> {
  const systemRoot = environmentValue(process.env, "SYSTEMROOT") ?? "C:\\Windows";
  const script = [
    "$ErrorActionPreference = 'SilentlyContinue'",
    "[Console]::OutputEncoding = New-Object Text.UTF8Encoding $false",
    "foreach ($key in 'HKLM:\\SYSTEM\\CurrentControlSet\\Control\\Session Manager\\Environment', 'HKCU:\\Environment') { Write-Output ('' + (Get-Item -LiteralPath $key).GetValue('Path', '', 'DoNotExpandEnvironmentNames')) }",
  ].join("; ");
  const output = await boundedOutput(
    {
      command: path.win32.join(systemRoot, "System32", "WindowsPowerShell", "v1.0", "powershell.exe"),
      args: ["-NoProfile", "-NonInteractive", "-Command", script],
      cwd: systemRoot,
      // Nothing of the connector's: the registry is read, not the environment.
      environment: { SYSTEMROOT: systemRoot },
      windowsVerbatimArguments: false,
    },
    { timeoutMilliseconds: windowsPathTimeoutMilliseconds, maximumBytes: 256 * 1024 },
  );
  if (output === null) throw new Error("Windows' PATH could not be read");
  const [machine, user] = output.split(/\r?\n/);
  return { machine: machine === undefined || machine === "" ? null : machine, user: user === undefined || user === "" ? null : user };
}
