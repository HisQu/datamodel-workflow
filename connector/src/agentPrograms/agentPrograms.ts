import fs from "node:fs";
import path from "node:path";

import { boundedOutput } from "../childProcess/boundedOutput.js";
import { findExecutable, resolveCommand } from "../childProcess/commandResolution.js";
import { childEnvironment, environmentValue } from "../childProcess/environment.js";
import { agentProgramOf, type AgentProgram, type InstallPlace } from "../config/agentCatalogue.js";
import type { AgentConfiguration } from "../config/generated/connectorConfiguration.js";
import { bundledProgramOf, bundledProgramPath, managedProgramsFolder, type BundledProgram } from "./bundledPrograms.js";

/**
 * Which program an agent runs (Johannes, 27 Oct, "We should give the option for choice"):
 * `bundled`, the version its carried adapter was released with; or `own`, the person's
 * install. Claude Code and Codex run the bundled one until the PC owner chooses, at the
 * connector's setup (`programSetup`) or on the PC's page; OpenCode and configured commands
 * are always the person's own.
 */
export type ProgramChoice = "bundled" | "own";

/**
 * Who updates the program (provider-updates report §4): `user` for the person's own install,
 * which DMW never changes or downgrades; `managed` for the bundled one, which changes with
 * the connector's release.
 */
export type ProgramOwnership = "user" | "managed";

/**
 * The executable that will actually run: its real path (links resolved) and what changes when
 * it is replaced in place. A changed identity means the agent is discovered again.
 */
export interface ExecutableIdentity {
  readonly realPath: string;
  readonly size: number;
  readonly modifiedAt: string;
}

/** The person's own install of the program, found whichever program runs, so the page can offer both. */
export interface InstalledProgram {
  readonly path: string;
  readonly version: string | null;
}

/** The bundled program as the page offers it: its version, and whether this connector downloads it. */
export interface BundledOffer {
  readonly version: string;
  /** Whether it is on this PC. */
  readonly present: boolean;
  /** A packaged connector downloads it once the PC owner chose it; a run from source has it with its packages. */
  readonly downloadable: boolean;
}

/** What the connector found of an agent's program; `version` is `null` when it printed none the connector can read. */
export type AgentProgramCheck =
  | {
      readonly kind: "missing";
      readonly program: AgentProgram;
      readonly choice: ProgramChoice;
      readonly bundled: BundledOffer | null;
      readonly installed: InstalledProgram | null;
    }
  | {
      readonly kind: "found";
      readonly program: AgentProgram;
      readonly choice: ProgramChoice;
      readonly bundled: BundledOffer | null;
      readonly installed: InstalledProgram | null;
      readonly path: string;
      readonly identity: ExecutableIdentity | null;
      readonly ownership: ProgramOwnership;
      readonly version: string | null;
    };

const versionTimeoutMilliseconds = 15_000;
const maximumVersionBytes = 4096;

/** The program choice in effect: `own` when the owner chose it or nothing is bundled for the program. */
export function programChoiceOf(agent: Pick<AgentConfiguration, "program">, program: AgentProgram): ProgramChoice {
  return program.bundledPackage === null || agent.program === "own" ? "own" : "bundled";
}

/**
 * Whether the connector fetches the agent's bundled program by itself: the PC owner chose it,
 * left ticked at the connector's setup or picked on the PC's page (Johannes, 27 Oct: download
 * it with the connector, as an opt-out), and this packaged connector doesn't have it yet. One
 * nobody chose waits for Download on the page.
 */
export function downloadsByItself(agent: Pick<AgentConfiguration, "program">, check: AgentProgramCheck | null): boolean {
  return agent.program === "bundled" && check?.choice === "bundled" && check.bundled?.downloadable === true && !check.bundled.present;
}

/** The bundled program as the page and the setup offer it: its version, whether it is here, and whether this connector downloads it. */
export function bundledOfferOf(pinned: BundledProgram, dataDirectory: string): BundledOffer {
  return { version: pinned.releaseVersion, present: bundledProgramPath(pinned) !== null, downloadable: isInside(pinned.folder, managedProgramsFolder(dataDirectory)) };
}

