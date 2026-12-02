import os from "node:os";

import type { AgentConfiguration } from "../../config/generated/connectorConfiguration.js";
import { AcpAgentConnection } from "./acpAgentConnection.js";
import { adapterEnvironment, adapterLaunch, effectiveAgentSetup, resolveAdapter } from "./adapterLaunch.js";

export type SignOutOutcome =
  | { readonly kind: "signed_out" }
  /** The agent announces no sign-out of its own; nothing was changed. */
  | { readonly kind: "no_method" }
  | { readonly kind: "failed"; readonly detail: string };

export interface SignOutOptions {
  readonly dataDirectory: string;
  readonly connectorVersion: string;
  readonly initializeTimeoutMilliseconds: number;
  /** How long the agent's own sign-out may take; it asks the person nothing. */
  readonly signOutTimeoutMilliseconds: number;
  /** Ends the sign-out early: the agent was turned off, or the connector stops. */
  readonly signal?: AbortSignal;
}

/**
 * Signs an agent out of the login its turns use, in the same folder its sign-in uses
 * (`signInAgent`): the dedicated profile's own folder, or the person's own setup for an
 * agent configured with it. The agent does it itself, through ACP `logout`, so it clears
 * its login wherever its program keeps it (a file, or the macOS keychain); the connector
 * never reads, removes or sees a credential. An agent without its own sign-out is left as
 * it is. The adapter and its processes end before this returns.
 */
export async function signOutAgent(agentId: string, agent: AgentConfiguration, options: SignOutOptions): Promise<SignOutOutcome> {
  const adapter = resolveAdapter(agent, options.dataDirectory);
  if (adapter.kind === "not_installed") return { kind: "failed", detail: adapter.reason };
  const environment = adapterEnvironment(agentId, agent, options.dataDirectory, effectiveAgentSetup(agent));
  let connection: AcpAgentConnection;
  try {
    connection = await AcpAgentConnection.start(adapterLaunch(adapter.launchCommand, os.homedir(), environment), options.initializeTimeoutMilliseconds, options.connectorVersion, {
      stopSignal: options.signal,
    });
  } catch (error) {
    return { kind: "failed", detail: error instanceof Error ? error.message : "the agent did not start" };
  }
  try {
    if (!connection.supportsLogout) return { kind: "no_method" };
    await connection.logout({ milliseconds: options.signOutTimeoutMilliseconds, stopSignal: options.signal });
    return { kind: "signed_out" };
  } catch (error) {
    return { kind: "failed", detail: error instanceof Error ? error.message : "the sign-out failed" };
  } finally {
    await connection.terminate();
  }
}
