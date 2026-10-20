import { execFile } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import { canonicalJsonText } from "../../protocol/canonicalJson.js";
import type { Logger } from "../../logging/logger.js";
import type { PythonRuntimeConfiguration } from "../../config/generated/connectorConfiguration.js";
import type { PythonScriptMetadata } from "./scriptMetadata.js";
import { localWheelConstraints } from "./localWheelSources.js";

/**
 * What an environment is made of: a tool's PEP 723 block, or the connector's own pinned
 * GTA (ADR-0020). `hashCheck: "verify"` is for a requirement pinned to a Git commit, which
 * has no distribution hash: its commit identifies it, and every other distribution's hash
 * is still checked. Tools always get `require`.
 */
export interface PythonEnvironmentSpecification extends PythonScriptMetadata {
  readonly hashCheck?: "require" | "verify";
}

/** The manager for one folder of environments, with the PC's `[tool_runtimes.python]` settings. */
export function pythonEnvironmentsOf(
  python: PythonRuntimeConfiguration,
  directory: string,
  logger: Logger,
  purpose: EnvironmentPurpose,
  findLinks: readonly string[] = python.find_links,
): PythonEnvironments {
  return new PythonEnvironments({
    purpose,
    uv: python.uv,
    pythonPreference: python.python_preference,
    findLinks: findLinks.map((folder) => path.resolve(folder)),
    installTimeoutMilliseconds: python.install_timeout_seconds * 1000,
    uvCacheDirectory: python.uv_cache_directory === "" ? null : path.resolve(python.uv_cache_directory),
    directory,
    logger,
  });
}

/**
 * Whose environments these are (security review H-2). `tools`: reviewed item tools, whose
 * every dependency comes as a binary wheel (`--only-binary :all:`), so no package's build
 * code runs outside the tool's limits, and uv gets no SSH agent or Git credentials;
 * first-party packages come prebuilt from `find_links` (`just tool-wheels`). `connector`:
 * the connector's own pinned GTA, installed from Git with the user's SSH.
 */
export type EnvironmentPurpose = "tools" | "connector";

/** How tool environments are installed on this PC (`[tool_runtimes.python]`). */
export interface PythonEnvironmentOptions {
  readonly purpose: EnvironmentPurpose;
  readonly uv: string;
  readonly pythonPreference: "only-managed" | "managed" | "system" | "only-system";
  /** Absolute folders of wheels, such as DMW's own converters. */
  readonly findLinks: readonly string[];
  readonly installTimeoutMilliseconds: number;
  /** `null`: uv's own default cache. */
  readonly uvCacheDirectory: string | null;
  /** Where the environments live: `<data folder>/tool-environments`. */
  readonly directory: string;
  readonly logger: Logger;
}

/** An installed environment, ready to run tools that declare the same block. */
export interface PythonEnvironment {
  readonly interpreter: string;
  /** From the environment's `pyvenv.cfg`, such as `3.13.3`. */
  readonly pythonVersion: string;
  /** `sha256:` of the lock file: every package, its version and its hashes. */
  readonly environmentDigest: string;
}

const readyFileName = "ready.json";
const lockFileName = "requirements.lock";
/** What uv and the connector's own Python processes need: paths, home, proxies. No keys, no credentials. */
const passedToPython = ["PATH", "PATHEXT", "SYSTEMROOT", "SystemRoot", "WINDIR", "COMSPEC", "HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "TMPDIR", "XDG_CACHE_HOME", "XDG_DATA_HOME", "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "http_proxy", "https_proxy", "no_proxy", "SSL_CERT_FILE", "SSL_CERT_DIR"];
/** Added only when uv installs the connector's own Git-pinned GTA: the SSH agent for Git. */
const passedForGitInstalls = ["SSH_AUTH_SOCK", "GIT_SSH", "GIT_SSH_COMMAND"];

/**
 * The connector's environment reduced to `passedToPython`, for uv and for the Python
 * processes the connector itself starts (GTA); `with_ssh` adds `passedForGitInstalls`, for
 * uv installing the connector's own Git-pinned environments. Tools get an empty one instead.
 */
export function pythonProcessEnvironment(gitCredentials: "none" | "with_ssh" = "none", connectorEnvironment: NodeJS.ProcessEnv = process.env): NodeJS.ProcessEnv {
  const names = gitCredentials === "with_ssh" ? [...passedToPython, ...passedForGitInstalls] : passedToPython;
  const environment: NodeJS.ProcessEnv = {};
  for (const name of names) if (connectorEnvironment[name] !== undefined) environment[name] = connectorEnvironment[name];
  return environment;
}

