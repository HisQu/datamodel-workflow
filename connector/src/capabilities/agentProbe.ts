import fs from "node:fs";
import path from "node:path";

import type { SessionConfigOption } from "@agentclientprotocol/sdk";

import type { AgentConfiguration } from "../config/generated/connectorConfiguration.js";
import { AcpAgentConnection } from "../routes/acp/acpAgentConnection.js";
import { isAuthenticationRequired } from "../routes/acp/acpSessionOpener.js";
import { adapterLaunch, configuredSetupOf, resolveAdapter } from "../routes/acp/adapterLaunch.js";
import { resolveAgentTarget } from "../routes/acp/agentTarget.js";
import type { Logger } from "../logging/logger.js";
import { removeFolder, removeLeftoverFolders } from "../storage/folderRemoval.js";
import { withTimeout } from "../timing/timeouts.js";
import { initializeFacts } from "./facts/acpFacts.js";
import type { FoundFact } from "./facts/capabilityFacts.js";

/** What `initialize` told about an agent; never more (CN-4: health checks open no session). */
export type AgentProbeResult =
  | { readonly kind: "not_installed"; readonly detail: string; readonly adapter: AdapterFacts | null }
  | { readonly kind: "failed"; readonly detail: string; readonly adapter: AdapterFacts | null }
  | {
      readonly kind: "initialized";
      readonly adapter: AdapterFacts;
      readonly agentInfo: { readonly name: string; readonly title: string | null; readonly version: string | null } | null;
      readonly acpProtocolVersion: number;
      readonly promptCapabilities: { readonly image: boolean; readonly audio: boolean; readonly embedded_context: boolean };
      readonly mcpTransports: { readonly http: boolean; readonly sse: boolean; readonly stdio: boolean };
      readonly facts: readonly FoundFact[];
      readonly probedAt: string;
    };

export interface AdapterFacts {
  readonly package: string;
  readonly version: string | null;
}

export interface AgentProbeOptions {
  readonly dataDirectory: string;
  readonly connectorVersion: string;
  readonly initializeTimeoutMilliseconds: number;
  /** Where a probe folder that could not be removed is noted; the next probe or start removes it. */
  readonly logger?: Logger;
}

/**
 * Starts the adapter, calls ACP `initialize` only, and stops it. Like a turn, it starts the agent
 * from its target (`agentTarget.ts`), in the setup the agent is configured with.
 */
export async function probeAgent(agentId: string, agent: AgentConfiguration, options: AgentProbeOptions): Promise<AgentProbeResult> {
  const adapter = resolveAdapter(agent, options.dataDirectory);
  if (adapter.kind === "not_installed") return { kind: "not_installed", detail: adapter.reason, adapter: null };
  return await inProbeFolder<AgentProbeResult>(options, async (folder) => {
    let connection: AcpAgentConnection | null = null;
    try {
      connection = await AcpAgentConnection.start(
        adapterLaunch(adapter.launchCommand, folder, targetEnvironment(agentId, agent, options.dataDirectory)),
        options.initializeTimeoutMilliseconds,
        options.connectorVersion,
      );
      const response = connection.initializeResponse;
      const capabilities = response.agentCapabilities;
      return {
        kind: "initialized",
        adapter: adapter.adapter,
        agentInfo: response.agentInfo
          ? { name: response.agentInfo.name, title: response.agentInfo.title ?? null, version: response.agentInfo.version }
          : null,
        acpProtocolVersion: response.protocolVersion,
        promptCapabilities: {
          image: capabilities?.promptCapabilities?.image === true,
          audio: capabilities?.promptCapabilities?.audio === true,
          embedded_context: capabilities?.promptCapabilities?.embeddedContext === true,
        },
        mcpTransports: {
          http: capabilities?.mcpCapabilities?.http === true,
          sse: capabilities?.mcpCapabilities?.sse === true,
          // Every ACP agent supports stdio MCP servers.
          stdio: true,
        },
        facts: initializeFacts(response),
        probedAt: new Date().toISOString(),
      };
    } catch (error) {
      const isSpawnFailure = (error as NodeJS.ErrnoException).code === "ENOENT";
      return isSpawnFailure
        ? { kind: "not_installed", detail: "the adapter command was not found", adapter: adapter.adapter }
        : { kind: "failed", detail: "the adapter did not complete initialize", adapter: adapter.adapter };
    } finally {
      await connection?.terminate();
    }
  });
}

