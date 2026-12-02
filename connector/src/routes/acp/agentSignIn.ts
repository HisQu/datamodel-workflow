import { spawn } from "node:child_process";
import os from "node:os";

import type { AuthMethod, InitializeResponse } from "@agentclientprotocol/sdk";

import { setEnvironmentValue } from "../../childProcess/environment.js";
import { killProcessTree, spawnProcessTree, waitForExit, type ProcessLaunch } from "../../childProcess/processTree.js";
import type { AgentConfiguration } from "../../config/generated/connectorConfiguration.js";
import type { AgentSetupKind } from "../../protocol/messages.js";
import { AcpAgentConnection } from "./acpAgentConnection.js";
import { adapterEnvironment, adapterLaunch, effectiveAgentSetup, resolveAdapter } from "./adapterLaunch.js";

/**
 * How an agent signs in, as it announces in ACP `initialize` (CN-3): its own login program
 * (a `terminal` method, such as Claude Code's `auth login`, which signs in through the
 * browser), or a login the agent runs itself on `authenticate` (such as Codex's ChatGPT
 * login). A method that takes a key is never chosen: keys are not DMW's to pass (CN-9).
 */
export type SignInMethod =
  | { readonly kind: "program"; readonly id: string; readonly name: string; readonly args: readonly string[]; readonly env: Readonly<Record<string, string>> }
  | { readonly kind: "agent"; readonly id: string; readonly name: string };

export function signInMethodOf(initialize: Pick<InitializeResponse, "authMethods">): SignInMethod | null {
  const announced = (initialize.authMethods ?? []).filter((method) => !takesKey(method));
  for (const method of announced) {
    if ("type" in method) {
      return { kind: "program", id: method.id, name: method.name, args: method.args ?? [], env: method.env ?? {} };
    }
  }
  const agentMethod = announced.find((method) => !("type" in method));
  return agentMethod === undefined ? null : { kind: "agent", id: agentMethod.id, name: agentMethod.name };
}

function takesKey(method: AuthMethod): boolean {
  const meta = method._meta ?? {};
  return Object.keys(meta).some((key) => /api[-_]?key/i.test(key)) || /api[-_ ]?key/i.test(`${method.id} ${method.name}`);
}

export type SignInOutcome =
  | { readonly kind: "finished"; readonly method: string }
  /** `cause`: its time for the browser ran out, it was ended early (`signal`), or it failed. */
  | { readonly kind: "failed"; readonly cause: Ended | "error"; readonly detail: string }
  | { readonly kind: "no_method"; readonly announced: readonly string[] };

export interface SignInOptions {
  readonly dataDirectory: string;
  readonly connectorVersion: string;
  readonly initializeTimeoutMilliseconds: number;
  /** How long the person has to finish the login in the browser; then the login ends. */
  readonly loginTimeoutMilliseconds: number;
  /** `terminal`: the login program shares the terminal (`agents login`); `background`: no window, for the local page and the tray. */
  readonly presentation: "terminal" | "background";
  readonly setup?: AgentSetupKind;
  /** Ends the login early: the agent was turned off, or the connector stops. */
  readonly signal?: AbortSignal;
}

/**
 * Signs an agent in, in the folder its turns use: the dedicated profile's own folder unless
 * the agent uses the person's own setup. The connector never sees the credentials: the
 * agent's own program keeps them where it always does. A login ends when it is done, when its
 * time is up or when `signal` aborts; its processes end with it.
 */
