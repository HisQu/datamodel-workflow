import { execFile } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

import { parse as parseToml } from "smol-toml";

import type { PythonRuntimeConfiguration } from "../../config/generated/connectorConfiguration.js";
import { bundledFilePath } from "../../packaged/bundledFiles.js";
import { releaseVersionOf } from "../../protocol/identifiers.js";
import { pinnedProgramPath, type PinnedDownload, type PinnedDownloads } from "../../packaged/pinnedDownloads.js";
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
 * (`uv 0.9.17 (b0b2e1a 2025-12-01)`); never the banner itself, which stays in the log (D-4).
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
  /** No uv on this PC, and DMW pins none for this system. */
  | { readonly kind: "unavailable" };

/**
 * The uv that installs Python tools' environments (plan CI-4.6): the person's own when the
 * configured `uv` starts, else the release versions.toml pins, which a connector downloads
 * when a tool first needs it, or when the PC owner asks on the PC's page. Nobody is told to
 * install a development toolchain.
 */
export class UvProgram implements UvCommand {
  private constructor(
    private readonly configured: string,
    /** The person's own uv's `--version` banner, for the log; `null` when the configured one doesn't start. */
    readonly ownBanner: string | null,
    private readonly pinned: PinnedDownload | null,
    private readonly downloads: PinnedDownloads,
  ) {}

  /**
   * Looks for the configured uv once; a PC that has none gets the pinned one on demand,
   * through the running connector's one owner of pinned downloads.
   */
  static async find(input: { readonly configured: string; readonly pinned: PinnedDownload | null; readonly downloads: PinnedDownloads }): Promise<UvProgram> {
    return new UvProgram(input.configured, await bannerOf(input.configured), input.pinned, input.downloads);
  }

  /** The connector's one uv (BA12-04): the configured `[tool_runtimes.python] uv`, else the pinned release, for GTA and Python tools alike. */
  static ofConnector(python: PythonRuntimeConfiguration, dataDirectory: string, downloads: PinnedDownloads): Promise<UvProgram> {
    return UvProgram.find({ configured: python.uv, pinned: pinnedUvOf(dataDirectory), downloads });
  }

  /** The person's own uv's version as a run report names it; `null` when it doesn't start. */
  private get ownVersion(): string | null {
    return this.ownBanner === null ? null : uvVersionOf(this.ownBanner);
  }

  /** What tool runs report as their runtime before an environment exists; `null` when this PC can get no uv. */
  get runtimeVersion(): string | null {
    if (this.ownVersion !== null) return this.ownVersion;
    return this.pinned === null ? null : `uv ${this.pinned.version}`;
  }

  readiness(): UvReadiness {
    if (this.ownVersion !== null) return { kind: "ready", version: this.ownVersion };
    const pinned = this.pinned;
    if (pinned === null) return { kind: "unavailable" };
    if (pinnedProgramPath(pinned) !== null) return { kind: "ready", version: `uv ${pinned.version}` };
    const status = this.downloads.status(pinned);
    const version = `uv ${pinned.version}`;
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
    if (this.ownVersion !== null || pinned === null || pinnedProgramPath(pinned) !== null) return false;
    return this.downloads.start(pinned, () => undefined);
  }

  /** The uv to run: the person's own, or the pinned one, downloaded first if it isn't here. */
  async ensure(signal: AbortSignal): Promise<string> {
    if (this.ownVersion !== null) return this.configured;
    const pinned = this.pinned;
    if (pinned === null) throw new ToolSetupFailure("uv does not start on this PC, and DMW pins no uv for this system.", null, `uv (${this.configured}) does not start.`);
    const present = pinnedProgramPath(pinned);
    if (present !== null) return present;
    this.download();
    await untilAborted(this.downloads.ended(pinned), signal);
    const downloaded = pinnedProgramPath(pinned);
    if (downloaded === null) {
      throw new ToolSetupFailure(`uv ${pinned.version} could not be downloaded to this PC; the connector's log says why.`, null, this.downloads.status(pinned).problem ?? "unknown");
    }
    return downloaded;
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

function bannerOf(uv: string): Promise<string | null> {
  return new Promise((resolve) => {
    execFile(uv, ["--version"], { windowsHide: true, timeout: 10_000 }, (error, stdout) => {
      const banner = stdout.trim();
      resolve(error === null && banner !== "" ? banner : null);
    });
  });
}
