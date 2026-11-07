import { spawn } from "node:child_process";
import os from "node:os";

import type { AuthMethod, InitializeResponse } from "@agentclientprotocol/sdk";

import { setEnvironmentValue } from "../../../childProcess/environment.js";
import { killProcessTree, spawnProcessTree, waitForExit, type PipedChildProcess, type ProcessLaunch } from "../../../childProcess/processTree.js";
import type { AgentConfiguration } from "../../../config/generated/connectorConfiguration.js";
import type { AgentSetupKind } from "../../../protocol/messages.js";
import type { AcpAgentConnection, UrlElicitation } from "../acpAgentConnection.js";
import { adapterLaunch, effectiveAgentSetup } from "../adapterLaunch.js";
import { resolveAgentTarget, type AgentTarget } from "../agentTarget.js";
import type { SignInRoute } from "./accountOperation.js";
import type { AccountChallenge } from "./accountPresentation.js";
import { addressIn, asksForPastedCode, codeIn, plainInstructions, safeAddress } from "./challengeText.js";
import { startTargetAdapter, type NativeStepOptions } from "./nativeAccount.js";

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

/**
 * The method for the `code` route: a login the agent runs only when the connector can show an
 * address it gives (announced only with URL elicitation offered, as Codex's device code), else
 * its own login program, whose address the connector reads; `null` when it has neither.
 */
export function codeRouteMethodOf(withoutChallenge: Pick<InitializeResponse, "authMethods">, withChallenge: Pick<InitializeResponse, "authMethods">): SignInMethod | null {
  const before = new Set((withoutChallenge.authMethods ?? []).map((method) => method.id));
  const shown = (withChallenge.authMethods ?? []).find((method) => !takesKey(method) && !("type" in method) && !before.has(method.id));
  if (shown !== undefined) return { kind: "agent", id: shown.id, name: shown.name };
  const method = signInMethodOf(withChallenge);
  return method?.kind === "program" ? method : null;
}

function takesKey(method: AuthMethod): boolean {
  const meta = method._meta ?? {};
  return Object.keys(meta).some((key) => /api[-_]?key/i.test(key)) || /api[-_ ]?key/i.test(`${method.id} ${method.name}`);
}

export type SignInOutcome =
  | { readonly kind: "finished"; readonly method: string }
  | { readonly kind: "failed"; readonly detail: string }
  | { readonly kind: "no_method"; readonly announced: readonly string[] }
  /** The adapter did not start or did not answer `initialize`. */
  | { readonly kind: "agent_failed"; readonly detail: string };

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

/** Where a background login's challenge goes, and where a code typed back from the provider's page comes from. */
export interface SignInPresentation {
  show(challenge: AccountChallenge | null): void;
  onCode(sink: (code: string) => void): void;
}

export interface TargetSignInOptions extends NativeStepOptions {
  readonly loginTimeoutMilliseconds: number;
  /**
   * `terminal`: the login program shares the terminal; a presentation: in the background, its
   * challenge shown there; `null`: in the background with nothing shown, the agent opening the
   * browser itself (the PC's page until P3 gives it a presentation).
   */
  readonly presentation: "terminal" | SignInPresentation | null;
  readonly route?: SignInRoute;
}

/**
 * Signs an agent in, in the folder its turns use: the dedicated profile's own folder unless
 * the agent uses the person's own setup. The connector never sees the credentials: the
 * agent's own program keeps them where it always does. A login ends when it is done, when its
 * time is up or when `signal` aborts; its processes end with it.
 */
export async function signInAgent(agentId: string, agent: AgentConfiguration, options: SignInOptions): Promise<SignInOutcome> {
  let target: AgentTarget;
  try {
    const resolved = resolveAgentTarget(agentId, agent, effectiveAgentSetup(agent, options.setup ?? "extend"), options.dataDirectory);
    if (resolved.kind === "not_installed") return { kind: "failed", detail: resolved.reason };
    target = resolved.target;
  } catch (error) {
    return { kind: "failed", detail: error instanceof Error ? error.message : "the agent can't be started" };
  }
  return await signInTarget(target, {
    connectorVersion: options.connectorVersion,
    initializeTimeoutMilliseconds: options.initializeTimeoutMilliseconds,
    loginTimeoutMilliseconds: options.loginTimeoutMilliseconds,
    signal: options.signal ?? new AbortController().signal,
    presentation: options.presentation === "terminal" ? "terminal" : null,
  });
}

