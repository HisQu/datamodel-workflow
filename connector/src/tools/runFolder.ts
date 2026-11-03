import fs from "node:fs";
import path from "node:path";

import { removeFolder, removeLeftoverFolders } from "../storage/folderRemoval.js";
import type { RunFile } from "../protocol/generated/runFile.js";
import type { RunFolderSupportFile } from "./toolRuntime.js";

/** The paths of one run folder (processes.md P-6), the same for every runtime (`dmw-run/1`). */
export interface RunFolder {
  readonly path: string;
  /** The server's `request.json`, as it sent it. */
  readonly requestFile: string;
  /** The connector's `run.json` (`runFile.ts`). */
  readonly runFile: string;
  readonly toolFile: string;
  /** Staged inputs, one folder per input: file sets and copies of workspace files. */
  readonly inputDirectory: string;
  /** The checked listing of each staged file set, out of the inputs' reach. */
  readonly listingDirectory: string;
  /** Where the tool writes; besides it, only an opted-in workspace (Q-81). */
  readonly outputDirectory: string;
  readonly resultFile: string;
  /**
   * The run's own temporary folder, writable and deleted with the run folder; runtimes name
   * it as the process's temporary directory, since the empty environment names none.
   */
  readonly temporaryDirectory: string;
  /** Where the tool's SDK writes its count of the work done (`workProgress.ts`). */
  readonly progressFile: string;
}

export function runFoldersDirectory(dataDirectory: string): string {
  return path.join(dataDirectory, "tool-runs");
}

const toolNamePattern = /^[a-z][a-z0-9_]{0,62}$/;
const runIdPattern = /^[0-9a-f-]{1,64}$/;
const sdkNameBody = /^dmw[_-][a-z0-9_-]{0,58}$/;
/** Top-level names the connector writes itself; nothing the server sends may take one. */
const connectorNames: ReadonlySet<string> = new Set(["request.json", "run.json", "inputs", "listings", "out", "tmp"]);

/** One file of the tool SDK the server sent, by its name in the run folder. */
export interface SdkFile {
  readonly name: string;
  readonly text: string;
}

/** What a run folder is made of, besides its inputs and `run.json`. */
export interface RunFolderContents {
  /** `<tool name><suffix>`; it can never name another file of the folder or a path. */
  readonly toolFileName: string;
  readonly toolFileSuffix: string;
  readonly toolSource: string;
  /** The runtime's launcher, the connector's own. */
  readonly launcherFiles: readonly RunFolderSupportFile[];
  /** The SDK the server sent: single lowercase names starting with `dmw`, ending in the runtime's suffix. */
  readonly sdkFiles: readonly SdkFile[];
  /** `request.json`'s text, written as it came. */
  readonly requestText: string;
}

/**
 * A new folder holding the runtime's launcher, then the SDK files, then the tool file and
 * `request.json`, each created exclusively, with an empty `out/`, `tmp/`, `inputs/` and
 * `listings/`; `run.json` follows once the inputs are in place (`writeRunFile`). Its name is
 * the run ID, so one run never shares a folder with another. A name the server sent that
 * could stand for another file, a path, or a standard module is refused before anything is
 * written (design attack A-8).
 */
