import fs from "node:fs";
import path from "node:path";

import { environmentValue } from "./environment.js";

/** How to start a configured command, found on `PATH` like a shell would. */
export type CommandResolution =
  | { readonly kind: "found"; readonly command: string; readonly args: readonly string[]; readonly windowsVerbatimArguments: boolean }
  | { readonly kind: "not_found"; readonly reason: string };

/** Characters `cmd.exe` would interpret even inside double quotes. */
const unsafeForCmd = /["%!^\r\n]/;

/**
 * Finds a configured command on `PATH`. On Windows, npm installs command-line programs as
 * `.cmd` scripts, which Node only starts through `cmd.exe`; those get one quoted `/c` line,
 * and arguments `cmd.exe` would expand are refused rather than passed on.
 */
export function resolveCommand(
  commandLine: readonly string[],
  environment: NodeJS.ProcessEnv = process.env,
  platform: NodeJS.Platform = process.platform,
): CommandResolution {
  const [program, ...args] = commandLine;
  if (program === undefined) return { kind: "not_found", reason: "the command is empty" };
  const executable = findExecutable(program, environment, platform);
  if (executable === null) return { kind: "not_found", reason: `${program} is not on PATH` };
  if (platform !== "win32" || !/\.(cmd|bat)$/i.test(executable)) {
    return { kind: "found", command: executable, args, windowsVerbatimArguments: false };
  }
  if ([executable, ...args].some((part) => unsafeForCmd.test(part))) {
    return { kind: "not_found", reason: `${program} is a cmd.exe script and an argument has characters cmd.exe would expand` };
  }
  const line = [executable, ...args].map((part) => `"${part}"`).join(" ");
  return { kind: "found", command: environmentValue(environment, "COMSPEC") ?? "cmd.exe", args: ["/d", "/s", "/c", `"${line}"`], windowsVerbatimArguments: true };
}

/** The file a command names, found on `PATH` as a shell would; `null` if there is none. */
export function findExecutable(program: string, environment: NodeJS.ProcessEnv, platform: NodeJS.Platform): string | null {
  const extensions = platform === "win32" ? ["", ...(environmentValue(environment, "PATHEXT") ?? ".COM;.EXE;.BAT;.CMD").split(";").filter(Boolean)] : [""];
  const hasDirectory = program.includes("/") || program.includes("\\");
  const pathVariable = platform === "win32" ? environmentValue(environment, "PATH") : environment["PATH"];
  const delimiter = platform === "win32" ? ";" : ":";
  const directories = hasDirectory ? [""] : (pathVariable ?? "").split(delimiter).filter(Boolean);
  for (const directory of directories) {
    for (const extension of extensions) {
      const candidate = hasDirectory ? `${program}${extension}` : path.join(directory, `${program}${extension}`);
      if (isFile(candidate) && (platform !== "win32" || extension !== "" || /\.(exe|com|cmd|bat)$/i.test(candidate))) return candidate;
    }
  }
  return null;
}

function isFile(candidate: string): boolean {
  try {
    return fs.statSync(candidate).isFile();
  } catch {
    return false;
  }
}
