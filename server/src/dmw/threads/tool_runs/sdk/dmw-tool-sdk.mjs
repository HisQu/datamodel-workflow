// dmw-tool-sdk.mjs: the one module a DMW tool may import besides Node's built-ins
// (processes.md P-2, P-6). The DMW server sends it with every tool run and the connector puts
// it into the run folder unchanged, so a tool imports it as "./dmw-tool-sdk.mjs".
//
//   import { readRequest, writeResult } from "./dmw-tool-sdk.mjs";
//   const { parameters, inputs } = readRequest();
//   writeResult({ expanded: expand(inputs.units, parameters.case_sensitive) });
//
// Two files describe the run: `request.json`, the server's (the tool, its parameters, inputs
// and model, in the format this SDK version reads), and `run.json`, the connector's (where the
// run folder's parts are on this PC, the workspace the PC owner opened, the files it staged and
// checked). Neither holds a credential. Ending the tool when the connector goes away is the
// connector's own job, before this module loads.
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { StringDecoder } from "node:string_decoder";

// Data a tool derives and keeps on the PC across runs (an index) goes into
// derivedData(digest), named by the digest its `derived` value records, so a later run
// finds it again; derivedWorkFolder(name) keeps a tool's state between runs. Models
// fetched before the run are read from modelFolder().

export const sdkVersion = "dmw-tool-sdk/3";

const requestFormat = "dmw-tool-request/2";
const runFormat = "dmw-run/1";
const resultFormat = "dmw-tool-io/1";
const sourceScopeFormat = "dmw-source-scope/1";
const sourceVersionFormat = "dmw-source-version/1";
const corpusDocuments = "corpus_documents";
const listingLineBytes = 16 * 1024;
const runFolder = process.env.DMW_RUN_FOLDER;
if (!runFolder) throw new Error("DMW_RUN_FOLDER is not set: a DMW tool runs only inside the DMW connector.");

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
  const inputs = Object.fromEntries(Object.entries(request.inputs).map(([name, entry]) => [name, localInput(name, entry)]));
  return { tool: request.tool, parameters: request.parameters, inputs, workspace: runDocument().workspace };
}

/** Iterate inline or scoped text units. Scoped values are repeatable and have `length`. */
export function* iterTextUnits(name) {
  yield* readRequest().inputs[name];
}

/** The frozen scope's digest, or null for an inline input. */
export function scopeDigest(name) {
  return frozenScope(name)?.scope_digest ?? null;
}

/** What the server froze for a scoped input (a source scope, or a descriptor), or null. */
export function scopeOf(name) {
  return frozenScope(name)?.scope ?? null;
}

function frozenScope(name) {
  const entry = requestDocument().inputs[name];
  return entry?.files === true && entry.value?.format === sourceScopeFormat ? entry.value : null;
}

function localInput(name, entry) {
  if (entry.workspace_file === true) return { ...runDocument().workspace_files[name] };
  const value = entry.value;
  if (entry.files !== true) return value;
  const staged = runDocument().file_sets[name];
  if (value?.format === sourceScopeFormat && value.scope?.kind === corpusDocuments) {
    return corpusDocumentUnits(value, staged.listing);
  }
  if (value?.format === sourceScopeFormat) {
    return {
      length: value.unit_count,
      scope_digest: value.scope_digest,
      *[Symbol.iterator]() {
        for (const line of listingLines(staged.listing)) {
          const unit = JSON.parse(line);
          yield { unit: unit.label.unit, text: fs.readFileSync(unit.file, "utf8"), text_sha256: unit.digest, source_map: null };
        }
      },
    };
  }
  if (value?.format === sourceVersionFormat) {
    return {
      format: "dmw-local-source-version/1",
      directory: path.join(staged.folder, "files"),
      source: value.source,
      commit: value.commit,
      paths: [...value.paths],
      file_count: value.selected_count,
    };
  }
  return { format: "dmw-local-files/1", folder: staged.folder, listing: staged.listing, value };
}