/** Signs the target's agent in, as `signInAgent` describes. */
export async function signInTarget(target: AgentTarget, options: TargetSignInOptions): Promise<SignInOutcome> {
  const presentation = typeof options.presentation === "object" ? options.presentation : null;
  const codeRoute = presentation !== null && options.route === "code";
  let withoutChallenge: InitializeResponse | null = null;
  if (codeRoute) {
    const plain = await startTargetAdapter(target, options, { signIn: true });
    if (plain === null) return options.signal.aborted ? { kind: "failed", detail: endedDetail("cancelled") } : { kind: "agent_failed", detail: "the agent did not start" };
    withoutChallenge = plain.initializeResponse;
    await plain.terminate();
  }
  const elicitation = codeRoute ? urlElicitationTo(presentation, options.signal) : undefined;
  const connection = await startTargetAdapter(target, options, { signIn: true, ...(elicitation === undefined ? {} : { elicitation }) });
  if (connection === null) return options.signal.aborted ? { kind: "failed", detail: endedDetail("cancelled") } : { kind: "agent_failed", detail: "the agent did not start" };
  try {
    // Turned off while the agent started: no login begins.
    if (options.signal.aborted) return { kind: "failed", detail: endedDetail("cancelled") };
    const method = withoutChallenge === null ? signInMethodOf(connection.initializeResponse) : codeRouteMethodOf(withoutChallenge, connection.initializeResponse);
    if (method === null) {
      return { kind: "no_method", announced: (connection.initializeResponse.authMethods ?? []).map((announced) => announced.name) };
    }
    if (method.kind === "agent") return await signInByAgent(connection, method, options, presentation);
    await connection.terminate();
    const loginEnvironment = { ...target.environment };
    for (const [name, value] of Object.entries(method.env)) setEnvironmentValue(loginEnvironment, name, value);
    const launch = adapterLaunch([...target.launchCommand, ...method.args], os.homedir(), loginEnvironment);
    const outcome = await runLoginProgram(launch, options, presentation);
    if (typeof outcome !== "number") return { kind: "failed", detail: endedDetail(outcome) };
    return outcome === 0 ? { kind: "finished", method: method.name } : { kind: "failed", detail: `the login ended with exit code ${String(outcome)}` };
  } catch (error) {
    return { kind: "failed", detail: error instanceof Error ? error.message : "the login failed" };
  } finally {
    presentation?.show(null);
    await connection.terminate();
  }
}

async function signInByAgent(connection: AcpAgentConnection, method: Extract<SignInMethod, { kind: "agent" }>, options: TargetSignInOptions, presentation: SignInPresentation | null): Promise<SignInOutcome> {
  // The agent opens the provider's page itself; until its address comes as an elicitation, there is nothing to show but that it waits.
  presentation?.show({ kind: "provider_page", address: null, code: null, instructions: null, codeEntry: false });
  const ended = await untilEnded(connection.authenticate(method.id).then(() => "signed_in" as const), options);
  return ended === "signed_in" ? { kind: "finished", method: method.name } : { kind: "failed", detail: endedDetail(ended) };
}