export function prepareRunFolder(dataDirectory: string, runId: string, contents: RunFolderContents): RunFolder {
  if (!runIdPattern.test(runId)) throw new Error("A run ID names a folder and must be a UUID.");
  const problem = runFolderNamesProblem({
    toolFileName: contents.toolFileName,
    toolFileSuffix: contents.toolFileSuffix,
    launcherNames: contents.launcherFiles.map((file) => file.name),
    sdkNames: contents.sdkFiles.map((file) => file.name),
  });
  if (problem !== null) throw new Error(problem);
  const folderPath = path.join(runFoldersDirectory(dataDirectory), runId);
  fs.mkdirSync(path.dirname(folderPath), { recursive: true });
  fs.mkdirSync(folderPath);
  const folder: RunFolder = {
    path: folderPath,
    requestFile: path.join(folderPath, "request.json"),
    runFile: path.join(folderPath, "run.json"),
    toolFile: path.join(folderPath, contents.toolFileName),
    inputDirectory: path.join(folderPath, "inputs"),
    listingDirectory: path.join(folderPath, "listings"),
    outputDirectory: path.join(folderPath, "out"),
    resultFile: path.join(folderPath, "out", "result.json"),
    temporaryDirectory: path.join(folderPath, "tmp"),
    progressFile: path.join(folderPath, "tmp", "progress.json"),
  };
  for (const directory of [folder.outputDirectory, folder.temporaryDirectory, folder.inputDirectory, folder.listingDirectory]) fs.mkdirSync(directory);
  for (const file of contents.launcherFiles) fs.copyFileSync(file.sourcePath, path.join(folderPath, file.name), fs.constants.COPYFILE_EXCL);
  for (const file of contents.sdkFiles) fs.writeFileSync(path.join(folderPath, file.name), file.text, { encoding: "utf8", flag: "wx" });
  fs.writeFileSync(folder.toolFile, contents.toolSource, { encoding: "utf8", flag: "wx" });
  fs.writeFileSync(folder.requestFile, contents.requestText, { encoding: "utf8", flag: "wx" });
  return folder;
}

/** The names the server sends for a run folder of one runtime, besides the connector's own. */
export interface RunFolderNames {
  readonly toolFileName: string;
  readonly toolFileSuffix: string;
  readonly launcherNames: readonly string[];
  readonly sdkNames: readonly string[];
}

/**
 * Why these names cannot share a run folder; `null` if they can. The tool file is the tool's
 * name plus the runtime's suffix; each SDK file is one lowercase name starting with `dmw` and
 * ending in that suffix (no path, case alias, short-name alias, stream or standard module);
 * none takes the place of another or of the connector's own files (design attack A-8).
 * Admission asks this before accepting a turn, and the folder before it writes anything.
 */
export function runFolderNamesProblem(names: RunFolderNames): string | null {
  const { toolFileName, toolFileSuffix } = names;
  const toolName = toolFileName.endsWith(toolFileSuffix) ? toolFileName.slice(0, -toolFileSuffix.length) : "";
  if (!toolNamePattern.test(toolName)) return `A tool file name is the tool's name plus ${toolFileSuffix}.`;
  const taken = new Set<string>(connectorNames);
  for (const name of [...names.launcherNames, toolFileName]) {
    if (taken.has(name)) return "A run folder names one file twice.";
    taken.add(name);
  }
  for (const name of names.sdkNames) {
    const body = name.endsWith(toolFileSuffix) ? name.slice(0, -toolFileSuffix.length) : "";
    if (!sdkNameBody.test(body)) return `The SDK file ${JSON.stringify(name)} is not one lowercase name starting with dmw and ending in ${toolFileSuffix}.`;
    if (taken.has(name)) return `The SDK file ${JSON.stringify(name)} would take another file's place in the run folder.`;
    taken.add(name);
  }
  return null;
}

/** `run.json`, once the inputs it names are in place. */
export function writeRunFile(folder: RunFolder, run: RunFile): void {
  fs.writeFileSync(folder.runFile, JSON.stringify(run), { encoding: "utf8", flag: "wx" });
}

/** Deleted once the outputs are taken (P-6); a failed delete is retried at the next start. */
export async function removeRunFolder(folder: RunFolder): Promise<void> {
  await removeFolder(folder.path);
}

/** Removes run folders left by a connector that stopped during a run. */
export function removeLeftoverRunFolders(dataDirectory: string): void {
  removeLeftoverFolders(runFoldersDirectory(dataDirectory));
}

/** Bytes of every file under `directory`, counted without blocking the connector. */
export async function directoryBytes(directory: string): Promise<number> {
  let total = 0;
  const entries = await fs.promises.readdir(directory, { recursive: true, withFileTypes: true });
  for (const entry of entries) {
    if (!entry.isFile()) continue;
    try {
      total += (await fs.promises.stat(path.join(entry.parentPath, entry.name))).size;
    } catch {
      // Removed by the tool between listing and counting.
    }
  }
  return total;
}
