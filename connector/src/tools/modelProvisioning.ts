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
  /** The most one fetch may download; tests lower it. */
  readonly maximumModelBytes?: number;
}

/** A guard for the PC's disk: no model DMW pins comes near it. */
const defaultMaximumModelBytes = 8 * 1024 ** 3;
const defaultProgressCheckMilliseconds = 1000;
const noFailureMarkers = { memoryExhausted: [], accessDenied: [], refusalLine: null } as const;

/** Where a finished fetch of a model's revision is recorded, beside the cache the fetch writes. */
export function fetchedModelRecord(localData: ToolLocalData, model: ToolModelIdentity): string {
  return path.join(localData.modelDirectory, ".dmw-fetched", `${model.id.replaceAll("/", "--")}@${model.revision}`);
}

/** One fetch under way and the runs that wait for it, each with its own progress. */
interface SharedFetch {
  readonly result: Promise<ModelProvisioning>;
  readonly stop: AbortController;
  readonly waiting: Set<(receivedBytes: number) => void>;
}

/**
 * The one owner of fetching into this PC's model folder (vector-search.md V-4: "provisioned
 * once per PC"). A local model a tool names is fetched on the first run that needs it, which
 * comes only after the PC owner consented to that tool version (connector.md "Local data").
 * The fetch is the one the tool's runtime offers (`PreparedRuntime.modelFetch`), outside the
 * tool's confinement. A model is ready once a fetch of its exact revision finished with its
 * snapshot in place, which this owner records: a snapshot folder alone may be a fetch cut
 * short, and the next fetch resumes it. One fetch per model at a time: every run that needs it
 * waits for that fetch with its own progress and its own cancel, and the fetch stops only
 * when no run waits for it any more.
 */
export class ModelProvisioner {
  private readonly fetching = new Map<string, SharedFetch>();

  constructor(private readonly options: ModelProvisionerOptions) {}

  has(model: ToolModelIdentity): boolean {
    return fs.existsSync(fetchedModelRecord(this.options.localData, model));
  }

  /** `fetch`: the runtime's process for it, or `null` where the runtime has none. */
  async ensure(model: ToolModelIdentity, fetch: ProcessLaunch | null, stopSignal: AbortSignal, onBytes: (receivedBytes: number) => void): Promise<ModelProvisioning> {
    if (this.has(model)) return { kind: "ready" };
    if (fetch === null) return { kind: "failed", problem: `${describe(model)} isn't on this PC, and this tool's runtime can't fetch it.` };
    const key = `${model.id}@${model.revision}`;
    let shared = this.fetching.get(key);
    // A fetch every run gave up on is still ending: this run waits for that end, then fetches anew.
    while (shared?.stop.signal.aborted === true) {
      await untilStopped(shared.result, stopSignal).catch(() => undefined);
      if (stopSignal.aborted) return { kind: "stopped" };
      if (this.has(model)) return { kind: "ready" };
      shared = this.fetching.get(key);
    }
    if (shared === undefined) {
      const stop = new AbortController();
      const waiting = new Set<(receivedBytes: number) => void>();
      const result: Promise<ModelProvisioning> = this.fetch(model, fetch, stop.signal, (receivedBytes) => { for (const report of waiting) report(receivedBytes); })
        .finally(() => { if (this.fetching.get(key)?.result === result) this.fetching.delete(key); });
      shared = { result, stop, waiting };
      this.fetching.set(key, shared);
    }
    const { waiting, stop } = shared;
    waiting.add(onBytes);
    try {
      return await untilStopped(shared.result, stopSignal);
    } finally {
      waiting.delete(onBytes);
      if (waiting.size === 0) stop.abort();
    }
  }

  private async fetch(model: ToolModelIdentity, fetch: ProcessLaunch, stopSignal: AbortSignal, onBytes: (receivedBytes: number) => void): Promise<ModelProvisioning> {
    const { logger, localData } = this.options;
    // A fetch writes into the whole model folder: the model's own `models--…` folder and, with
    // huggingface_hub's shared store, `blobs/` beside it. The guard and the progress count what
    // the folder gains from the fetch's start, so files already there (other models, what a
    // stopped fetch left) count for nothing, and a fetch of another model at the same time for both.
    const { modelDirectory } = localData;
    fs.mkdirSync(modelDirectory, { recursive: true });
    const bytesBefore = await directoryBytes(modelDirectory);
    const startedAt = Date.now();
    const maximumModelBytes = this.options.maximumModelBytes ?? defaultMaximumModelBytes;
    logger.log("info", "model_fetch_started", { model: model.id, revision: model.revision });
    const progress = watchBytes(modelDirectory, this.options.progressCheckMilliseconds ?? defaultProgressCheckMilliseconds, (bytes) => { onBytes(Math.max(0, bytes - bytesBefore)); });
    let exit: ToolProcessExit;
    try {
      exit = await runToolProcess(fetch, {
        timeoutMilliseconds: this.options.timeoutMilliseconds,
        outputDirectory: modelDirectory,
        maximumOutputBytes: bytesBefore + maximumModelBytes,
        outputCheckMilliseconds: this.options.progressCheckMilliseconds ?? defaultProgressCheckMilliseconds,
        stderrTailBytes: 4096,
        failureMarkers: noFailureMarkers,
        stopSignal,
      });
    } finally {
      progress.close();
    }
    // Finished, and the revision's snapshot in place: only then is it recorded as ready.
    const ready = exit.exitCode === 0 && exit.stoppedBy === null && fs.existsSync(localModelSnapshot(localData, model));
    if (ready) {
      const record = fetchedModelRecord(localData, model);
      fs.mkdirSync(path.dirname(record), { recursive: true });
      fs.writeFileSync(record, new Date().toISOString(), "utf8");
    }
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
    return { kind: "failed", problem: `${describe(model)} isn't on this PC yet: ${causeOf(exit, this.options.timeoutMilliseconds, maximumModelBytes)}.` };
  }
}

function describe(model: ToolModelIdentity): string {
  return `The embedding model ${model.id} (revision ${model.revision.slice(0, 7)})`;
}

/** Why a fetch ended without the model, in words for the person, never a local path. */
function causeOf(exit: ToolProcessExit, timeoutMilliseconds: number, maximumModelBytes: number): string {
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

/** The shared fetch's result, or `stopped` as soon as this run is stopped, without waiting for the fetch. */
function untilStopped(result: Promise<ModelProvisioning>, stopSignal: AbortSignal): Promise<ModelProvisioning> {
  if (stopSignal.aborted) return Promise.resolve({ kind: "stopped" });
  return new Promise((resolve, reject) => {
    const onStop = (): void => { resolve({ kind: "stopped" }); };
    stopSignal.addEventListener("abort", onStop, { once: true });
    result.then(resolve, reject).finally(() => { stopSignal.removeEventListener("abort", onStop); });
  });
}
