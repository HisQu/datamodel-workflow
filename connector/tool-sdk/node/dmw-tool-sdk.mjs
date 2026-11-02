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
import { StringDecoder } from "node:string_decoder";

// Data a tool derives and keeps on the PC across runs (an index) goes into
// derivedData(digest), named by the digest its `derived` value records, so a later run
// finds it again; derivedWorkFolder(name) keeps a tool's state between runs. Models
// fetched at install time are read from modelFolder().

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
  const request = requestDocument();
  const inputs = Object.fromEntries(Object.entries(request.inputs).map(([name, input]) => [name, input.source_scope === true ? localInput(input.value) : input.value]));
  return { tool: request.tool, parameters: request.parameters, inputs, workspace: request.workspace };
}

/** Iterate inline or scoped text units. Scoped values are repeatable and have `length`. */
export function* iterTextUnits(name) {
  yield* readRequest().inputs[name];
}

/** The frozen scope's digest, or null for an inline input. */
export function scopeDigest(name) {
  const input = requestDocument().inputs[name];
  return input?.source_scope === true ? input.value.scope_digest : null;
}

/** What the server froze for a scoped input (a source scope, or a descriptor), or null. */
export function scopeOf(name) {
  const input = requestDocument().inputs[name];
  return input?.source_scope === true ? (input.value.scope ?? null) : null;
}

function localInput(value) {
  if (value?.format !== "dmw-local-source/1") return value;
  return {
    length: value.unit_count,
    scope_digest: value.scope_digest,
    *[Symbol.iterator]() {
      for (const line of sourceLines(value.manifest)) {
        const unit = JSON.parse(line);
        yield { unit: unit.unit, text: fs.readFileSync(unit.file, "utf8"), text_sha256: unit.text_sha256, source_map: unit.source_map };
      }
    },
  };
}

function* sourceLines(file) {
  const handle = fs.openSync(file, "r");
  const buffer = Buffer.alloc(64 * 1024);
  const decoder = new StringDecoder("utf8");
  let pending = "";
  try {
    for (let size = fs.readSync(handle, buffer); size > 0; size = fs.readSync(handle, buffer)) {
      pending += decoder.write(buffer.subarray(0, size));
      let newline;
      while ((newline = pending.indexOf("\n")) >= 0) {
        if (newline > 16 * 1024) throw new Error("A source manifest line exceeds its bound.");
        yield pending.slice(0, newline);
        pending = pending.slice(newline + 1);
      }
      if (pending.length > 16 * 1024) throw new Error("A source manifest line exceeds its bound.");
    }
    if (pending !== "" || decoder.end() !== "") throw new Error("Incomplete source manifest.");
  } finally { fs.closeSync(handle); }
}

/**
 * The PC's folder for derived data named by `digest` ("sha256:" and 64 lowercase hex
 * digits), created on first use. Write into it atomically: another run may read it.
 *
 * @param {string} digest
 */
export function derivedData(digest) {
  const match = /^(?:sha256:)?([0-9a-f]{64})$/.exec(digest);
  if (match === null) throw new Error(`${JSON.stringify(digest)} is not a SHA-256 digest.`);
  return derivedFolder("entries", match[1]);
}

/**
 * The PC's folder for a tool's own state between runs, created on first use.
 *
 * @param {string} name lowercase letters, digits, ".", "_" and "-"
 */
export function derivedWorkFolder(name) {
  if (!/^[a-z0-9][a-z0-9._-]{0,99}$/.test(name)) throw new Error(`${JSON.stringify(name)} is not a work folder name.`);
  return derivedFolder("work", name);
}

/**
 * How much of its work the tool has done, such as documents converted of all: the Thread's
 * step shows it as a progress bar (F67). Cheap enough to call for every document; the
 * connector reads the latest count about once a second.
 *
 * @param {number} done
 * @param {number} total
 */
export function reportProgress(done, total) {
  const file = path.join(runFolder, "tmp", "progress.json");
  try {
    fs.writeFileSync(`${file}.next`, JSON.stringify({ done, total }), "utf8");
    fs.renameSync(`${file}.next`, file);
  } catch {
    // Windows refuses the replace while the connector reads the count: progress is lossy,
    // so this count is skipped and the next one goes through.
  }
}

/** The PC's model files, fetched at install time; read only. */
export function modelFolder() {
  return requestDocument().model_folder;
}

/**
 * An embedding tool's model as its reviewed header names it: `location`, `id`, `revision`
 * (the checkpoint's commit) and `dimension`. Load exactly this checkpoint from
 * `modelFolder()`. `null` for a tool that uses no model.
 */
export function model() {
  return requestDocument().model ?? null;
}

function derivedFolder(...parts) {
  const folder = path.join(requestDocument().derived_data_folder, ...parts);
  fs.mkdirSync(folder, { recursive: true });
  return folder;
}

let request = null;

/** request.json, read and checked once per run: it may hold large inputs. */
function requestDocument() {
  if (request === null) {
    request = JSON.parse(fs.readFileSync(path.join(runFolder, "request.json"), "utf8"));
    if (request.format !== ioFormat) throw new Error(`The request is not ${ioFormat}.`);
  }
  return request;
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
