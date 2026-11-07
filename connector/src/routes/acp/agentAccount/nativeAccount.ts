import os from "node:os";

import { withTimeout } from "../../../timing/timeouts.js";
import { AcpAgentConnection, type UrlElicitation } from "../acpAgentConnection.js";
import { adapterLaunch } from "../adapterLaunch.js";
import type { AgentTarget } from "../agentTarget.js";
import type { AuthStatusReport } from "./accountStatus.js";

/**
 * The agent's own account steps, each through its adapter started from the target, so each acts
 * on exactly the login the target's turns use (plan C1-P1): its status as it reports it
 * (`_auth/status_update`), its sign-out (ACP `logout`), and, in `agentSignIn.ts`, its sign-in.
 * Each ends its adapter and every process it started before it returns, and gives up when
 * `signal` aborts.
 */
export interface NativeStepOptions {
  readonly connectorVersion: string;
  readonly initializeTimeoutMilliseconds: number;
  readonly signal: AbortSignal;
}

/** How long the agent has to report its login after `initialize`; Claude's adapter gives its own status read 5 s. */
const statusReportMilliseconds = 20_000;
/** How long a sign-out may take; it is the agent's own, non-interactive one. */
const signOutMilliseconds = 60_000;

export type SignOutStep = { readonly kind: "signed_out" } | { readonly kind: "no_method" } | { readonly kind: "agent_failed" } | { readonly kind: "failed" };

/** The agent's adapter, started from the target in its home folder, or `null` when it did not start or `signal` aborted first. */
export async function startTargetAdapter(
  target: AgentTarget,
  options: NativeStepOptions,
  connectionOptions: { readonly signIn?: boolean; readonly elicitation?: UrlElicitation } = {},
): Promise<AcpAgentConnection | null> {
  if (options.signal.aborted) return null;
  const starting = AcpAgentConnection.start(adapterLaunch(target.launchCommand, os.homedir(), target.environment), options.initializeTimeoutMilliseconds, options.connectorVersion, connectionOptions);
  const started = await untilAborted(starting.catch(() => null), options.signal);
  // Given up while it started: it ends as soon as it has.
  if (started === "aborted") void starting.then((connection) => connection.terminate(), () => undefined);
  return started === "aborted" ? null : started;
}

/** What the agent said of the target's login: its report, or that it did not start, or reported nothing in time. */
export type NativeStatus = { readonly kind: "reported"; readonly report: AuthStatusReport } | { readonly kind: "not_started" } | { readonly kind: "not_reported" };

/** The agent's own report of the target's login, from a fresh adapter started from the target. */
export async function readAuthStatus(target: AgentTarget, options: NativeStepOptions): Promise<NativeStatus> {
  const connection = await startTargetAdapter(target, options);
  if (connection === null) return { kind: "not_started" };
  try {
    if (!connection.announcesAuthStatus) return { kind: "not_reported" };
    const report = await untilAborted(connection.firstAuthStatus(statusReportMilliseconds), options.signal);
    return report === "aborted" || report === null ? { kind: "not_reported" } : { kind: "reported", report };
  } finally {
    await connection.terminate();
  }
}

/** The agent's own sign-out of the target's login (ACP `logout`); its result is checked with `readAuthStatus` afterwards. */
export async function signOutTarget(target: AgentTarget, options: NativeStepOptions): Promise<SignOutStep> {
  const connection = await startTargetAdapter(target, options);
  if (connection === null) return { kind: options.signal.aborted ? "failed" : "agent_failed" };
  try {
    if (!connection.supportsLogout) return { kind: "no_method" };
    const done = await untilAborted(
      withTimeout(connection.logout(), signOutMilliseconds, () => new Error("The agent's sign-out did not end in time.")).then(() => true, () => false),
      options.signal,
    );
    return done === true ? { kind: "signed_out" } : { kind: "failed" };
  } finally {
    await connection.terminate();
  }
}

/** `work`'s result, or `"aborted"` once `signal` aborts first. */
export function untilAborted<T>(work: Promise<T>, signal: AbortSignal): Promise<T | "aborted"> {
  work.catch(() => undefined);
  if (signal.aborted) return Promise.resolve("aborted");
  let onAbort: (() => void) | undefined;
  const aborted = new Promise<"aborted">((resolve) => {
    onAbort = () => { resolve("aborted"); };
    signal.addEventListener("abort", onAbort, { once: true });
  });
  return Promise.race([work, aborted]).finally(() => {
    if (onAbort !== undefined) signal.removeEventListener("abort", onAbort);
  });
}
