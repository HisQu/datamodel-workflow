import { execFile } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { promisify } from "node:util";

import type { Logger } from "../logging/logger.js";
import { StateMachine } from "../stateMachine/stateMachine.js";

const downloadDeadlineMilliseconds = 30 * 60 * 1000;
const unpackDeadlineMilliseconds = 10 * 60 * 1000;
const sizeDeadlineMilliseconds = 15_000;
/** How deep below its folder a download's program may sit, such as `package/vendor/<target>/codex/codex.exe`. */
const programDepth = 5;

/**
 * A program a packaged connector downloads by itself instead of carrying it (plan CI-5): a
 * bundled agent program, pinned by the connector's lockfile, or uv, pinned by versions.toml.
 */
export interface PinnedDownload {
  /** As messages name it, such as `@anthropic-ai/claude-agent-sdk-win32-x64` or `uv`. */
  readonly name: string;
  readonly version: string;
  readonly url: string;
  /** In subresource-integrity form, as lockfiles record it: `sha512-<base64>` or `sha256-<base64>`. */
  readonly integrity: string;
  /** The folder the archive unpacks into; it appears whole or not at all. */
  readonly folder: string;
  /** The program's file name, in `folder` or below. */
  readonly executable: string;
}

export type DownloadState = "idle" | "downloading" | "failed";

/** A pinned program's download: started when the PC owner chose it or a tool needs it, again after a failure. */
const downloadStates = new StateMachine<DownloadState>("pinned program download", {
  idle: ["downloading"],
  downloading: ["idle", "failed"],
  failed: ["downloading"],
});

export interface DownloadStatus {
  readonly state: DownloadState;
  readonly receivedBytes: number;
  /** The archive's size as its host announced it; `null` while unknown. */
  readonly totalBytes: number | null;
  /** Why the last download failed, in its own words for the PC's log and page; `null` otherwise. */
  readonly problem: string | null;
  /** The kind of that failure, which a Run may be told (ADR-0046 D-4); `null` while none failed. */
  readonly failure: DownloadFailure | null;
}

/**
 * The request got no answer, the host answered with an error status, the bytes were not the
 * pinned ones, or any other cause (a body that broke off or didn't unpack among them).
 */
export type DownloadFailure =
  | { readonly kind: "network" }
  | { readonly kind: "answered"; readonly status: number }
  | { readonly kind: "digest" }
  | { readonly kind: "other" };

/** A failed download whose kind is known where it failed. */
class DownloadFailed extends Error {
  constructor(message: string, readonly failure: DownloadFailure, options?: ErrorOptions) {
    super(message, options);
  }
}

const idle: DownloadStatus = { state: "idle", receivedBytes: 0, totalBytes: null, problem: null, failure: null };

export interface DownloadOptions {
  readonly signal: AbortSignal;
  readonly onProgress: (receivedBytes: number, totalBytes: number | null) => void;
  readonly fetch?: typeof fetch | undefined;
  /** The tar program that unpacks it; the system's own by default. */
  readonly tar?: string | undefined;
}

/** The download's program once it is in its folder; `null` while it is not there. */
export function pinnedProgramPath(download: PinnedDownload): string | null {
  return findFile(download.folder, download.executable, programDepth);
}

/** Its folder is there without its program (a virus scanner removed it, say): downloading it again would only be removed again. */
export function lacksItsProgram(download: PinnedDownload): boolean {
  return fs.existsSync(download.folder) && pinnedProgramPath(download) === null;
}

/**
 * Downloads the pinned archive, checks it against its pinned digest before anything is
 * unpacked, and unpacks it with the system's tar into its own folder, which appears whole or
 * not at all. Its parts go on every exit path. A folder whose program has gone (removed by a
 * virus scanner, say) fails: downloading it again would only be removed again.
 */
export async function downloadPinned(download: PinnedDownload, options: DownloadOptions): Promise<void> {
  if (lacksItsProgram(download)) throw new Error(`${download.name} ${download.version} is in ${download.folder} without its program; remove that folder, then download again`);
  if (fs.existsSync(download.folder)) return;
  const parent = path.dirname(download.folder);
  fs.mkdirSync(parent, { recursive: true });
  const work = fs.mkdtempSync(path.join(parent, ".download-"));
  try {
    const archive = path.join(work, "archive");
    await fetchVerified(download, archive, options);
    const unpacked = path.join(work, "unpacked");
    fs.mkdirSync(unpacked);
    // bsdtar, Windows' own, reads zip archives too; `-z` is ignored when it reads.
    await promisify(execFile)(options.tar ?? systemTar(), ["-xzf", archive, "-C", unpacked], {
      timeout: unpackDeadlineMilliseconds, signal: options.signal, windowsHide: true,
    });
    if (findFile(unpacked, download.executable, programDepth) === null) throw new Error(`${download.name} ${download.version} holds no ${download.executable}`);
    fs.renameSync(unpacked, download.folder);
  } finally {
    fs.rmSync(work, { recursive: true, force: true });
  }
}

async function fetchVerified(download: PinnedDownload, archive: string, options: DownloadOptions): Promise<void> {
  const pinned = /^(sha256|sha512)-([A-Za-z0-9+/]+=*)$/.exec(download.integrity);
  if (pinned?.[1] === undefined) throw new Error(`${download.name} ${download.version} has no sha256 or sha512 pin`);
  const response = await unanswered((options.fetch ?? fetch)(download.url, {
    signal: AbortSignal.any([options.signal, AbortSignal.timeout(downloadDeadlineMilliseconds)]),
  }), options.signal);
  if (!response.ok || response.body === null) throw new DownloadFailed(`the download answered ${String(response.status)}`, { kind: "answered", status: response.status });
  const total = contentLength(response);
  const hash = createHash(pinned[1]);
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
  if (`${pinned[1]}-${hash.digest("base64")}` !== download.integrity) {
    throw new DownloadFailed(`${download.name} ${download.version} does not match its pinned digest`, { kind: "digest" });
  }
}