/**
 * A tool's environment that uv refused to install for a reason the tool's author can fix.
 * The message names packages only, never a local path, so it may go to the server.
 */
export class ToolEnvironmentRefused extends Error {
  override readonly name = "ToolEnvironmentRefused";
}

/** uv's resolver message for a wheel-only install, as a problem for the tool's author; `null` for any other failure. */
export function wheelOnlyRefusal(uvMessage: string): ToolEnvironmentRefused | null {
  const message = uvMessage.replace(/\s+/g, " ");
  const sourceOnly = /Because ([A-Za-z0-9][A-Za-z0-9._[\],-]*)==([A-Za-z0-9.+!_-]+) has no usable wheels/.exec(message);
  if (sourceOnly !== null) {
    return new ToolEnvironmentRefused(
      `The tool pins ${sourceOnly[1] ?? ""}==${sourceOnly[2] ?? ""}, which has no wheel for this PC. Tool environments install binary wheels only (security review H-2): pin a version with a wheel, or for a first-party package build it with \`just tool-wheels\`.`,
    );
  }
  const unknown = /Because ([A-Za-z0-9][A-Za-z0-9._[\],-]*) was not found in the package registry/.exec(message);
  if (unknown !== null) {
    return new ToolEnvironmentRefused(
      `The tool pins ${unknown[1] ?? ""}, which is neither on the package index nor among this PC's first-party wheels: for a first-party package run \`just tool-wheels\`, then try again.`,
    );
  }
  return null;
}

/**
 * Locked, cached Python environments for tools (processes.md P-2, P-6). One environment per
 * distinct script block (and installer setting), keyed by the digest of both, so tools
 * that declare the same dependencies share it and a changed block gets a new one. It is
 * made with uv in three steps: a virtual environment for the declared Python, a lock file
 * resolved under `exclude-newer` with every distribution's hash, and an install of exactly
 * that lock (`--require-hashes`, or `--verify-hashes` for a Git-pinned requirement,
 * compiled to bytecode). The lock's digest is the environment's identity in every run. An environment is complete only once `ready.json`
 * exists, so a crash during an install leaves nothing that is used.
 */
export class PythonEnvironments {
  private readonly installing = new Map<string, Promise<PythonEnvironment>>();

  constructor(private readonly options: PythonEnvironmentOptions) {}

  async ensure(metadata: PythonEnvironmentSpecification, signal: AbortSignal): Promise<PythonEnvironment> {
    const key = this.environmentKey(metadata);
    const folder = path.join(this.options.directory, key.slice(0, 32));
    const ready = readReady(folder);
    if (ready !== null) return ready;
    let pending = this.installing.get(key);
    if (pending === undefined) {
      pending = this.install(folder, metadata, signal).finally(() => this.installing.delete(key));
      this.installing.set(key, pending);
    }
    return pending;
  }

  private environmentKey(metadata: PythonEnvironmentSpecification): string {
    const { pythonPreference, findLinks } = this.options;
    const wheels = findLinks.map((directory) => ({ directory, files: wheelListing(directory) }));
    const declared = { format: "dmw-python-environment/2", purpose: this.options.purpose, platform: `${process.platform}-${process.arch}`, python_preference: pythonPreference, find_links: wheels, requires_python: metadata.requiresPython, dependencies: [...metadata.dependencies].sort(), exclude_newer: metadata.excludeNewer };
    return createHash("sha256").update(canonicalJsonText(declared)).digest("hex");
  }

