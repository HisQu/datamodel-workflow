import type { RunFile, StagedFileSet, StagedWorkspaceFile } from "../protocol/generated/runFile.js";
import type { ToolLocalData } from "./localData.js";
import type { RunFolder } from "./runFolder.js";
import type { ToolWorkspaceGrant } from "./toolRunTypes.js";

/** The format of `run.json`, the connector's file for the SDK (`dmw-run/1`). */
export const runFileFormat = "dmw-run/1";

/**
 * `run.json`: this run's folders on this PC and what the connector staged into it, in the
 * protocol's form (`run-file.schema.json`), so the SDK the server sends reads exactly what
 * this writes. Paths only, never a credential.
 */
export function runFileOf(
  folder: RunFolder,
  localData: ToolLocalData,
  workspace: ToolWorkspaceGrant | null,
  workspaceFiles: Readonly<Record<string, StagedWorkspaceFile>>,
  fileSets: Readonly<Record<string, StagedFileSet>>,
): RunFile {
  return {
    format: runFileFormat,
    run_folder: folder.path,
    output_folder: folder.outputDirectory,
    temporary_folder: folder.temporaryDirectory,
    progress_file: folder.progressFile,
    derived_data_folder: localData.derivedDataDirectory,
    model_folder: localData.modelDirectory,
    workspace,
    workspace_files: { ...workspaceFiles },
    file_sets: { ...fileSets },
  };
}
