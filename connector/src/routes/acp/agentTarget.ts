import { createHash } from "node:crypto";
import os from "node:os";
import path from "node:path";

import type { AgentConfiguration } from "../../config/generated/connectorConfiguration.js";
import type { AgentSetupKind } from "../../protocol/messages.js";
import { adapterEnvironment, agentConfigurationFolder, agentCredentialFolder, resolveAdapter } from "./adapterLaunch.js";
import { credentialStoreOf, type CredentialStore } from "./agentAccount/credentialStore.js";

/**
 * What decides which login an agent uses, resolved once (plan C1-P1): the adapter and the
 * environment it starts with in a setup, the configuration folder that environment names, the
 * store the agent keeps that folder's login in, and the account scope. Sign-in, status, sign-out,
 * probe and turn all start the agent from it, so they never disagree about the login. Nothing of
 * it leaves the PC.
 */
export interface AgentTarget {
  readonly agentId: string;
  readonly setup: AgentSetupKind;
  readonly launchCommand: readonly string[];
  readonly environment: NodeJS.ProcessEnv;
  /** Where the agent keeps its settings in this setup; `null` for an agent DMW knows no folder of. */
  readonly configurationFolder: string | null;
  /**
   * Where it keeps its login: its configuration folder, except where the agent names another
   * (Claude Code's `CLAUDE_SECURESTORAGE_CONFIG_DIR`, qualification F27); `null` when DMW knows none.
   */
  readonly credentialFolder: string | null;
  readonly credentialStore: CredentialStore;
  /**
   * The login's identity on this PC, 32 hex digits: the agent's kind and its credential folder
   * (its home, for an agent DMW knows no folder of). Agent IDs that name one login share it; a
   * changed PATH never changes it.
   */
  readonly scopeKey: string;
}

export type AgentTargetResolution =
  | { readonly kind: "resolved"; readonly target: AgentTarget }
  | { readonly kind: "not_installed"; readonly reason: string };

/**
 * The target of `agentId` in exactly `setup`: a turn passes the setup that runs
 * (`effectiveAgentSetup`); an account operation refuses `extend` for an agent configured DMW-only
 * before it gets here; a status read may ask about the person's own login of such an agent (P9's
 * one-time profile check). Throws `AgentProfileError` for `dmw_only` without a profile variable.
 */
export function resolveAgentTarget(
  agentId: string,
  agent: AgentConfiguration,
  setup: AgentSetupKind,
  dataDirectory: string,
  connectorEnvironment?: NodeJS.ProcessEnv,
  homeFolder: string = os.homedir(),
): AgentTargetResolution {
  const adapter = resolveAdapter(agent, dataDirectory);
  if (adapter.kind === "not_installed") return { kind: "not_installed", reason: adapter.reason };
  // `adapterEnvironment` runs an agent configured DMW-only as `dmw_only` whatever is asked; here
  // the setup asked for is the one resolved.
  const runsAs: AgentConfiguration = setup === "extend" ? { ...agent, profile: "user" } : agent;
  const environment = adapterEnvironment(agentId, runsAs, dataDirectory, setup, connectorEnvironment);
  const configurationFolder = agentConfigurationFolder(agent, environment, homeFolder)?.path ?? null;
  const credentialFolder = agentCredentialFolder(agent, environment, homeFolder) ?? configurationFolder;
  return {
    kind: "resolved",
    target: {
      agentId,
      setup,
      launchCommand: adapter.launchCommand,
      environment,
      configurationFolder,
      credentialFolder,
      credentialStore: credentialStoreOf(agent, configurationFolder, credentialFolder),
      scopeKey: scopeKeyOf(agent, credentialFolder, homeFolder),
    },
  };
}

function scopeKeyOf(agent: AgentConfiguration, folder: string | null, homeFolder: string): string {
  const kind = agent.adapter ?? agent.command?.[0] ?? "";
  const place = comparablePath(folder ?? homeFolder);
  return createHash("sha256").update(JSON.stringify([kind, folder === null ? "home" : "folder", place])).digest("hex").slice(0, 32);
}

/** A path as this system compares it: resolved, and without case where names have none. */
function comparablePath(folder: string): string {
  const resolved = path.resolve(folder);
  return process.platform === "linux" ? resolved : resolved.toLowerCase();
}
