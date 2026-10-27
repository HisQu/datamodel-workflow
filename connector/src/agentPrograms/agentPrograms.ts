import { boundedOutput } from "../childProcess/boundedOutput.js";
import { findExecutable, resolveCommand } from "../childProcess/commandResolution.js";
import { childEnvironment, environmentValue } from "../childProcess/environment.js";
import { agentProgramOf, type AgentProgram } from "../config/agentCatalogue.js";
import type { AgentConfiguration } from "../config/generated/connectorConfiguration.js";

/** What the connector found of an agent's program (O-3); `version` is `null` when it printed none the connector can read. */
export type AgentProgramCheck =
  | { readonly kind: "missing"; readonly program: AgentProgram }
  | { readonly kind: "found"; readonly program: AgentProgram; readonly path: string; readonly version: string | null };

const versionTimeoutMilliseconds = 15_000;
const maximumVersionBytes = 4096;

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

/** Finds the agent's program and reads its version (`<command> --version`); `null` for an agent DMW knows no program of. */
export async function checkAgentProgram(agent: AgentConfiguration, environment?: NodeJS.ProcessEnv): Promise<AgentProgramCheck | null> {
  const program = agentProgramOf(agent);
  if (program === null) return null;
  const path = agentProgramPath(agent, environment);
  if (path === null) return { kind: "missing", program };
  return { kind: "found", program, path, version: await readVersion(path) };
}

async function readVersion(path: string): Promise<string | null> {
  const environment = childEnvironment({ kind: "agent", alsoPassed: [] });
  const found = resolveCommand([path, "--version"], environment);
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
