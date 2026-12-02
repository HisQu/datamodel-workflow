import { execFile } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import { childEnvironment } from "../../childProcess/environment.js";
import { canonicalJsonText } from "../../protocol/canonicalJson.js";
import type { Logger } from "../../logging/logger.js";
import type { PythonRuntimeConfiguration } from "../../config/generated/connectorConfiguration.js";
import type { CarriedWheel } from "../../packaged/bundledFiles.js";
import type { ToolSetupCause } from "../toolRunTypes.js";
import type { PythonScriptMetadata } from "./scriptMetadata.js";
import { isFirstPartyPackage, localWheelConstraints } from "./localWheelSources.js";

/**
 * What an environment is made of: a tool's PEP 723 block, or the connector's own pinned
 * GTA (ADR-0020). `hashCheck: "verify"` is for a requirement pinned to a Git commit, which
 * has no distribution hash: its commit identifies it, and every other distribution's hash
 * is still checked. Tools always get `require`.
 */
export interface PythonEnvironmentSpecification extends PythonScriptMetadata {
  readonly hashCheck?: "require" | "verify";
}

/** The uv that installs environments, the connector's pinned one, fetched once an install needs it (`UvProgram`). */
export interface UvCommand {
  ensure(signal: AbortSignal): Promise<string>;
}

/**
 * The connector's uv, and where an environment's packages may come from besides the index;
 * the PC's settings by default.
 */
export interface EnvironmentSources {
  readonly uv: UvCommand;
  readonly findLinks?: readonly string[];
  readonly carriedWheels?: readonly CarriedWheel[];
}

