import { execFile } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { promisify } from "node:util";

import type { Logger } from "../logging/logger.js";
import { StateMachine } from "../stateMachine/stateMachine.js";
import { bundledProgramPath, type BundledProgram } from "./bundledPrograms.js";

const downloadDeadlineMilliseconds = 30 * 60 * 1000;
const unpackDeadlineMilliseconds = 10 * 60 * 1000;
const sizeDeadlineMilliseconds = 15_000;

export type DownloadState = "idle" | "downloading" | "failed";

/** A bundled program's download: started for a program the PC owner chose (`downloadsByItself`) or on Download, again after a failure. */
const downloadStates = new StateMachine<DownloadState>("bundled program download", {
  idle: ["downloading"],
  downloading: ["idle", "failed"],
  failed: ["downloading"],
});

export interface DownloadStatus {
  readonly state: DownloadState;
  readonly receivedBytes: number;
  /** The package's size as the registry announced it; `null` while unknown. */
  readonly totalBytes: number | null;
  /** Why the last download failed; `null` otherwise. */
  readonly problem: string | null;
}

const idle: DownloadStatus = { state: "idle", receivedBytes: 0, totalBytes: null, problem: null };

export interface DownloadOptions {
  readonly signal: AbortSignal;
  readonly onProgress: (receivedBytes: number, totalBytes: number | null) => void;
  readonly fetch?: typeof fetch | undefined;
  /** The tar program that unpacks it; the system's own by default. */
  readonly tar?: string | undefined;
}

/**
 * Downloads the bundled program's package from where the lockfile pins it, checks it against
 * the lockfile's sha512 before anything is unpacked, and unpacks it with the system's tar
 * into its own folder, which appears whole or not at all. Its parts go on every exit path.
 * A folder whose program has gone (removed by a virus scanner, say) fails: downloading it
 * again would only be removed again.
 */
export async function downloadBundledProgram(bundled: BundledProgram, options: DownloadOptions): Promise<void> {
  const target = path.dirname(bundled.folder);
  if (fs.existsSync(bundled.folder)) {
    if (bundledProgramPath(bundled) !== null) return;
    throw new Error(`${bundled.packageName} ${bundled.version} is in ${target} without its program; remove that folder, then download again`);
  }
  const parent = path.dirname(target);
  fs.mkdirSync(parent, { recursive: true });
  const work = fs.mkdtempSync(path.join(parent, ".download-"));
  try {
    const archive = path.join(work, "package.tgz");
    await fetchVerified(bundled, archive, options);
    const unpacked = path.join(work, "unpacked");
    fs.mkdirSync(unpacked);
    await promisify(execFile)(options.tar ?? systemTar(), ["-xzf", archive, "-C", unpacked], {
      timeout: unpackDeadlineMilliseconds, signal: options.signal, windowsHide: true,
    });
    if (!fs.existsSync(path.join(unpacked, "package"))) throw new Error(`${bundled.packageName} ${bundled.version} holds no package folder`);
    fs.renameSync(unpacked, target);
  } finally {
    fs.rmSync(work, { recursive: true, force: true });
  }
}

async function fetchVerified(bundled: BundledProgram, archive: string, options: DownloadOptions): Promise<void> {
  const response = await (options.fetch ?? fetch)(bundled.tarballUrl, {
    signal: AbortSignal.any([options.signal, AbortSignal.timeout(downloadDeadlineMilliseconds)]),
  });
  if (!response.ok || response.body === null) throw new Error(`the download answered ${String(response.status)}`);
  const total = contentLength(response);
  const hash = createHash("sha512");
  const file = fs.openSync(archive, "w");
  let received = 0;
  try {
    const reader = response.body.getReader();
    for (;;) {
      const reading = await reader.read();
      if (reading.done) break;
      const chunk = reading.value as Uint8Array;
      hash.update(chunk);
      fs.writeSync(file, chunk);
      received += chunk.byteLength;
      options.onProgress(received, total);
    }
  } finally {
    fs.closeSync(file);
  }
  if (`sha512-${hash.digest("base64")}` !== bundled.integrity) {
    throw new Error(`${bundled.packageName} ${bundled.version} does not match the connector's lockfile`);
  }
}

