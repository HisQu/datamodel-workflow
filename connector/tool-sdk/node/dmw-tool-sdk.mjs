// dmw-tool-sdk.mjs: the one module a DMW tool may import besides Node's built-ins
// (processes.md P-2, P-6). The connector copies it into every run folder, so a tool imports
// it as "./dmw-tool-sdk.mjs". It speaks dmw-tool-io/1: the request in request.json, the
// result in out/result.json.
//
//   import { readRequest, writeResult } from "./dmw-tool-sdk.mjs";
//   const { parameters, inputs } = readRequest();
//   writeResult({ expanded: expand(inputs.units, parameters.case_sensitive) });
import fs from "node:fs";
import path from "node:path";

export const sdkVersion = "dmw-tool-sdk/1";

const ioFormat = "dmw-tool-io/1";
const runFolder = process.env.DMW_RUN_FOLDER;
if (!runFolder) throw new Error("DMW_RUN_FOLDER is not set: a DMW tool runs only inside the DMW connector.");

// The connector holds the other end of stdin. When it goes away the pipe closes, and the
// tool ends too instead of running on unsupervised. unref() lets a finished tool exit.
if (!process.stdin.isTTY) {
  process.stdin.on("end", () => process.exit(70));
  process.stdin.on("error", () => process.exit(70));
  process.stdin.resume();
  process.stdin.unref();
}

/**
 * The run's request: the tool's name and VersionRef, its parameters (declared defaults
 * already applied by the server), its inputs by name, as values, and the workspace. The
 * workspace is null unless the PC owner let tools use a folder of theirs; a tool must then
 * work from its inputs alone.
 *
 * @returns {{
 *   tool: { name: string, ref: string },
 *   parameters: Record<string, unknown>,
 *   inputs: Record<string, unknown>,
 *   workspace: { path: string, access: "read" | "read_write" } | null,
 * }}
 */
export function readRequest() {
  const request = JSON.parse(fs.readFileSync(path.join(runFolder, "request.json"), "utf8"));
  if (request.format !== ioFormat) throw new Error(`The request is not ${ioFormat}.`);
  const inputs = Object.fromEntries(Object.entries(request.inputs).map(([name, input]) => [name, input.value]));
  return { tool: request.tool, parameters: request.parameters, inputs, workspace: request.workspace };
}

/**
 * Hands the tool's outputs back, by output name, as the values of their declared kinds.
 * Call it once, at the end; the connector reads it after the tool exits with code 0.
 *
 * @param {Record<string, unknown>} outputs
 */
export function writeResult(outputs) {
  const result = JSON.stringify({ format: ioFormat, outputs });
  fs.writeFileSync(path.join(runFolder, "out", "result.json"), result, "utf8");
}
