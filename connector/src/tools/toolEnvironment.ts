/** Tells the tool, and its SDK, where its run folder is. */
export const runFolderVariable = "DMW_RUN_FOLDER";

/**
 * On Windows libuv copies these from the connector into a child's environment whenever
 * they are missing from it, so an empty environment must name them, blank. `SYSTEMROOT`
 * keeps its value: runtimes do not start without it (their random number source needs it).
 */
const windowsVariablesLibuvAdds = [
  "HOMEDRIVE",
  "HOMEPATH",
  "LOGONSERVER",
  "PATH",
  "SYSTEMDRIVE",
  "TEMP",
  "USERDOMAIN",
  "USERNAME",
  "USERPROFILE",
  "WINDIR",
] as const;

/**
 * A tool process's whole environment, for every runtime (processes.md P-6, invariant 3):
 * the run folder, plus what the runtime itself needs to start (`runtimeVariables`, never a
 * secret), and nothing else of the connector's: no key, token, path or `NODE_OPTIONS`.
 */
export function toolEnvironment(
  runFolderPath: string,
  runtimeVariables: Readonly<Record<string, string>> = {},
  platform: NodeJS.Platform = process.platform,
  connectorEnvironment: NodeJS.ProcessEnv = process.env,
): NodeJS.ProcessEnv {
  const environment: NodeJS.ProcessEnv = {};
  if (platform === "win32") {
    for (const name of windowsVariablesLibuvAdds) environment[name] = "";
    environment["SYSTEMROOT"] = connectorEnvironment["SYSTEMROOT"] ?? connectorEnvironment["SystemRoot"] ?? "C:\\Windows";
  }
  return { ...environment, ...runtimeVariables, [runFolderVariable]: runFolderPath };
}
