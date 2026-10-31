import fs from "node:fs";
import path from "node:path";

import type { ToolModelIdentity } from "../protocol/messages.js";

/**
 * The folders on this PC that outlive one tool run (processes.md P-7, ADR-0018), the same
 * for every tool and runtime; nothing in them is specific to a tool:
 *
 * - `derived-data/`: derived data kept on the PC, read and written by tools. Data whose
 *   manifest has a digest lives in `entries/<hex>/`, so a later run, in another turn or
 *   Thread, finds it again by the digest a `derived` value records; `work/<name>/` holds a
 *   tool's state between runs, such as the base an incremental build updates.
 * - `models/`: model files fetched once per PC by the first run that needs them, after the
 *   PC owner's consent (`ModelProvisioner`), read only for tools, so a tool that runs a local
 *   model needs no network.
 *
 * The server never sees these paths: only `request.json` names them (dmw-tool-io/1).
 */
export interface ToolLocalData {
  readonly derivedDataDirectory: string;
  readonly modelDirectory: string;
}

export function toolLocalData(dataDirectory: string): ToolLocalData {
  return {
    derivedDataDirectory: path.join(dataDirectory, "derived-data"),
    modelDirectory: path.join(dataDirectory, "models"),
  };
}

/**
 * The folder of a model's exact checkpoint, in the cache layout the model fetch writes
 * (`models--<owner>--<name>/snapshots/<revision>`).
 */
export function localModelSnapshot(localData: ToolLocalData, model: ToolModelIdentity): string {
  return path.join(localData.modelDirectory, `models--${model.id.replaceAll("/", "--")}`, "snapshots", model.revision);
}

/** Creates both folders, so a run may be granted them before anything was stored. */
export function ensureToolLocalData(localData: ToolLocalData): void {
  fs.mkdirSync(localData.derivedDataDirectory, { recursive: true });
  fs.mkdirSync(localData.modelDirectory, { recursive: true });
}