/** The agent's URL elicitations, shown until the person cancels the login or the agent says it is complete. */
function urlElicitationTo(presentation: SignInPresentation, signal: AbortSignal): UrlElicitation {
  const open = new Map<string, () => void>();
  return {
    async open(request, requestSignal) {
      const address = safeAddress(request.url);
      if (address === null) return "decline";
      presentation.show({ kind: "provider_page", address, code: codeIn(request.message), instructions: plainInstructions(request.message), codeEntry: false });
      return await new Promise<"accept" | "cancel">((resolve) => {
        const cancel = () => { resolve("cancel"); };
        if (signal.aborted || requestSignal.aborted) cancel();
        signal.addEventListener("abort", cancel, { once: true });
        requestSignal.addEventListener("abort", cancel, { once: true });
        open.set(request.elicitationId, () => { resolve("accept"); });
      });
    },
    complete(elicitationId) {
      open.get(elicitationId)?.();
      open.delete(elicitationId);
    },
  };
}

type Ended = "timed_out" | "cancelled";

function endedDetail(ended: Ended): string {
  return ended === "timed_out" ? "the login was not finished in time" : "the login was cancelled";
}

/** `work`'s result, or why it was given up: its time ran out, or `signal` aborted. */
function untilEnded<T>(work: Promise<T>, options: Pick<TargetSignInOptions, "loginTimeoutMilliseconds" | "signal">): Promise<T | Ended> {
  // Given up or not, `work` settles later (its process is ended): never as an unhandled rejection.
  work.catch(() => undefined);
  if (options.signal.aborted) return Promise.resolve("cancelled");
  let timer: NodeJS.Timeout | undefined;
  let onAbort: (() => void) | undefined;
  const ended = new Promise<Ended>((resolve) => {
    timer = setTimeout(() => { resolve("timed_out"); }, options.loginTimeoutMilliseconds);
    timer.unref();
    onAbort = () => { resolve("cancelled"); };
    options.signal.addEventListener("abort", onAbort, { once: true });
  });
  return Promise.race([work, ended]).finally(() => {
    clearTimeout(timer);
    if (onAbort !== undefined) options.signal.removeEventListener("abort", onAbort);
  });
}

/** Output kept for reading a challenge: lines past this are drained unread. */
const maximumReadBytes = 64 * 1024;

/**
 * The login program's exit code, or why it was ended. In the terminal it shares the console;
 * in the background it has no window, and with a presentation its address and its request for a
 * pasted code are read from its output, which is otherwise neither shown nor logged.
 */
async function runLoginProgram(launch: ProcessLaunch, options: TargetSignInOptions, presentation: SignInPresentation | null): Promise<number | Ended> {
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
  if (presentation === null) {
    // What a login prints (addresses, codes) is neither shown nor logged.
    login.stdout.resume();
    login.stderr.resume();
  } else {
    readChallenge(login, presentation);
  }
  const outcome = await untilEnded(waitForExit(login).then(() => login.exitCode ?? 1), options);
  if (typeof outcome !== "number") await killProcessTree(login);
  return outcome;
}

/** Shows the login program's address and whether it waits for a pasted code; a code typed back goes to its input. */
function readChallenge(login: PipedChildProcess, presentation: SignInPresentation): void {
  let address: string | null = null;
  let codeEntry = false;
  let read = 0;
  let shown = "";
  const show = () => {
    // Only a change is shown again.
    if (shown === `${address ?? ""} ${String(codeEntry)}`) return;
    shown = `${address ?? ""} ${String(codeEntry)}`;
    presentation.show({ kind: "provider_page", address, code: null, instructions: null, codeEntry });
  };
  show();
  for (const stream of [login.stdout, login.stderr]) {
    let pending = "";
    stream.setEncoding("utf8");
    stream.on("data", (chunk: string) => {
      if (read > maximumReadBytes) return;
      read += chunk.length;
      pending += chunk;
      const lines = pending.split(/\r?\n/);
      pending = lines.pop() ?? "";
      // A prompt waits without a line end, so the unfinished line is read too.
      for (const line of [...lines, pending]) {
        const found = address === null ? addressIn(line) : null;
        if (found !== null) address = found;
        if (asksForPastedCode(line)) codeEntry = true;
      }
      if (pending.length > 4096) pending = "";
      show();
    });
  }
  presentation.onCode((code) => {
    if (codeEntry && login.stdin.writable) login.stdin.write(`${code}\n`);
  });
}