  private async install(folder: string, metadata: PythonEnvironmentSpecification, signal: AbortSignal): Promise<PythonEnvironment> {
    const { logger } = this.options;
    const startedAt = Date.now();
    fs.rmSync(folder, { recursive: true, force: true, maxRetries: 3 });
    fs.mkdirSync(folder, { recursive: true });
    const venv = path.join(folder, "venv");
    const interpreter = process.platform === "win32" ? path.join(venv, "Scripts", "python.exe") : path.join(venv, "bin", "python");
    const findLinks = this.options.findLinks.flatMap((directory) => ["--find-links", directory]);
    const binaryOnly = this.options.purpose === "tools" ? ["--only-binary", ":all:"] : [];
    await this.uv(["venv", venv, "--python", metadata.requiresPython, "--python-preference", this.options.pythonPreference, "--no-project", "--no-config", "--quiet"], signal);
    const lockFile = path.join(folder, lockFileName);
    if (metadata.dependencies.length === 0) {
      fs.writeFileSync(lockFile, "", "utf8");
    } else {
      const requirementsFile = path.join(folder, "requirements.in");
      fs.writeFileSync(requirementsFile, `${metadata.dependencies.join("\n")}\n`, "utf8");
      const constraints: string[] = [];
      if (this.options.purpose === "tools") {
        const sourcesFile = path.join(folder, "local-wheels.txt");
        fs.writeFileSync(sourcesFile, localWheelConstraints(this.options.findLinks, metadata.dependencies), "utf8");
        constraints.push("--constraint", sourcesFile);
      }
      await this.uv(["pip", "compile", requirementsFile, "--output-file", lockFile, "--python", interpreter, "--generate-hashes", "--exclude-newer", metadata.excludeNewer, "--no-header", "--no-config", "--quiet", ...binaryOnly, ...findLinks, ...constraints], signal);
      const hashCheck = metadata.hashCheck === "verify" ? "--verify-hashes" : "--require-hashes";
      await this.uv(["pip", "sync", lockFile, "--python", interpreter, hashCheck, "--compile-bytecode", "--no-config", "--quiet", ...binaryOnly, ...findLinks], signal);
    }
    const environment: PythonEnvironment = {
      interpreter,
      pythonVersion: pythonVersionOf(venv),
      environmentDigest: `sha256:${createHash("sha256").update(fs.readFileSync(lockFile)).digest("hex")}`,
    };
    fs.writeFileSync(path.join(folder, readyFileName), JSON.stringify(environment), "utf8");
    logger.log("info", "tool_environment_installed", { packages: metadata.dependencies.length, python_version: environment.pythonVersion, environment_digest: environment.environmentDigest, duration_milliseconds: Date.now() - startedAt });
    return environment;
  }

  private uv(args: readonly string[], signal: AbortSignal): Promise<void> {
    const gitCredentials = this.options.purpose === "connector" ? "with_ssh" : "none";
    const environment: NodeJS.ProcessEnv = { ...pythonProcessEnvironment(gitCredentials), UV_NO_PROGRESS: "1" };
    if (this.options.uvCacheDirectory !== null) environment["UV_CACHE_DIR"] = this.options.uvCacheDirectory;
    return new Promise((resolve, reject) => {
      execFile(this.options.uv, [...args], { env: environment, signal, timeout: this.options.installTimeoutMilliseconds, windowsHide: true, maxBuffer: 16 * 1024 * 1024 }, (error, _stdout, stderr) => {
        if (error === null) {
          resolve();
          return;
        }
        const refusal = this.options.purpose === "tools" ? wheelOnlyRefusal(stderr) : null;
        reject(refusal ?? new Error(`uv ${args.slice(0, 2).join(" ")} failed: ${stderr.trim().slice(-2000) || error.message}`));
      });
    });
  }
}

function readReady(folder: string): PythonEnvironment | null {
  try {
    const ready = JSON.parse(fs.readFileSync(path.join(folder, readyFileName), "utf8")) as PythonEnvironment;
    return fs.existsSync(ready.interpreter) ? ready : null;
  } catch {
    return null;
  }
}

function pythonVersionOf(venv: string): string {
  const configuration = fs.readFileSync(path.join(venv, "pyvenv.cfg"), "utf8");
  const match = /^version(?:_info)?\s*=\s*(\d+\.\d+\.\d+)/m.exec(configuration);
  if (match?.[1] === undefined) throw new Error("The tool environment names no Python version.");
  return match[1];
}

/** Each wheel's name, size and time: a rebuilt wheel of the same version gets a new environment. */
function wheelListing(directory: string): readonly (readonly [string, number, number])[] {
  try {
    return fs
      .readdirSync(directory, { withFileTypes: true })
      .filter((entry) => entry.isFile())
      .map((entry) => {
        const stat = fs.statSync(path.join(directory, entry.name));
        return [entry.name, stat.size, Math.trunc(stat.mtimeMs)] as const;
      })
      .sort(([left], [right]) => left.localeCompare(right));
  } catch {
    return [];
  }
}