/** The bundled program for the agent, or `null` when its choice is `own` or this system has none. */
export function bundledProgramFor(agent: AgentConfiguration, dataDirectory: string): BundledProgram | null {
  const program = agentProgramOf(agent);
  if (program === null || programChoiceOf(agent, program) === "own") return null;
  return bundledProgramOf(program, dataDirectory);
}

/**
 * The program the agent runs, by its choice: the bundled one once present, or the person's
 * own install (`installedProgramPath`). `null` for an agent without a known program, or when
 * none is found. The adapter is pointed at exactly this one. `root` stands for another system's in tests.
 */
export function agentProgramPath(agent: AgentConfiguration, dataDirectory: string, environment?: NodeJS.ProcessEnv, root?: string): string | null {
  const program = agentProgramOf(agent);
  if (program === null) return null;
  if (programChoiceOf(agent, program) === "own") return installedProgramPath(agent, program, environment, process.platform, root);
  const bundled = bundledProgramOf(program, dataDirectory);
  return bundled === null ? null : bundledProgramPath(bundled);
}

/**
 * The person's own install: the path the owner set in the agent's `env` (chosen on the PC's
 * page, `chosenProgramPath`), else the command found on the `PATH` an agent gets (or
 * `environment`'s, in tests), else in the folders its own installers and apps use (F117, 4 Nov).
 * Only stats and folder listings: cheap enough to watch (`programFingerprint`). `platform` and
 * `root` stand for another system in tests.
 */
export function installedProgramPath(agent: AgentConfiguration, program: AgentProgram, environment?: NodeJS.ProcessEnv, platform: NodeJS.Platform = process.platform, root = "/"): string | null {
  const configured = program.pathVariable === null ? undefined : environmentValue(agent.env ?? {}, program.pathVariable);
  if (configured !== undefined) return configured;
  const agentEnvironment = environment ?? childEnvironment({ kind: "agent", alsoPassed: [] });
  const found = findExecutable(program.command, agentEnvironment, platform) ?? inInstallPlaces(program, agentEnvironment, platform, root);
  return found === null ? null : npmNativeProgram(found, program, platform);
}

/**
 * The program npm's Windows command script (`claude.cmd`) only forwards to: the native `.exe` its
 * package names as its `bin` (`"claude": "bin/claude.exe"`). The adapter starts its program
 * without a shell, which a `.cmd` needs (Node refuses it: spawn EINVAL), so that `.exe` is what
 * runs. Any other program, or a `bin` that is a script, is taken as found.
 */
function npmNativeProgram(found: string, program: AgentProgram, platform: NodeJS.Platform): string {
  if (platform !== "win32" || program.npmPackage === null || !/\.cmd$/i.test(found)) return found;
  const packageFolder = path.join(path.dirname(found), "node_modules", ...program.npmPackage.split("/"));
  let bin: unknown;
  try {
    bin = (JSON.parse(fs.readFileSync(path.join(packageFolder, "package.json"), "utf8")) as { bin?: Record<string, unknown> }).bin?.[program.command];
  } catch {
    return found;
  }
  if (typeof bin !== "string" || !/\.exe$/i.test(bin)) return found;
  const native = path.join(packageFolder, bin);
  return isInside(native, packageFolder) && fs.statSync(native, { throwIfNoEntry: false })?.isFile() === true ? native : found;
}

/**
 * The program the PC owner points at on the PC's page ("Choose the program…", 4 Nov), as the
 * agent's `env` keeps it: an absolute path to a file named as the program's command, on
 * Windows its `.exe` (`claude.exe`), since the adapters start it without a shell, which a
 * `.cmd` script needs. Quotes around it, as Explorer's "Copy as path" adds them, are dropped.
 * `null` for anything else.
 */
export function chosenProgramPath(program: AgentProgram, given: string, platform: NodeJS.Platform = process.platform): string | null {
  const chosen = given.trim().replace(/^"(.*)"$/, "$1").trim();
  const pathOf = platform === "win32" ? path.win32 : path.posix;
  const name = pathOf.basename(chosen);
  const named = platform === "win32" ? name.toLowerCase() === `${program.command}.exe` : name === program.command;
  return named && pathOf.isAbsolute(chosen) && fs.statSync(chosen, { throwIfNoEntry: false })?.isFile() === true ? chosen : null;
}