export type ModelRefreshResult =
  | { readonly kind: "observed"; readonly configOptions: readonly SessionConfigOption[] }
  | { readonly kind: "not_logged_in" }
  | { readonly kind: "failed"; readonly detail: string };

/**
 * The user's explicit refresh (`capabilities.refresh`, CN-4): one probe session with no
 * MCP servers in an empty folder, closed again without a prompt.
 */
export async function refreshAgentModels(agentId: string, agent: AgentConfiguration, options: AgentProbeOptions): Promise<ModelRefreshResult> {
  const adapter = resolveAdapter(agent, options.dataDirectory);
  if (adapter.kind === "not_installed") return { kind: "failed", detail: adapter.reason };
  return await inProbeFolder<ModelRefreshResult>(options, async (folder) => {
    let connection: AcpAgentConnection | null = null;
    try {
      connection = await AcpAgentConnection.start(
        adapterLaunch(adapter.launchCommand, folder, targetEnvironment(agentId, agent, options.dataDirectory)),
        options.initializeTimeoutMilliseconds,
        options.connectorVersion,
      );
      // Bounded like `initialize`: an adapter that never answers is terminated below.
      const deadline = options.initializeTimeoutMilliseconds;
      const session = await withTimeout(connection.newSession({ cwd: folder, mcpServers: [] }), deadline, () => new Error("session/new timed out"));
      await withTimeout(connection.closeSession(session.sessionId), deadline, () => new Error("session/close timed out")).catch(() => undefined);
      // An open session doesn't prove a login: an agent may open it signed out and refuse only
      // the turn. Where the agent reports its login itself, its answer decides (F86).
      if ((await connection.reportsNoLogin(deadline)) === true) return { kind: "not_logged_in" };
      return { kind: "observed", configOptions: session.configOptions ?? [] };
    } catch (error) {
      if (isAuthenticationRequired(error)) return { kind: "not_logged_in" };
      return { kind: "failed", detail: "the probe session could not be opened" };
    } finally {
      await connection?.terminate();
    }
  });
}

/** The environment the agent's target starts it with in its configured setup; throws as `adapterEnvironment` does. */
function targetEnvironment(agentId: string, agent: AgentConfiguration, dataDirectory: string): NodeJS.ProcessEnv {
  const resolved = resolveAgentTarget(agentId, agent, configuredSetupOf(agent), dataDirectory);
  if (resolved.kind === "not_installed") throw Object.assign(new Error(resolved.reason), { code: "ENOENT" });
  return resolved.target.environment;
}

/** Folders of probes still running, which a sweep for leftovers must not touch. */
const probeFoldersInUse = new Set<string>();

function probeFoldersDirectory(dataDirectory: string): string {
  return path.join(dataDirectory, "probe-folders");
}

/** Removes probe folders an earlier probe or connector run could not remove (F-1). */
export function removeLeftoverProbeFolders(dataDirectory: string): void {
  removeLeftoverFolders(probeFoldersDirectory(dataDirectory), probeFoldersInUse);
}

/**
 * Runs a probe in a fresh empty folder. The agent's process tree is ended inside `probe`;
 * on Windows its last processes can still hold the folder for a moment. A folder that
 * stays held is noted and left for the next probe or start: cleanup never fails a probe.
 */
async function inProbeFolder<T>(options: AgentProbeOptions, probe: (folder: string) => Promise<T>): Promise<T> {
  removeLeftoverProbeFolders(options.dataDirectory);
  const parent = probeFoldersDirectory(options.dataDirectory);
  fs.mkdirSync(parent, { recursive: true });
  const folder = fs.mkdtempSync(path.join(parent, "probe-"));
  probeFoldersInUse.add(folder);
  try {
    return await probe(folder);
  } finally {
    probeFoldersInUse.delete(folder);
    if (!(await removeFolder(folder))) options.logger?.log("warn", "probe_folder_left", { removed_at: "next_probe_or_start" });
  }
}
