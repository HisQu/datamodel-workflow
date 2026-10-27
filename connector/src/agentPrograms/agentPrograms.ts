import fs from "node:fs";
import path from "node:path";

import { boundedOutput } from "../childProcess/boundedOutput.js";
import { findExecutable, resolveCommand } from "../childProcess/commandResolution.js";
import { childEnvironment, environmentValue } from "../childProcess/environment.js";
import { agentProgramOf, type AgentProgram } from "../config/agentCatalogue.js";
import type { AgentConfiguration } from "../config/generated/connectorConfiguration.js";

/**
 * Who updates the program (provider-updates report §4): `user` for the person's own install,
 * which DMW never changes or downgrades; `managed` for a copy in the connector's own
 * `agent-programs/` folder. There are none today (O-3); the folder is the seam for them.
 */
export type ProgramOwnership = "user" | "managed";

/**
 * The executable that will actually run: its real path (links resolved) and what changes when
 * it is replaced in place. A changed identity means the agent is discovered again.
 */
export interface ExecutableIdentity {
  readonly realPath: string;
  readonly size: number;
  readonly modifiedAt: string;
}

/** What the connector found of an agent's program (O-3); `version` is `null` when it printed none the connector can read. */
export type AgentProgramCheck =
  | { readonly kind: "missing"; readonly program: AgentProgram }
  | {
      readonly kind: "found";
      readonly program: AgentProgram;
      readonly path: string;
      readonly identity: ExecutableIdentity | null;
      readonly ownership: ProgramOwnership;
      readonly version: string | null;
    };

const versionTimeoutMilliseconds = 15_000;
const maximumVersionBytes = 4096;

/** Where DMW-managed copies of agent programs would live, below the connector's data folder. */
export function managedProgramsFolder(dataDirectory: string): string {
  return path.join(dataDirectory, "agent-programs");
}

/**
 * Where the agent's program is: the path the owner set in the agent's `env`, else the
 * command found on the `PATH` an agent gets (or `environment`'s, in tests). `null` for an
 * agent without a known program, or when none is found.
 */
export function agentProgramPath(agent: AgentConfiguration, environment?: NodeJS.ProcessEnv): string | null {
  const program = agentProgramOf(agent);
  if (program === null) return null;
  const configured = program.pathVariable === null ? undefined : environmentValue(agent.env ?? {}, program.pathVariable);
  return configured ?? findExecutable(program.command, environment ?? childEnvironment({ kind: "agent", alsoPassed: [] }), process.platform);
}

/** The identity of the file at `programPath`, or `null` when it can't be read. Only a stat: cheap enough to watch. */
export function executableIdentity(programPath: string): ExecutableIdentity | null {
  try {
    const realPath = fs.realpathSync(programPath);
    const stat = fs.statSync(realPath);
    return { realPath, size: stat.size, modifiedAt: stat.mtime.toISOString() };
  } catch {
    return null;
  }
}

/** One string that changes when the agent's program appears, goes, moves or is replaced. */
export function programFingerprint(agent: AgentConfiguration, environment?: NodeJS.ProcessEnv): string | null {
  if (agentProgramOf(agent) === null) return null;
  const programPath = agentProgramPath(agent, environment);
  if (programPath === null) return "missing";
  const identity = executableIdentity(programPath);
  return identity === null ? `unreadable ${programPath}` : `${identity.realPath} ${String(identity.size)} ${identity.modifiedAt}`;
}

/**
 * Finds the agent's program, its identity and its version (`<command> --version`); `null` for
 * an agent DMW knows no program of.
 */
export async function checkAgentProgram(agent: AgentConfiguration, dataDirectory: string, environment?: NodeJS.ProcessEnv): Promise<AgentProgramCheck | null> {
  const program = agentProgramOf(agent);
  if (program === null) return null;
  const programPath = agentProgramPath(agent, environment);
  if (programPath === null) return { kind: "missing", program };
  const identity = executableIdentity(programPath);
  const managed = identity !== null && isInside(identity.realPath, managedProgramsFolder(dataDirectory));
  return { kind: "found", program, path: programPath, identity, ownership: managed ? "managed" : "user", version: await readVersion(programPath) };
}

function isInside(file: string, folder: string): boolean {
  const relative = path.relative(path.resolve(folder), file);
  return relative !== "" && !relative.startsWith("..") && !path.isAbsolute(relative);
}

async function readVersion(programPath: string): Promise<string | null> {
  const environment = childEnvironment({ kind: "agent", alsoPassed: [] });
  const found = resolveCommand([programPath, "--version"], environment);
  if (found.kind === "not_found") return null;
  const output = await boundedOutput(
    { command: found.command, args: found.args, cwd: process.cwd(), environment, windowsVerbatimArguments: found.windowsVerbatimArguments },
    { timeoutMilliseconds: versionTimeoutMilliseconds, maximumBytes: maximumVersionBytes },
  );
  return output === null ? null : versionIn(output);
}

/** The first `major.minor.patch` in a program's version output, such as `2.1.311 (Claude Code)` or `codex-cli 0.164.0`. */
export function versionIn(output: string): string | null {
  return /\b(\d+\.\d+\.\d+)\b/.exec(output)?.[1] ?? null;
}

/**
 * The one line a person reads when the program is missing, with its official install page
 * (O-3); `null` otherwise. Its version is never flagged: newer versions are expected, and
 * what they can do is discovered at run time.
 */
export function agentProgramLine(check: AgentProgramCheck | null): string | null {
  if (check?.kind !== "missing") return null;
  return `${check.program.name} is not installed on this PC. Install it from ${check.program.installUrl}, then check again.`;
}