/** A request that failed before any answer is the network's failure, unless the caller stopped it. */
function unanswered(request: Promise<Response>, stop: AbortSignal): Promise<Response> {
  return request.catch((error: unknown) => {
    if (stop.aborted) throw error;
    throw new DownloadFailed(error instanceof Error ? error.message : String(error), { kind: "network" }, { cause: error });
  });
}

function contentLength(response: Response): number | null {
  const length = Number(response.headers.get("content-length") ?? Number.NaN);
  return Number.isSafeInteger(length) && length > 0 ? length : null;
}

/** The archive's size as its host announces it; `null` when it says none. Rejects when the host can't be reached in time. */
export async function pinnedDownloadSize(download: PinnedDownload, fetchFunction: typeof fetch = fetch): Promise<number | null> {
  const response = await fetchFunction(download.url, { method: "HEAD", signal: AbortSignal.timeout(sizeDeadlineMilliseconds) });
  return response.ok ? contentLength(response) : null;
}

/** Windows' own bsdtar, not another tar first on PATH; elsewhere the system's tar. */
function systemTar(): string {
  return process.platform === "win32" ? path.join(process.env["SystemRoot"] ?? "C:\\Windows", "System32", "tar.exe") : "tar";
}

function destinationOf(download: PinnedDownload): string {
  return path.resolve(download.folder);
}

/** The first file named `name` in `folder` or below, breadth first, at most `depth` folders down. */
export function findFile(folder: string, name: string, depth: number): string | null {
  let level = [folder];
  for (let down = 0; down <= depth && level.length > 0; down += 1) {
    const next: string[] = [];
    for (const current of level) {
      let entries: fs.Dirent[];
      try {
        entries = fs.readdirSync(current, { withFileTypes: true });
      } catch {
        continue;
      }
      for (const entry of entries.sort((a, b) => a.name.localeCompare(b.name))) {
        if (entry.isFile() && entry.name === name) return path.join(current, entry.name);
        if (entry.isDirectory()) next.push(path.join(current, entry.name));
      }
    }
    level = next;
  }
  return null;
}

/**
 * The running connector's pinned downloads: one installation per destination folder, so the
 * agents that share a program (aliases of one adapter) see one download and its state
 * (batch-10 audit BA10-04), and their sizes for the page. Nothing downloads but what the
 * running connector starts: for the PC owner's choice, or for a tool that needs it (`start`).
 */
export class PinnedDownloads {
  private readonly downloads = new Map<string, { status: DownloadStatus; readonly cancel: AbortController; ended: Promise<void> }>();
  private readonly sizes = new Map<string, number | null>();
  private stopping = false;

  constructor(private readonly options: { readonly logger: Logger; readonly fetch?: typeof fetch; readonly tar?: string }) {}

  status(download: PinnedDownload): DownloadStatus {
    return this.downloads.get(destinationOf(download))?.status ?? idle;
  }

  /** Settles once the destination's current download ended, whichever way; at once when none runs. */
  ended(download: PinnedDownload): Promise<void> {
    return this.downloads.get(destinationOf(download))?.ended ?? Promise.resolve();
  }

  /** The archive's size once its host told it; asks once, in the background. */
  sizeOf(download: PinnedDownload): number | null {
    if (!this.sizes.has(download.url)) {
      this.sizes.set(download.url, null);
      void pinnedDownloadSize(download, this.options.fetch)
        .then((size) => { this.sizes.set(download.url, size); })
        .catch(() => { this.sizes.delete(download.url); });
    }
    return this.sizes.get(download.url) ?? null;
  }

  /**
   * Starts installing the download into its folder; whether it started. One already running
   * for that folder is not started twice. `finished` runs once the program is in place.
   */
  start(download: PinnedDownload, finished: () => void): boolean {
    const destination = destinationOf(download);
    const current = this.downloads.get(destination);
    if (this.stopping || !downloadStates.canTransition(current?.status.state ?? "idle", "downloading")) return false;
    const running = { status: { ...idle, state: downloadStates.assertTransition(current?.status.state ?? "idle", "downloading"), totalBytes: this.sizes.get(download.url) ?? null }, cancel: new AbortController(), ended: Promise.resolve() };
    this.downloads.set(destination, running);
    const { logger } = this.options;
    const fields = { name: download.name, version: download.version };
    logger.log("info", "pinned_download_started", fields);
    running.ended = downloadPinned(download, {
      signal: running.cancel.signal,
      fetch: this.options.fetch,
      tar: this.options.tar,
      onProgress: (receivedBytes, totalBytes) => { running.status = { ...running.status, receivedBytes, totalBytes: totalBytes ?? running.status.totalBytes }; },
    }).then(
      () => {
        running.status = { ...idle, state: downloadStates.assertTransition(running.status.state, "idle") };
        logger.log("info", "pinned_download_finished", fields);
        if (!this.stopping) finished();
      },
      (error: unknown) => {
        const problem = error instanceof Error ? error.message : String(error);
        const failure: DownloadFailure = error instanceof DownloadFailed ? error.failure : { kind: "other" };
        running.status = { ...running.status, state: downloadStates.assertTransition(running.status.state, "failed"), problem, failure };
        logger.log("warn", "pinned_download_failed", { ...fields, problem });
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
