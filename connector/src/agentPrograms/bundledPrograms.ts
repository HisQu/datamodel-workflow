import fs from "node:fs";
import path from "node:path";

import type { AgentProgram } from "../config/agentCatalogue.js";
import { bundledFilePath } from "../packaged/bundledFiles.js";
import { findFile, type PinnedDownload } from "../packaged/pinnedDownloads.js";
import { isPackaged } from "../packaged/packagedRuntime.js";

/**
 * The program a carried adapter was released with, for this PC (Johannes, 27 Oct: the
 * bundled choice): the platform package its pinned dependency names in the connector's
 * lockfile. A run from source has it in `node_modules`; a packaged connector downloads it
 * into its `agent-programs/` folder once the PC owner confirms (plan CI-5, `pinnedDownloadOf`).
 */
export interface BundledProgram {
  readonly program: AgentProgram;
  /** The platform package as the registry names it, such as `@anthropic-ai/claude-agent-sdk-win32-x64`. */
  readonly packageName: string;
  /** The platform package's version; Codex's adds its platform, such as `0.160.1-linux-x64`. */
  readonly version: string;
  /** The program's own version, the one this release was tested with, such as `0.160.1`. */
  readonly releaseVersion: string;
  readonly tarballUrl: string;
  /** `sha512-<base64>`, as the lockfile records it. */
  readonly integrity: string;
  /** The folder holding the package's files once it is present. */
  readonly folder: string;
}

/** A package as `package-lock.json` records it. */
export interface LockedPackage {
  readonly name?: string;
  readonly version?: string;
  readonly resolved?: string;
  readonly integrity?: string;
  readonly os?: readonly string[];
  readonly cpu?: readonly string[];
  readonly libc?: readonly string[];
  readonly optionalDependencies?: Readonly<Record<string, string>>;
}

export type LockedPackages = Readonly<Record<string, LockedPackage>>;

/** Where downloaded bundled programs live, below the connector's data folder. */
export function managedProgramsFolder(dataDirectory: string): string {
  return path.join(dataDirectory, "agent-programs");
}

let connectorLock: { readonly root: string; readonly packages: LockedPackages } | null = null;

/** The connector's own lockfile, which the packaged connector carries (`scripts/package-sea.mjs`). */
function lockOfConnector(): { readonly root: string; readonly packages: LockedPackages } {
  if (connectorLock === null) {
    const file = bundledFilePath("package-lock.json");
    const parsed = JSON.parse(fs.readFileSync(file, "utf8")) as { packages?: LockedPackages };
    connectorLock = { root: path.dirname(file), packages: parsed.packages ?? {} };
  }
  return connectorLock;
}

/**
 * The bundled program for this PC, or `null` when the program has none or the lockfile
 * names no package for this system. The platform package is the one among the pinned
 * dependency's optional ones whose `os` and `cpu` match; musl builds are not offered.
 */
export function bundledProgramOf(
  program: AgentProgram,
  dataDirectory: string,
  lock: { readonly root: string; readonly packages: LockedPackages } = lockOfConnector(),
  system: { readonly platform: string; readonly arch: string; readonly packaged: boolean } = { platform: process.platform, arch: process.arch, packaged: isPackaged() },
): BundledProgram | null {
  if (program.bundledPackage === null) return null;
  const pinned = lock.packages[`node_modules/${program.bundledPackage}`];
  for (const alias of Object.keys(pinned?.optionalDependencies ?? {}).sort()) {
    const key = `node_modules/${alias}`;
    const entry = lock.packages[key];
    if (entry?.os?.includes(system.platform) !== true || entry.cpu?.includes(system.arch) !== true || entry.libc?.includes("musl") === true) continue;
    const { version, resolved, integrity } = entry;
    if (version === undefined || resolved === undefined || integrity === undefined) continue;
    const packageName = entry.name ?? alias;
    const folder = system.packaged
      ? path.join(managedProgramsFolder(dataDirectory), `${packageName.replace(/^@/, "").replace(/\//g, "-")}-${version}`, "package")
      : path.join(lock.root, key);
    return { program, packageName, version, releaseVersion: pinned?.version ?? version, tarballUrl: resolved, integrity, folder };
  }
  return null;
}

/** The executable in the bundled program's folder, or `null` while it is not there. */
export function bundledProgramPath(bundled: BundledProgram, platform: string = process.platform): string | null {
  return findFile(bundled.folder, executableName(bundled, platform), 4);
}

/** The bundled program as a packaged connector downloads it: the registry's package, unpacked into the folder above its `package/`. */
export function pinnedDownloadOf(bundled: BundledProgram, platform: string = process.platform): PinnedDownload {
  return { name: bundled.packageName, version: bundled.version, url: bundled.tarballUrl, integrity: bundled.integrity, folder: path.dirname(bundled.folder), executable: executableName(bundled, platform) };
}

function executableName(bundled: BundledProgram, platform: string): string {
  return `${bundled.program.command}${platform === "win32" ? ".exe" : ""}`;
}