export async function signInAgent(agentId: string, agent: AgentConfiguration, options: SignInOptions): Promise<SignInOutcome> {
  const adapter = resolveAdapter(agent, options.dataDirectory);
  if (adapter.kind === "not_installed") return { kind: "failed", cause: "error", detail: adapter.reason };
  const setup = effectiveAgentSetup(agent, options.setup ?? "extend");
  const environment = adapterEnvironment(agentId, agent, options.dataDirectory, setup);
  const connection = await AcpAgentConnection.start(
    adapterLaunch(adapter.launchCommand, os.homedir(), environment),
    options.initializeTimeoutMilliseconds,
    options.connectorVersion,
    { signIn: true },
  );
  try {
    // Turned off while the agent started: no login begins.
    if (options.signal?.aborted === true) return endedOutcome("cancelled");
    const method = signInMethodOf(connection.initializeResponse);
    if (method === null) {
      return { kind: "no_method", announced: (connection.initializeResponse.authMethods ?? []).map((announced) => announced.name) };
    }
    if (method.kind === "agent") {
      const ended = await untilEnded(connection.authenticate(method.id).then(() => "signed_in" as const), options);
      return ended === "signed_in" ? { kind: "finished", method: method.name } : endedOutcome(ended);
    }
    await connection.terminate();
    const loginEnvironment = { ...environment };
    for (const [name, value] of Object.entries(method.env)) setEnvironmentValue(loginEnvironment, name, value);
    const launch = adapterLaunch([...adapter.launchCommand, ...method.args], os.homedir(), loginEnvironment);
    const outcome = await runLoginProgram(launch, options);
    if (typeof outcome !== "number") return endedOutcome(outcome);
    return outcome === 0 ? { kind: "finished", method: method.name } : { kind: "failed", cause: "error", detail: `the login ended with exit code ${String(outcome)}` };
  } catch (error) {
    return { kind: "failed", cause: "error", detail: error instanceof Error ? error.message : "the login failed" };
  } finally {
    await connection.terminate();
  }
}

type Ended = "timed_out" | "cancelled";

function endedOutcome(ended: Ended): SignInOutcome {
  return { kind: "failed", cause: ended, detail: ended === "timed_out" ? "the login was not finished in time" : "the login was cancelled" };
}

/** `work`'s result, or why it was given up: its time ran out, or `signal` aborted. */
function untilEnded<T>(work: Promise<T>, options: Pick<SignInOptions, "loginTimeoutMilliseconds" | "signal">): Promise<T | Ended> {
  // Given up or not, `work` settles later (its process is ended): never as an unhandled rejection.
  work.catch(() => undefined);
  if (options.signal?.aborted === true) return Promise.resolve("cancelled");
  let timer: NodeJS.Timeout | undefined;
  let onAbort: (() => void) | undefined;
  const ended = new Promise<Ended>((resolve) => {
    timer = setTimeout(() => { resolve("timed_out"); }, options.loginTimeoutMilliseconds);
    timer.unref();
    onAbort = () => { resolve("cancelled"); };
    options.signal?.addEventListener("abort", onAbort, { once: true });
  });
  return Promise.race([work, ended]).finally(() => {
    clearTimeout(timer);
    if (onAbort !== undefined) options.signal?.removeEventListener("abort", onAbort);
  });
}

/** The login program's exit code, or why it was ended; in the background it has no window. */
async function runLoginProgram(launch: ProcessLaunch, options: SignInOptions): Promise<number | Ended> {
  if (options.presentation === "terminal") {
    const login = spawn(launch.command, [...launch.args], {
      cwd: launch.cwd,
      stdio: "inherit",
      env: launch.environment,
      windowsVerbatimArguments: launch.windowsVerbatimArguments === true,
    });
    const exited = new Promise<number>((resolve) => {
      login.once("exit", (code) => { resolve(code ?? 1); });
      login.once("error", () => { resolve(1); });
    });
    const outcome = await untilEnded(exited, options);
    if (typeof outcome !== "number") await killProcessTree(login);
    return outcome;
  }
  const login = spawnProcessTree(launch);
  // What a login prints (addresses, codes) is neither shown nor logged.
  login.stdout.resume();
  login.stderr.resume();
  const outcome = await untilEnded(waitForExit(login).then(() => login.exitCode ?? 1), options);
  if (typeof outcome !== "number") await killProcessTree(login);
  return outcome;
}