/** The command in the first of its install places on this platform that has it, with this platform's extensions. */
function inInstallPlaces(program: AgentProgram, environment: NodeJS.ProcessEnv, platform: NodeJS.Platform, root: string): string | null {
  for (const place of program.installPlaces) {
    const base = place.platforms.includes(platform) ? baseFolderOf(place, environment, platform, root) : undefined;
    if (base === undefined) continue;
    for (const folder of matchingFolders(base, place.path, platform)) {
      const found = findExecutable(path.join(folder, program.command), environment, platform);
      if (found !== null) return found;
    }
  }
  return null;
}

function baseFolderOf(place: InstallPlace, environment: NodeJS.ProcessEnv, platform: NodeJS.Platform, root: string): string | undefined {
  switch (place.under) {
    case "root":
      return root;
    case "home":
      return environmentValue(environment, platform === "win32" ? "USERPROFILE" : "HOME");
    case "appData":
      return environmentValue(environment, "APPDATA");
    case "localAppData":
      return environmentValue(environment, "LOCALAPPDATA");
  }
}

/**
 * The folders `names` lead to under `base`. A name with `*` matches any folder there, as an
 * app's version folders: the one changed last first, so the version the app fetched last wins.
 */
function matchingFolders(base: string, names: readonly string[], platform: NodeJS.Platform): string[] {
  let folders = [base];
  for (const name of names) {
    if (!name.includes("*")) {
      folders = folders.map((folder) => path.join(folder, name));
      continue;
    }
    const pattern = wildcardPattern(name, platform);
    folders = folders.flatMap((folder) => subfoldersNewestFirst(folder).filter((subfolder) => pattern.test(path.basename(subfolder))));
  }
  return folders;
}

/** A folder name with `*` for any characters, matched as the platform compares names: without case except on Linux. */
function wildcardPattern(name: string, platform: NodeJS.Platform): RegExp {
  const literal = (part: string) => part.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  return new RegExp(`^${name.split("*").map(literal).join(".*")}$`, platform === "linux" ? "" : "i");
}

function subfoldersNewestFirst(folder: string): string[] {
  try {
    return fs.readdirSync(folder, { withFileTypes: true })
      .filter((entry) => entry.isDirectory())
      .map((entry) => {
        const subfolder = path.join(folder, entry.name);
        return { subfolder, changed: fs.statSync(subfolder).mtimeMs };
      })
      .sort((a, b) => b.changed - a.changed || b.subfolder.localeCompare(a.subfolder))
      .map((entry) => entry.subfolder);
  } catch {
    return [];
  }
}

/** The identity of the file at `programPath`, or `null` when it can't be read. Only a stat: cheap enough to watch. */
export function executableIdentity(programPath: string): ExecutableIdentity | null {
  try {
    const realPath = fs.realpathSync(programPath);
    const stat = fs.statSync(realPath);
    return { realPath, size: stat.size, modifiedAt: stat.mtime.toISOString() };
  } catch {
    return null;
  }
}

/**
 * One string that changes when the program that runs, or the person's own install the page
 * offers beside it, appears, goes, moves or is replaced.
 */
export function programFingerprint(agent: AgentConfiguration, dataDirectory: string, environment?: NodeJS.ProcessEnv): string | null {
  const program = agentProgramOf(agent);
  if (program === null) return null;
  const running = fingerprintOf(agentProgramPath(agent, dataDirectory, environment));
  return program.bundledPackage === null ? running : `${running} | ${fingerprintOf(installedProgramPath(agent, program, environment))}`;
}

function fingerprintOf(programPath: string | null): string {
  if (programPath === null) return "missing";
  const identity = executableIdentity(programPath);
  return identity === null ? `unreadable ${programPath}` : `${identity.realPath} ${String(identity.size)} ${identity.modifiedAt}`;
}

/**
 * Finds the agent's program, its identity and its version (`<command> --version`), and, for a
 * program with a bundled one, both choices: the bundled version and the person's own install.
 * `null` for an agent DMW knows no program of. `environment` and `root` stand for another system in tests.
 */
