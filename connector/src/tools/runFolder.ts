import fs from "node:fs";
import path from "node:path";

import { removeFolder, removeLeftoverFolders } from "../storage/folderRemoval.js";
import type { ToolRequestDocument } from "./toolIoFormat.js";
import type { RunFolderSupportFile } from "./toolRuntime.js";

/** The paths of one run folder (processes.md P-6). */
export interface RunFolder {
  readonly path: string;
  readonly requestFile: string;
  readonly toolFile: string;
  /** Copies of `workspace_file` inputs, one folder per input. */
  readonly inputDirectory: string;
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

/** What a run folder is made of, besides the request. */
export interface RunFolderContents {
  /** `<tool name><suffix>`; it can never name a support file, `request.json` or a path. */
  readonly toolFileName: string;
  readonly toolFileSuffix: string;
  readonly toolSource: string;
  readonly supportFiles: readonly RunFolderSupportFile[];
}

/**
 * A new, empty folder holding the tool file and the runtime's support files (its SDK),
 * with an empty `out/`, `inputs/` and `tmp/`; `request.json` follows once the inputs are in place
 * (`writeRunRequest`). Its name is the run ID, so one run never shares a folder with
 * another. The same layout for every runtime.
 */
export function prepareRunFolder(dataDirectory: string, runId: string, contents: RunFolderContents): RunFolder {
  if (!runIdPattern.test(runId)) throw new Error("A run ID names a folder and must be a UUID.");
  const { toolFileName, toolFileSuffix } = contents;
  const toolName = toolFileName.endsWith(toolFileSuffix) ? toolFileName.slice(0, -toolFileSuffix.length) : "";
  if (!toolNamePattern.test(toolName) || contents.supportFiles.some((file) => file.name === toolFileName)) {
    throw new Error(`A tool file name is the tool's name plus ${toolFileSuffix}.`);
  }
  const folderPath = path.join(runFoldersDirectory(dataDirectory), runId);
  fs.mkdirSync(path.dirname(folderPath), { recursive: true });
  fs.mkdirSync(folderPath);
  const folder: RunFolder = {
    path: folderPath,
    requestFile: path.join(folderPath, "request.json"),
    toolFile: path.join(folderPath, toolFileName),
    inputDirectory: path.join(folderPath, "inputs"),
    outputDirectory: path.join(folderPath, "out"),
    resultFile: path.join(folderPath, "out", "result.json"),
    temporaryDirectory: path.join(folderPath, "tmp"),
    progressFile: path.join(folderPath, "tmp", "progress.json"),
  };
  fs.mkdirSync(folder.outputDirectory);
  fs.mkdirSync(folder.temporaryDirectory);
  fs.mkdirSync(folder.inputDirectory);
  fs.writeFileSync(folder.toolFile, contents.toolSource, "utf8");
  for (const file of contents.supportFiles) fs.copyFileSync(file.sourcePath, path.join(folderPath, file.name));
  return folder;
}

export function writeRunRequest(folder: RunFolder, request: ToolRequestDocument): void {
  fs.writeFileSync(folder.requestFile, JSON.stringify(request), "utf8");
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
