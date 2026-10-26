import { childEnvironment } from "../childProcess/environment.js";

/** Tells the tool, and its SDK, where its run folder is. */
export const runFolderVariable = "DMW_RUN_FOLDER";

/**
 * A tool process's whole environment, for every runtime (processes.md P-6, invariant 3):
 * the run folder, plus what the runtime itself needs to start (`runtimeVariables`, never a
 * secret), and nothing else of the connector's: no key, token, path or `NODE_OPTIONS`.
 */
export function toolEnvironment(runFolderPath: string, runtimeVariables: Readonly<Record<string, string>> = {}): NodeJS.ProcessEnv {
  return childEnvironment({ kind: "tool" }, { ...runtimeVariables, [runFolderVariable]: runFolderPath });
}