/** The manager for one folder of environments, with the PC's `[tool_runtimes.python]` settings. */
export function pythonEnvironmentsOf(
  python: PythonRuntimeConfiguration,
  directory: string,
  logger: Logger,
  purpose: EnvironmentPurpose,
  sources: EnvironmentSources,
): PythonEnvironments {
  return new PythonEnvironments({
    purpose,
    uv: sources.uv,
    pythonPreference: python.python_preference,
    findLinks: (sources.findLinks ?? python.find_links).map((folder) => path.resolve(folder)),
    carriedWheels: sources.carriedWheels ?? [],
    torchBackend: python.torch_backend,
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
 * first-party packages come prebuilt: carried by a release, or from `find_links` (`just
 * tool-wheels`). `connector`:
 * the connector's own pinned GTA, installed from Git with the user's SSH.
 */
export type EnvironmentPurpose = "tools" | "connector";

/** How tool environments are installed on this PC (`[tool_runtimes.python]`). */
export interface PythonEnvironmentOptions {
  readonly purpose: EnvironmentPurpose;
  readonly uv: UvCommand;
  readonly pythonPreference: "only-managed" | "managed" | "system" | "only-system";
  /** Absolute folders of wheels, such as DMW's own converters. */
  readonly findLinks: readonly string[];
  /** The reviewed first-party wheels a packaged connector carries, each pinned to the carried bytes' digest. */
  readonly carriedWheels?: readonly CarriedWheel[];
  /** uv's `--torch-backend` for tool environments: `auto` takes PyTorch's build for this PC's card, `cpu` opts out (GPU-1). */
  readonly torchBackend: PythonRuntimeConfiguration["torch_backend"];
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

/**
 * A tool's environment that could not be set up, in DMW's words: the message names packages
 * only, never a local path or a program's own text, so it may go to the server. `setupCause`
 * (the Run's `details.reason`) is the cause the connector recognised in uv's message, if any.
 */
export class ToolSetupFailure extends Error {
  override readonly name = "ToolSetupFailure";

  constructor(message: string, readonly setupCause: ToolSetupCause | null, /** uv's own words, for the PC's log only. */ readonly uvMessage: string) {
    super(message);
  }
}

const packageName = "[A-Za-z0-9][A-Za-z0-9._-]*";
/** uv's transport failures: an index, a wheel or a Python download it could not reach. */
const networkFailure = /error sending request|dns error|tcp connect error|failed to lookup address|Request failed after \d+ retr|operation timed out|connection (?:refused|reset|closed)/i;

/**
 * The cause of a failed uv run for a tool, from uv's message and the tool's pinned dependencies:
 * a pin the author fixes, a first-party package this connector carries no wheel of (reserved
 * from the index as `name>=0,<0`, `localWheelConstraints`), or the network; `null` for any other.
 * The message names a package only as the tool declares it, a checked field: a name uv's text
 * gives that the tool does not declare (a package another one needs) goes unnamed (D-4).
 */
export function setupFailureOf(uvMessage: string, dependencies: readonly string[]): ToolSetupFailure | null {
  const message = uvMessage.replace(/\s+/g, " ");
  const declared = (name: string | undefined) => {
    const found = name === undefined ? undefined : dependencies.find((dependency) => normalizedName(dependency.split(/[[=<>!~ ;]/)[0] ?? "") === normalizedName(name));
    return found === undefined ? null : { name: found.split(/[[=<>!~ ;]/)[0] ?? "", version: found.split("==")[1]?.trim() ?? null };
  };
  const sourceOnly = declared(/Because ([A-Za-z0-9][A-Za-z0-9._[\],-]*)==[A-Za-z0-9.+!_-]+ has no usable wheels/.exec(message)?.[1]?.replace(/\[.*$/, ""));
  if (sourceOnly !== null || /has no usable wheels/.test(message)) {
    const pinned = sourceOnly === null ? "a package the tool needs" : `${sourceOnly.name}==${sourceOnly.version ?? ""}`;
    return new ToolSetupFailure(
      `The tool pins ${pinned}, which has no wheel for this PC. Tool environments install binary wheels only (security review H-2): pin a version with a wheel, or for a first-party package build it with \`just tool-wheels\`.`,
      "tool_pin",
      uvMessage,
    );
  }
  const unknownName = /Because ([A-Za-z0-9][A-Za-z0-9._[\],-]*) was not found in the package registry/.exec(message)?.[1];
  if (unknownName !== undefined) {
    const unknown = declared(unknownName.replace(/\[.*$/, ""));
    return new ToolSetupFailure(
      `The tool pins ${unknown === null ? "a package" : unknown.name}, which is neither on the package index nor among this PC's first-party wheels: for a first-party package run \`just tool-wheels\`, then try again.`,
      "tool_pin",
      uvMessage,
    );
  }
  // uv 0.9 writes the reserved name's empty range as `name ∅`, others as both bounds.
  const reserved = new RegExp(`you require (${packageName}) ∅|\\b(${packageName})<0 and \\2>=0`).exec(message);
  if (reserved !== null) {
    const name = reserved[1] ?? reserved[2] ?? "";
    const pin = declared(name);
    // A first-party name is DMW's own list, so a checked field too, where the tool needs it through another package.
    const unpinned = isFirstPartyPackage(name) ? `${name}, which the tool needs` : "a first-party package the tool needs";
    const needed = pin === null ? unpinned : pin.version === null ? `${pin.name}, which the tool needs` : `${pin.name} ${pin.version}, which the tool pins`;
    return new ToolSetupFailure(
      `This DMW Connector does not carry ${needed}. A connector release carries it; until then the PC's owner can name a folder with its reviewed wheel in \`[tool_runtimes.python] find_links\`.`,
      "package_not_carried",
      uvMessage,
    );
  }
  if (networkFailure.test(message)) return new ToolSetupFailure("uv could not reach a package source over the network.", "network", uvMessage);
  return null;
}

/** Each uv step of a tool's setup, as the Run names it when uv's words name no known cause. */
const setupSteps = {
  venv: { failed: "uv could not make the tool's Python environment on this PC.", doing: "making the tool's Python environment" },
  compile: { failed: "uv could not resolve the packages the tool pins.", doing: "resolving the tool's packages" },
  sync: { failed: "uv could not install the packages the tool pins.", doing: "installing the tool's packages" },
} as const;

/**
 * A failed uv step for a tool whose message `setupFailureOf` knows no cause in: the Run is told
 * which step failed, or that it ran past this PC's limit, never uv's words (D-4, #207).
 */
export function unrecognisedSetupFailure(uvArguments: readonly string[], timedOutAfterSeconds: number | null, uvMessage: string): ToolSetupFailure {
  const step = setupSteps[uvArguments[0] === "venv" ? "venv" : uvArguments[1] === "compile" ? "compile" : "sync"];
  const message = timedOutAfterSeconds === null
    ? step.failed
    : `uv did not finish ${step.doing} within ${String(timedOutAfterSeconds)} s, this PC's limit (\`[tool_runtimes.python] install_timeout_seconds\`).`;
  return new ToolSetupFailure(message, null, uvMessage);
}

function normalizedName(name: string): string {
  return name.toLowerCase().replaceAll(/[-_.]+/g, "-");
}

/** The files one environment's lock is resolved from and into. */
export interface LockFiles {
  readonly requirements: string;
  readonly lock: string;
  readonly interpreter: string;
  /**
   * `--constraint` files (a tool's first-party wheels), named relative to the environment's
   * folder, which uv runs in: uv 0.9 splits a constraint's path at spaces, and a person's
   * profile folder may hold one ("C:\Users\First Last").
   */
  readonly constraints: readonly string[];
}

/**
 * uv's resolve of an environment's lock and its install of exactly that lock. Tools get binary
 * wheels only (security review H-2) and PyTorch's packages for this PC's card from PyTorch's own
 * index (`torch_backend`, GPU-1); every other package still comes from the package index or
 * `find_links`, and every hash is checked as before.
 */
export function lockCommands(
  options: Pick<PythonEnvironmentOptions, "purpose" | "findLinks" | "torchBackend">,
  metadata: PythonEnvironmentSpecification,
  files: LockFiles,
): { readonly compile: readonly string[]; readonly sync: readonly string[] } {
  const tools = options.purpose === "tools";
  const binaryOnly = tools ? ["--only-binary", ":all:"] : [];
  const torch = tools ? ["--torch-backend", options.torchBackend] : [];
  const findLinks = options.findLinks.flatMap((directory) => ["--find-links", directory]);
  const constraints = files.constraints.flatMap((file) => ["--constraint", file]);
  const hashCheck = metadata.hashCheck === "verify" ? "--verify-hashes" : "--require-hashes";
  return {
    compile: ["pip", "compile", files.requirements, "--output-file", files.lock, "--python", files.interpreter, "--generate-hashes", "--exclude-newer", metadata.excludeNewer, "--no-header", "--no-config", "--quiet", ...binaryOnly, ...torch, ...findLinks, ...constraints],
    sync: ["pip", "sync", files.lock, "--python", files.interpreter, hashCheck, "--compile-bytecode", "--no-config", "--quiet", ...binaryOnly, ...torch, ...findLinks],
  };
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
    const folder = this.folderOfKey(key);
    const ready = readReady(folder);
    if (ready !== null) return ready;
    let pending = this.installing.get(key);
    if (pending === undefined) {
      pending = this.install(folder, metadata, signal).finally(() => this.installing.delete(key));
      this.installing.set(key, pending);
    }
    return pending;
  }

  /** Where the environment of this block, with this PC's installer settings, lives. */
  folderOf(metadata: PythonEnvironmentSpecification): string {
    return this.folderOfKey(this.environmentKey(metadata));
  }

  private folderOfKey(key: string): string {
    return path.join(this.options.directory, key.slice(0, 32));
  }

  private environmentKey(metadata: PythonEnvironmentSpecification): string {
    const { pythonPreference, findLinks, purpose, torchBackend } = this.options;
    const wheels = findLinks.map((directory) => ({ directory, files: wheelListing(directory) }));
    const carried = (this.options.carriedWheels ?? []).map((wheel) => [path.basename(wheel.file), wheel.sha256]);
    // The backend is part of a tool environment: one made for the CPU is not reused for the card (GPU-1).
    const declared = { format: "dmw-python-environment/2", purpose, platform: `${process.platform}-${process.arch}`, python_preference: pythonPreference, find_links: wheels, ...(carried.length === 0 ? {} : { carried_wheels: carried }), ...(purpose === "tools" ? { torch_backend: torchBackend } : {}), requires_python: metadata.requiresPython, dependencies: [...metadata.dependencies].sort(), exclude_newer: metadata.excludeNewer };
    return createHash("sha256").update(canonicalJsonText(declared)).digest("hex");
  }

  private async install(folder: string, metadata: PythonEnvironmentSpecification, signal: AbortSignal): Promise<PythonEnvironment> {
    const { logger } = this.options;
    const uv = await this.options.uv.ensure(signal);
    const startedAt = Date.now();
    fs.rmSync(folder, { recursive: true, force: true, maxRetries: 3 });
    fs.mkdirSync(folder, { recursive: true });
    const venv = path.join(folder, "venv");
    const interpreter = process.platform === "win32" ? path.join(venv, "Scripts", "python.exe") : path.join(venv, "bin", "python");
    await this.uv(uv, ["venv", venv, "--python", metadata.requiresPython, "--python-preference", this.options.pythonPreference, "--no-project", "--no-config", "--quiet"], signal);
    const lockFile = path.join(folder, lockFileName);
    if (metadata.dependencies.length === 0) {
      fs.writeFileSync(lockFile, "", "utf8");
    } else {
      const requirementsFile = path.join(folder, "requirements.in");
      fs.writeFileSync(requirementsFile, `${metadata.dependencies.join("\n")}\n`, "utf8");
      const constraints: string[] = [];
      if (this.options.purpose === "tools") {
        const sourcesName = "local-wheels.txt";
        fs.writeFileSync(path.join(folder, sourcesName), localWheelConstraints(this.options.findLinks, this.options.carriedWheels ?? [], metadata.dependencies), "utf8");
        constraints.push(sourcesName);
      }
      const commands = lockCommands(this.options, metadata, { requirements: requirementsFile, lock: lockFile, interpreter, constraints });
      await this.uv(uv, commands.compile, signal, metadata.dependencies, folder);
      await this.uv(uv, commands.sync, signal, metadata.dependencies, folder);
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

  private uv(uv: string, args: readonly string[], signal: AbortSignal, dependencies: readonly string[] = [], workingDirectory?: string): Promise<void> {
    // Only the connector's own Git-pinned environments get the SSH agent; tools never do.
    const environment = childEnvironment(
      { kind: "uv", gitOverSsh: this.options.purpose === "connector" },
      { UV_NO_PROGRESS: "1", ...(this.options.uvCacheDirectory === null ? {} : { UV_CACHE_DIR: this.options.uvCacheDirectory }) },
    );
    return new Promise((resolve, reject) => {
      execFile(uv, [...args], { env: environment, cwd: workingDirectory, signal, timeout: this.options.installTimeoutMilliseconds, windowsHide: true, maxBuffer: 16 * 1024 * 1024 }, (error, _stdout, stderr) => {
        if (error === null) {
          resolve();
          return;
        }
        const uvMessage = stderr.trim().slice(-2000) || error.message;
        if (this.options.purpose !== "tools") {
          reject(new Error(`uv ${args.slice(0, 2).join(" ")} failed: ${uvMessage}`));
          return;
        }
        // execFile's own timeout kills uv; a stop the caller asked for is not the PC's limit.
        const timedOut = error.killed === true && !signal.aborted ? this.options.installTimeoutMilliseconds / 1000 : null;
        reject((timedOut === null ? setupFailureOf(stderr, dependencies) : null) ?? unrecognisedSetupFailure(args, timedOut, uvMessage));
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

/**
 * The environment's Python version from its `pyvenv.cfg`: `version` (Python's venv) or
 * `version_info` (uv, virtualenv), with two components (uv 0.12: `3.13`) or more.
 */
export function pythonVersionOf(venv: string): string {
  const configuration = fs.readFileSync(path.join(venv, "pyvenv.cfg"), "utf8");
  const match = /^version(?:_info)?\s*=\s*(\d+\.\d+(?:\.\d+)?)/m.exec(configuration);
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
