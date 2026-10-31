import fs from "node:fs";
import path from "node:path";

import type { ProcessLaunch } from "../childProcess/processTree.js";
import type { Logger } from "../logging/logger.js";
import { localModelSnapshot, type ToolLocalData } from "./localData.js";
import { directoryBytes } from "./runFolder.js";
import { runToolProcess, type ToolProcessExit } from "./toolProcess.js";
import type { ToolModelIdentity } from "./toolRunTypes.js";

/** How a model's provisioning ended; `problem` names no local path and goes to the server. */
export type ModelProvisioning =
  | { readonly kind: "ready" }
  | { readonly kind: "stopped" }
  | { readonly kind: "failed"; readonly problem: string };

export interface ModelProvisionerOptions {
  readonly localData: ToolLocalData;
  /** How long one fetch may take (`[tool_runtimes.python] install_timeout_seconds`). */
  readonly timeoutMilliseconds: number;
  readonly logger: Logger;
  /** How often the bytes received are measured, for the step's progress. */
  readonly progressCheckMilliseconds?: number;
}

/** A guard for the PC's disk: no model DMW pins comes near it. */
const maximumModelBytes = 8 * 1024 ** 3;
const defaultProgressCheckMilliseconds = 1000;
const noFailureMarkers = { memoryExhausted: [], accessDenied: [] } as const;

/**
 * The one owner of fetching into this PC's model folder (vector-search.md V-4: "provisioned
 * once per PC"). A local model a tool names is fetched on the first run that needs it, which
 * comes only after the PC owner consented to that tool version (connector.md "Local data").
 * The fetch is the one the tool's runtime offers (`PreparedRuntime.modelFetch`), outside the
 * tool's confinement; the model is ready once the exact revision's snapshot is in the folder,
 * whose name is the commit the fetch resolved. One fetch per model at a time; a run that needs
 * a model being fetched waits for that fetch.
 */
export class ModelProvisioner {
  private readonly fetching = new Map<string, Promise<ModelProvisioning>>();

  constructor(private readonly options: ModelProvisionerOptions) {}

  has(model: ToolModelIdentity): boolean {
    return fs.existsSync(localModelSnapshot(this.options.localData, model));
  }

  /** `fetch`: the runtime's process for it, or `null` where the runtime has none. */
  async ensure(model: ToolModelIdentity, fetch: ProcessLaunch | null, stopSignal: AbortSignal, onBytes: (receivedBytes: number) => void): Promise<ModelProvisioning> {
    if (this.has(model)) return { kind: "ready" };
    if (fetch === null) return { kind: "failed", problem: `${describe(model)} isn't on this PC, and this tool's runtime can't fetch it.` };
    const key = `${model.id}@${model.revision}`;
    let pending = this.fetching.get(key);
    if (pending === undefined) {
      pending = this.fetch(model, fetch, stopSignal, onBytes).finally(() => this.fetching.delete(key));
      this.fetching.set(key, pending);
    }
    return pending;
  }

  private async fetch(model: ToolModelIdentity, fetch: ProcessLaunch, stopSignal: AbortSignal, onBytes: (receivedBytes: number) => void): Promise<ModelProvisioning> {
    const { logger, localData } = this.options;
    // The cache layout `localModelSnapshot` reads: everything the fetch writes for this model is in here.
    const modelFolder = path.dirname(path.dirname(localModelSnapshot(localData, model)));
    fs.mkdirSync(modelFolder, { recursive: true });
    const startedAt = Date.now();
    logger.log("info", "model_fetch_started", { model: model.id, revision: model.revision });
    const progress = watchBytes(modelFolder, this.options.progressCheckMilliseconds ?? defaultProgressCheckMilliseconds, onBytes);
    let exit: ToolProcessExit;
    try {
      exit = await runToolProcess(fetch, {
        timeoutMilliseconds: this.options.timeoutMilliseconds,
        outputDirectory: modelFolder,
        maximumOutputBytes: maximumModelBytes,
        outputCheckMilliseconds: this.options.progressCheckMilliseconds ?? defaultProgressCheckMilliseconds,
        stderrTailBytes: 4096,
        failureMarkers: noFailureMarkers,
        stopSignal,
      });
    } finally {
      progress.close();
    }
    const ready = this.has(model);
    logger.log(ready ? "info" : "warn", "model_fetch_finished", {
      model: model.id,
      revision: model.revision,
      ready,
      exit_code: exit.exitCode,
      stopped_by: exit.stoppedBy,
      duration_milliseconds: Date.now() - startedAt,
    });
    if (exit.stderrTail !== "") logger.log("debug", "model_fetch_stderr", { model: model.id, stderr_tail: exit.stderrTail });
    if (ready) return { kind: "ready" };
    if (exit.stoppedBy === "stop_signal") return { kind: "stopped" };
    return { kind: "failed", problem: `${describe(model)} isn't on this PC yet: ${causeOf(exit, this.options.timeoutMilliseconds)}.` };
  }
}

function describe(model: ToolModelIdentity): string {
  return `The embedding model ${model.id} (revision ${model.revision.slice(0, 7)})`;
}

/** Why a fetch ended without the model, in words for the person, never a local path. */
function causeOf(exit: ToolProcessExit, timeoutMilliseconds: number): string {
  if (!exit.started) return "the fetch could not start";
  if (exit.stoppedBy === "timeout") return `the download took longer than ${String(Math.round(timeoutMilliseconds / 60_000))} minutes`;
  if (exit.stoppedBy === "output_limit") return `the download grew past ${String(maximumModelBytes / 1024 ** 3)} GB`;
  const said = exit.stderrTail;
  if (/No module named '?embedding/.test(said)) return "the tool's environment has no Embedding package to fetch it with";
  if (/No space left|ENOSPC|not enough space/i.test(said)) return "this PC's disk is full";
  if (/RevisionNotFound|RepositoryNotFound|404 Client Error/.test(said)) return "huggingface.co has no such model revision";
  if (/ConnectError|ConnectionError|ConnectTimeout|NameResolution|getaddrinfo|Network is unreachable|LocalEntryNotFound|offline/i.test(said)) {
    return "this PC could not reach huggingface.co";
  }
  if (exit.exitCode === 0) return "the fetch ended without the revision's files";
  return "the download failed; the connector's log on this PC says why";
}

/** Measures the model's folder while it fills, handing on each new size. */
function watchBytes(folder: string, checkMilliseconds: number, report: (bytes: number) => void): { close(): void } {
  let last = -1;
  let checking = false;
  const interval = setInterval(() => {
    if (checking) return;
    checking = true;
    directoryBytes(folder)
      .then((bytes) => {
        if (bytes === last) return;
        last = bytes;
        report(bytes);
      })
      .catch(() => undefined)
      .finally(() => { checking = false; });
  }, checkMilliseconds);
  return { close: () => { clearInterval(interval); } };
}
