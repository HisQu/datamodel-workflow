import fs from "node:fs";
import path from "node:path";

import { parse as parseToml } from "smol-toml";

import { bundledFilePath } from "../../packaged/bundledFiles.js";
import { releaseVersionOf } from "../../protocol/identifiers.js";
import { pinnedProgramPath, type DownloadFailure, type PinnedDownload, type PinnedDownloads } from "../../packaged/pinnedDownloads.js";
import { ToolSetupFailure, type UvCommand } from "./pythonEnvironments.js";

/** Where the uv the connector downloaded lives, below its data folder. */
export function toolProgramsFolder(dataDirectory: string): string {
  return path.join(dataDirectory, "tool-programs");
}

interface PinnedVersions {
  readonly tool?: readonly { readonly name?: string; readonly version?: string }[];
  readonly connector_tool?: readonly { readonly name?: string; readonly os?: string; readonly cpu?: string; readonly url?: string; readonly sha256?: string }[];
}

/**
 * The uv release versions.toml pins for this system (`[[connector_tool]]` uv at the `[[tool]]`
 * uv version), or `null` where none is pinned. The connector carries versions.toml.
 */
export function pinnedUvOf(
  dataDirectory: string,
  versionsText: string = fs.readFileSync(bundledFilePath("versions.toml"), "utf8"),
  system: { readonly platform: string; readonly arch: string } = { platform: process.platform, arch: process.arch },
): PinnedDownload | null {
  const versions = parseToml(versionsText) as PinnedVersions;
  const version = versions.tool?.find((tool) => tool.name === "uv")?.version;
  const release = versions.connector_tool?.find((entry) => entry.name === "uv" && entry.os === system.platform && entry.cpu === system.arch);
  if (version === undefined || release?.url === undefined || release.sha256 === undefined) return null;
  if (!/^[0-9a-f]{64}$/.test(release.sha256)) throw new Error(`versions.toml pins uv for ${system.platform}-${system.arch} with a malformed sha256.`);
  return {
    name: "uv",
    version,
    url: release.url,
    integrity: `sha256-${Buffer.from(release.sha256, "hex").toString("base64")}`,
    folder: path.join(toolProgramsFolder(dataDirectory), `uv-${version}-${system.platform}-${system.arch}`),
    executable: system.platform === "win32" ? "uv.exe" : "uv",
  };
}

/** What a run report says of a uv that starts but whose `--version` banner is not uv's. */
export const uvVersionNotRecognised = "uv (version not recognised)";

/**
 * uv's version as a run report names it, `uv 0.9.17`, read from its `--version` banner
 * (`uv 0.9.17 (b0b2e1a 2025-12-01)`); never the banner itself (D-4). Only journaled results
 * read at resend need it (`resentResults`): up to 0.1.11 a connector could run the PC's own uv
 * and journal its banner; this one journals the pin's `uv 0.9.17`, which passes unchanged.
 */
export function uvVersionOf(banner: string): string {
  const [program, version] = banner.split(" ");
  const checked = program === "uv" ? releaseVersionOf(version) : null;
  return checked === null ? uvVersionNotRecognised : `uv ${checked}`;
}

/** Whether Python tools can run on this PC, as its own page shows it. */
export type UvReadiness =
  | { readonly kind: "ready"; readonly version: string }
  | { readonly kind: "not_downloaded"; readonly version: string; readonly sizeBytes: number | null }
  | { readonly kind: "downloading"; readonly version: string; readonly receivedBytes: number; readonly totalBytes: number | null }
  | { readonly kind: "failed"; readonly version: string; readonly problem: string }
  /** DMW pins no uv for this system. */
  | { readonly kind: "unavailable" };

/**
 * The connector's one uv (plan CI-4.6, BA12-04), for GTA and Python tools alike: the release
 * versions.toml pins for this system, which a connector downloads when a tool first needs it,
 * or when the PC owner asks on the PC's page. A uv of the PC's own is never looked for, so the
 * uv that builds an environment is the one DMW pins and tests (Johannes, 17 Nov 09:07). Nobody
 * is told to install a development toolchain.
 */
export class UvProgram implements UvCommand {
  constructor(
    /** `null` where DMW pins no uv for this system: then this PC offers no Python. */
    private readonly pinned: PinnedDownload | null,
    private readonly downloads: PinnedDownloads,
  ) {}

  /** The running connector's uv, fetched through its one owner of pinned downloads. */
  static ofConnector(dataDirectory: string, downloads: PinnedDownloads): UvProgram {
    return new UvProgram(pinnedUvOf(dataDirectory), downloads);
  }

  /** What tool runs report as their runtime before an environment exists; `null` when this PC can get no uv. */
  get runtimeVersion(): string | null {
    return this.pinned === null ? null : `uv ${this.pinned.version}`;
  }

  readiness(): UvReadiness {
    const pinned = this.pinned;
    if (pinned === null) return { kind: "unavailable" };
    const version = `uv ${pinned.version}`;
    if (pinnedProgramPath(pinned) !== null) return { kind: "ready", version };
    const status = this.downloads.status(pinned);
    switch (status.state) {
      case "downloading":
        return { kind: "downloading", version, receivedBytes: status.receivedBytes, totalBytes: status.totalBytes };
      case "failed":
        return { kind: "failed", version, problem: status.problem ?? "unknown" };
      case "idle":
        return { kind: "not_downloaded", version, sizeBytes: this.downloads.sizeOf(pinned) };
    }
  }

  /** Starts downloading the pinned uv now, as the PC owner asked; whether it started. */
  download(): boolean {
    const pinned = this.pinned;
    if (pinned === null || pinnedProgramPath(pinned) !== null) return false;
    return this.downloads.start(pinned, () => undefined);
  }

  /** The pinned uv to run, downloaded first if it isn't here. */
  async ensure(signal: AbortSignal): Promise<string> {
    const pinned = this.pinned;
    if (pinned === null) throw new ToolSetupFailure("DMW pins no uv for this system.", null, `No uv is pinned for ${process.platform}-${process.arch}.`);
    const present = pinnedProgramPath(pinned);
    if (present !== null) return present;
    this.download();
    await untilAborted(this.downloads.ended(pinned), signal);
    const downloaded = pinnedProgramPath(pinned);
    if (downloaded === null) {
      // The Run gets the kind of failure (D-4); the download's own words stay in the log and on the PC's page.
      const { failure, problem } = this.downloads.status(pinned);
      throw new ToolSetupFailure(`uv ${pinned.version} could not be downloaded to this PC: ${downloadFailureWords(failure)}.`, failure?.kind === "network" ? "network" : null, problem ?? "unknown");
    }
    return downloaded;
  }
}

/** A failed download's kind in DMW's words, with only its checked fields (D-4). */
function downloadFailureWords(failure: DownloadFailure | null): string {
  switch (failure?.kind) {
    case "network":
      return "the network did not answer";
    case "answered":
      return `its host answered HTTP ${String(failure.status)}`;
    case "digest":
      return "it does not match the digest DMW pins";
    default:
      return "the PC's DMW Connector log says why";
  }
}

/** Settles with `task`, or rejects once `signal` aborts; the task itself runs on. */
function untilAborted(task: Promise<void>, signal: AbortSignal): Promise<void> {
  signal.throwIfAborted();
  return new Promise((resolve, reject) => {
    const aborted = (): void => { reject(signal.reason as Error); };
    signal.addEventListener("abort", aborted, { once: true });
    void task.finally(() => { signal.removeEventListener("abort", aborted); }).then(resolve);
  });
}
