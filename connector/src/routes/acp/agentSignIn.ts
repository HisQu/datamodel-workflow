import { spawn } from "node:child_process";
import os from "node:os";

import type { AuthMethod, InitializeResponse } from "@agentclientprotocol/sdk";

import { setEnvironmentValue } from "../../childProcess/environment.js";
import { killProcessTree, spawnProcessTree, waitForExit, type ProcessLaunch } from "../../childProcess/processTree.js";
import type { AgentConfiguration } from "../../config/generated/connectorConfiguration.js";
import type { AgentSetupKind } from "../../protocol/messages.js";
import { withTimeout } from "../../timing/timeouts.js";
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
  const announced: readonly AuthMethod[] = initialize.authMethods ?? [];
  for (const method of announced) {
    if ("type" in method) {
      return { kind: "program", id: method.id, name: method.name, args: method.args ?? [], env: method.env ?? {} };
    }
  }
  const agentMethod = announced.find((method) => !("type" in method) && !takesKey(method));
  return agentMethod === undefined ? null : { kind: "agent", id: agentMethod.id, name: agentMethod.name };
}

function takesKey(method: AuthMethod): boolean {
  const meta = method._meta ?? {};
  return Object.keys(meta).some((key) => /api[-_]?key/i.test(key)) || /api[-_ ]?key/i.test(`${method.id} ${method.name}`);
}

export type SignInOutcome =
  | { readonly kind: "finished"; readonly method: string }
  | { readonly kind: "failed"; readonly detail: string }
  | { readonly kind: "no_method"; readonly announced: readonly string[] };

export interface SignInOptions {
  readonly dataDirectory: string;
  readonly connectorVersion: string;
  readonly initializeTimeoutMilliseconds: number;
  /** How long the person has to finish the login in the browser. */
  readonly loginTimeoutMilliseconds: number;
  /** `terminal`: the login program shares the terminal (`agents login`); `background`: no window, for the local page and the tray. */
  readonly presentation: "terminal" | "background";
  readonly setup?: AgentSetupKind;
}

/**
 * Signs an agent in, in the folder its turns use: the dedicated profile's own folder unless
 * the agent uses the person's own setup. The connector never sees the credentials: the
 * agent's own program keeps them where it always does.
 */
export async function signInAgent(agentId: string, agent: AgentConfiguration, options: SignInOptions): Promise<SignInOutcome> {
  const adapter = resolveAdapter(agent);
  if (adapter.kind === "not_installed") return { kind: "failed", detail: adapter.reason };
  const setup = effectiveAgentSetup(agent, options.setup ?? "extend");
  const environment = adapterEnvironment(agentId, agent, options.dataDirectory, setup);
  const connection = await AcpAgentConnection.start(
    adapterLaunch(adapter.launchCommand, os.homedir(), environment),
    options.initializeTimeoutMilliseconds,
    options.connectorVersion,
    { signIn: true },
  );
  try {
    const method = signInMethodOf(connection.initializeResponse);
    if (method === null) {
      return { kind: "no_method", announced: (connection.initializeResponse.authMethods ?? []).map((announced) => announced.name) };
    }
    if (method.kind === "agent") {
      await withTimeout(connection.authenticate(method.id), options.loginTimeoutMilliseconds, () => new Error("the login was not finished in time"));
      return { kind: "finished", method: method.name };
    }
    await connection.terminate();
    const loginEnvironment = { ...environment };
    for (const [name, value] of Object.entries(method.env)) setEnvironmentValue(loginEnvironment, name, value);
    const launch = adapterLaunch([...adapter.launchCommand, ...method.args], os.homedir(), loginEnvironment);
    const exitCode = await runLoginProgram(launch, options);
    return exitCode === 0 ? { kind: "finished", method: method.name } : { kind: "failed", detail: `the login ended with exit code ${String(exitCode)}` };
  } catch (error) {
    return { kind: "failed", detail: error instanceof Error ? error.message : "the login failed" };
  } finally {
    await connection.terminate();
  }
}

/** The login program's exit code; in the background without a window, ended when the time is up. */
async function runLoginProgram(launch: ProcessLaunch, options: SignInOptions): Promise<number> {
  if (options.presentation === "terminal") {
    const login = spawn(launch.command, [...launch.args], {
      cwd: launch.cwd,
      stdio: "inherit",
      env: launch.environment,
      windowsVerbatimArguments: launch.windowsVerbatimArguments === true,
    });
    return await new Promise<number>((resolve) => {
      login.once("exit", (code) => { resolve(code ?? 1); });
      login.once("error", () => { resolve(1); });
    });
  }
  const login = spawnProcessTree(launch);
  // What a login prints (addresses, codes) is neither shown nor logged.
  login.stdout.resume();
  login.stderr.resume();
  const finished = await Promise.race([
    waitForExit(login).then(() => true),
    new Promise<false>((resolve) => setTimeout(() => { resolve(false); }, options.loginTimeoutMilliseconds).unref()),
  ]);
  if (!finished) {
    await killProcessTree(login);
    return 1;
  }
  return login.exitCode ?? 1;
}