/**
 * A whole corpus as its document files (`corpus_documents`), read as the text units a scope of
 * segments gave: each segment of the scope's `segments` types as `<document>#<segment path>`,
 * depth first in text order, or each whole document when `segments` is null. Offsets count
 * code points, as the server's do. Repeatable; `length` counts the units, reading every file.
 */
function corpusDocumentUnits(value, listing) {
  const types = value.scope.segments == null ? null : new Set(value.scope.segments);
  let count = null;
  const units = {
    scope_digest: value.scope_digest,
    get length() {
      if (count === null) count = [...units].length;
      return count;
    },
    *[Symbol.iterator]() {
      for (const line of listingLines(listing)) {
        const entry = JSON.parse(line);
        const document = JSON.parse(fs.readFileSync(entry.file, "utf8"));
        if (types === null) {
          yield textUnit(entry.label.unit, document.text);
          continue;
        }
        const points = Array.from(document.text);
        for (const [segmentPath, segment] of segmentsOf(document.segments, [])) {
          if (types.has(segment.type)) {
            yield textUnit(`${entry.label.unit}#${segmentPath}`, points.slice(segment.start, segment.end).join(""));
          }
        }
      }
    },
  };
  return units;
}

/** Each segment below `segment` with its path as the server names it: `type`, or `type.ordinal`. */
function* segmentsOf(segment, prefix) {
  for (const child of segment.children) {
    const steps = [...prefix, child.ordinal === null ? child.type : `${child.type}.${child.ordinal}`];
    yield [steps.join("/"), child];
    yield* segmentsOf(child, steps);
  }
}

function textUnit(unit, text) {
  const digest = createHash("sha256").update(text, "utf8").digest("hex");
  return { unit, text, text_sha256: `sha256:${digest}`, source_map: null };
}

/** The checked listing the connector wrote for a staged input, one JSON object a line. */
function* listingLines(file) {
  const handle = fs.openSync(file, "r");
  const buffer = Buffer.alloc(64 * 1024);
  const decoder = new StringDecoder("utf8");
  let pending = "";
  try {
    for (let size = fs.readSync(handle, buffer); size > 0; size = fs.readSync(handle, buffer)) {
      pending += decoder.write(buffer.subarray(0, size));
      let newline;
      while ((newline = pending.indexOf("\n")) >= 0) {
        if (newline > listingLineBytes) throw new Error("A staged listing line exceeds its bound.");
        yield pending.slice(0, newline);
        pending = pending.slice(newline + 1);
      }
      if (pending.length > listingLineBytes) throw new Error("A staged listing line exceeds its bound.");
    }
    if (pending !== "" || decoder.end() !== "") throw new Error("Incomplete staged listing.");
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
  const file = runDocument().progress_file;
  try {
    fs.writeFileSync(`${file}.next`, JSON.stringify({ done, total }), "utf8");
    fs.renameSync(`${file}.next`, file);
  } catch {
    // Windows refuses the replace while the connector reads the count: progress is lossy,
    // so this count is skipped and the next one goes through.
  }
}

/** The PC's model files, fetched before the run; read only. */
export function modelFolder() {
  return runDocument().model_folder;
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
  const folder = path.join(runDocument().derived_data_folder, ...parts);
  fs.mkdirSync(folder, { recursive: true });
  return folder;
}

let request = null;
let run = null;

/** request.json, read and checked once per run: it may hold large inputs. */
function requestDocument() {
  request ??= runFile("request.json", requestFormat);
  return request;
}

/** run.json, read and checked once per run. */
function runDocument() {
  run ??= runFile("run.json", runFormat);
  return run;
}

function runFile(name, format) {
  const document = JSON.parse(fs.readFileSync(path.join(runFolder, name), "utf8"));
  if (document?.format !== format) throw new Error(`${name} is not ${format}.`);
  return document;
}

/**
 * Hands the tool's outputs back, by output name, as the values of their declared kinds.
 * Call it once, at the end; the connector reads it after the tool exits with code 0.
 *
 * @param {Record<string, unknown>} outputs
 */
export function writeResult(outputs) {
  const result = JSON.stringify({ format: resultFormat, outputs });
  fs.writeFileSync(path.join(runFolder, "out", "result.json"), result, "utf8");
}
