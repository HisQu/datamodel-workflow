import fs from "node:fs";
import path from "node:path";

import type { SessionConfigOption } from "@agentclientprotocol/sdk";

import type { AgentConfiguration } from "../config/generated/connectorConfiguration.js";
import { AcpAgentConnection } from "../routes/acp/acpAgentConnection.js";
import { isAuthenticationRequired } from "../routes/acp/acpSessionOpener.js";
import { adapterEnvironment, adapterLaunch, resolveAdapter } from "../routes/acp/adapterLaunch.js";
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
}

/** Starts the adapter, calls ACP `initialize` only, and stops it. */
export async function probeAgent(agentId: string, agent: AgentConfiguration, options: AgentProbeOptions): Promise<AgentProbeResult> {
  const adapter = resolveAdapter(agent);
  if (adapter.kind === "not_installed") return { kind: "not_installed", detail: adapter.reason, adapter: null };
  const folder = probeFolder(options.dataDirectory);
  let connection: AcpAgentConnection | null = null;
  try {
    connection = await AcpAgentConnection.start(
      adapterLaunch(adapter.launchCommand, folder, adapterEnvironment(agentId, agent, options.dataDirectory)),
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
    fs.rmSync(folder, { recursive: true, force: true, maxRetries: 3 });
  }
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
  const adapter = resolveAdapter(agent);
  if (adapter.kind === "not_installed") return { kind: "failed", detail: adapter.reason };
  const folder = probeFolder(options.dataDirectory);
  let connection: AcpAgentConnection | null = null;
  try {
    connection = await AcpAgentConnection.start(
      adapterLaunch(adapter.launchCommand, folder, adapterEnvironment(agentId, agent, options.dataDirectory)),
      options.initializeTimeoutMilliseconds,
      options.connectorVersion,
    );
    const session = await connection.newSession({ cwd: folder, mcpServers: [] });
    await connection.closeSession(session.sessionId).catch(() => undefined);
    return { kind: "observed", configOptions: session.configOptions ?? [] };
  } catch (error) {
    if (isAuthenticationRequired(error)) return { kind: "not_logged_in" };
    return { kind: "failed", detail: "the probe session could not be opened" };
  } finally {
    await connection?.terminate();
    fs.rmSync(folder, { recursive: true, force: true, maxRetries: 3 });
  }
}

function probeFolder(dataDirectory: string): string {
  const parent = path.join(dataDirectory, "probe-folders");
  fs.mkdirSync(parent, { recursive: true });
  return fs.mkdtempSync(path.join(parent, "probe-"));
}