function contentLength(response: Response): number | null {
  const length = Number(response.headers.get("content-length") ?? Number.NaN);
  return Number.isSafeInteger(length) && length > 0 ? length : null;
}

/** The package's size as the registry announces it; `null` when it says none. Rejects when the registry can't be reached in time. */
export async function bundledProgramSize(bundled: BundledProgram, fetchFunction: typeof fetch = fetch): Promise<number | null> {
  const response = await fetchFunction(bundled.tarballUrl, { method: "HEAD", signal: AbortSignal.timeout(sizeDeadlineMilliseconds) });
  return response.ok ? contentLength(response) : null;
}

/** Windows' own bsdtar, not another tar first on PATH; elsewhere the system's tar. */
function systemTar(): string {
  return process.platform === "win32" ? path.join(process.env["SystemRoot"] ?? "C:\\Windows", "System32", "tar.exe") : "tar";
}

/**
 * The bundled programs' downloads of the running connector, one per agent at a time, and
 * their sizes for the page. Nothing downloads but what the running connector starts for the
 * PC owner's choice (`start`).
 */
export class BundledProgramDownloads {
  private readonly downloads = new Map<string, { status: DownloadStatus; readonly cancel: AbortController; ended: Promise<void> }>();
  private readonly sizes = new Map<string, number | null>();
  private stopping = false;

  constructor(private readonly options: { readonly logger: Logger; readonly fetch?: typeof fetch; readonly tar?: string }) {}

  status(agentId: string): DownloadStatus {
    return this.downloads.get(agentId)?.status ?? idle;
  }

  /** The package's size once the registry told it; asks once, in the background. */
  sizeOf(bundled: BundledProgram): number | null {
    if (!this.sizes.has(bundled.tarballUrl)) {
      this.sizes.set(bundled.tarballUrl, null);
      void bundledProgramSize(bundled, this.options.fetch)
        .then((size) => { this.sizes.set(bundled.tarballUrl, size); })
        .catch(() => { this.sizes.delete(bundled.tarballUrl); });
    }
    return this.sizes.get(bundled.tarballUrl) ?? null;
  }

  /** Starts the download; whether it started. `finished` runs once the program is in place. */
  start(agentId: string, bundled: BundledProgram, finished: () => void): boolean {
    const current = this.downloads.get(agentId);
    if (this.stopping || !downloadStates.canTransition(current?.status.state ?? "idle", "downloading")) return false;
    const download = { status: { ...idle, state: downloadStates.assertTransition(current?.status.state ?? "idle", "downloading"), totalBytes: this.sizes.get(bundled.tarballUrl) ?? null }, cancel: new AbortController(), ended: Promise.resolve() };
    this.downloads.set(agentId, download);
    const { logger } = this.options;
    logger.log("info", "bundled_program_download_started", { agent_id: agentId, package: bundled.packageName, version: bundled.version });
    download.ended = downloadBundledProgram(bundled, {
      signal: download.cancel.signal,
      fetch: this.options.fetch,
      tar: this.options.tar,
      onProgress: (receivedBytes, totalBytes) => { download.status = { ...download.status, receivedBytes, totalBytes: totalBytes ?? download.status.totalBytes }; },
    }).then(
      () => {
        download.status = { ...idle, state: downloadStates.assertTransition(download.status.state, "idle") };
        logger.log("info", "bundled_program_downloaded", { agent_id: agentId, package: bundled.packageName, version: bundled.version });
        if (!this.stopping) finished();
      },
      (error: unknown) => {
        const problem = error instanceof Error ? error.message : String(error);
        download.status = { ...download.status, state: downloadStates.assertTransition(download.status.state, "failed"), problem };
        logger.log("warn", "bundled_program_download_failed", { agent_id: agentId, package: bundled.packageName, problem });
      },
    );
    return true;
  }

  /** Cancels every download still running and waits until its parts are gone; the connector stops. */
  async stop(): Promise<void> {
    this.stopping = true;
    const running = [...this.downloads.values()];
    for (const download of running) download.cancel.abort();
    await Promise.all(running.map((download) => download.ended));
  }
}