export async function checkAgentProgram(agent: AgentConfiguration, dataDirectory: string, environment?: NodeJS.ProcessEnv, root?: string): Promise<AgentProgramCheck | null> {
  const program = agentProgramOf(agent);
  if (program === null) return null;
  const choice = programChoiceOf(agent, program);
  const pinned = program.bundledPackage === null ? null : bundledProgramOf(program, dataDirectory);
  const bundled = pinned === null ? null : bundledOfferOf(pinned, dataDirectory);
  const installedPath = program.bundledPackage === null ? null : installedProgramPath(agent, program, environment, process.platform, root);
  const installed = installedPath === null ? null : { path: installedPath, version: await readVersion(installedPath) };
  const programPath = agentProgramPath(agent, dataDirectory, environment, root);
  if (programPath === null) return { kind: "missing", program, choice, bundled, installed };
  const identity = executableIdentity(programPath);
  const managed = pinned !== null && isInside(programPath, pinned.folder);
  const version = installed !== null && programPath === installed.path ? installed.version : await readVersion(programPath);
  return { kind: "found", program, choice, bundled, installed, path: programPath, identity, ownership: managed ? "managed" : "user", version };
}

function isInside(file: string, folder: string): boolean {
  const relative = path.relative(path.resolve(folder), file);
  return relative !== "" && !relative.startsWith("..") && !path.isAbsolute(relative);
}

async function readVersion(programPath: string): Promise<string | null> {
  const environment = childEnvironment({ kind: "agent", alsoPassed: [] });
  const found = resolveCommand([programPath, "--version"], environment);
  if (found.kind === "not_found") return null;
  const output = await boundedOutput(
    { command: found.command, args: found.args, cwd: process.cwd(), environment, windowsVerbatimArguments: found.windowsVerbatimArguments },
    { timeoutMilliseconds: versionTimeoutMilliseconds, maximumBytes: maximumVersionBytes },
  );
  return output === null ? null : versionIn(output);
}

/** The first `major.minor.patch` in a program's version output, such as `2.1.311 (Claude Code)` or `codex-cli 0.164.0`. */
export function versionIn(output: string): string | null {
  return /\b(\d+\.\d+\.\d+)\b/.exec(output)?.[1] ?? null;
}

/**
 * Why the program is missing, as facts each surface says in its own words: the PC's page in
 * its language, the tray and the report in English (`programLineOf`). Its version is never
 * flagged: newer versions are expected, and what they can do is discovered at run time.
 */
export type ProgramMissing =
  | { readonly kind: "own_not_installed"; readonly program: string }
  | { readonly kind: "no_bundled"; readonly program: string }
  | { readonly kind: "bundled_not_downloaded"; readonly program: string; readonly version: string }
  | { readonly kind: "bundled_missing"; readonly program: string; readonly version: string };

export function programMissingOf(check: AgentProgramCheck | null): ProgramMissing | null {
  if (check?.kind !== "missing") return null;
  const program = check.program.name;
  if (check.choice === "own") return { kind: "own_not_installed", program };
  if (check.bundled === null) return { kind: "no_bundled", program };
  return { kind: check.bundled.downloadable ? "bundled_not_downloaded" : "bundled_missing", program, version: check.bundled.version };
}

/** The one English line a person reads when the program is missing; for the own choice, with its official install page (O-3). */
export function programLineOf(missing: ProgramMissing | null, installUrl: string | null): string | null {
  switch (missing?.kind) {
    case undefined:
      return null;
    case "own_not_installed":
      return `${missing.program} is not installed on this PC. Install it${installUrl === null ? "" : ` from ${installUrl}`}, then check again.`;
    case "no_bundled":
      return `DMW has no bundled ${missing.program} for this system. Use your own install.`;
    case "bundled_not_downloaded":
      return `The bundled ${missing.program} ${missing.version} is not downloaded yet.`;
    case "bundled_missing":
      return `The bundled ${missing.program} ${missing.version} is missing from the connector's packages. Reinstall them, or use your own install.`;
  }
}

export function agentProgramLine(check: AgentProgramCheck | null): string | null {
  return programLineOf(programMissingOf(check), check?.program.installUrl ?? null);
}

/** Whether the page offers the install page: for the own choice, when the program is missing. */
export function offersInstallPage(check: AgentProgramCheck | null): boolean {
  return check?.kind === "missing" && check.choice === "own";
}
