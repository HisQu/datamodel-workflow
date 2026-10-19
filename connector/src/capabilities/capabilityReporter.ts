import os from "node:os";

import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import type { AgentReport, ApiRouteReport, CapabilityReport, OfferedModel, ProfileReport } from "../protocol/messages.js";
import { createProblem, type ConnectorProblemCode } from "../protocol/problems.js";
import { protocolTimestamp } from "../protocol/identifiers.js";
import type { ApiKeyResolver } from "../secrets/apiKeyResolver.js";
import type { ChatClientFactory } from "../routes/api/apiTurnRoute.js";
import type { AgentObservations } from "./agentObservations.js";
import { probeAgent, refreshAgentModels, type AgentProbeOptions, type AgentProbeResult } from "./agentProbe.js";

interface ReportedProblem {
  readonly code: ConnectorProblemCode;
  readonly detail: string;
}

interface AgentState {
  probe: AgentProbeResult | null;
  /** A status learned later than the probe, such as a login request (CN-4). */
  observedStatus: { readonly status: Exclude<AgentReport["status"], "ready">; readonly detail: string } | null;
  models: readonly OfferedModel[];
  modelsObservedAt: string | null;
}

interface ApiRouteState {
  keyPresent: boolean;
  models: readonly OfferedModel[];
  modelsSource: ApiRouteReport["models_source"];
  modelsObservedAt: string | null;
  problem: ReportedProblem | null;
}

export interface CapabilityReporterDependencies {
  readonly configuration: ConnectorConfiguration;
  readonly connectorVersion: string;
  readonly probeOptions: AgentProbeOptions;
  readonly apiKeys: ApiKeyResolver;
  readonly createChatClient: ChatClientFactory;
  readonly providerRequestTimeoutMilliseconds: number;
}

/**
 * Discovers the configured agents and API routes and builds the capability report
 * (connector.md CN-4). Matching against step needs happens on the server.
 */
export class CapabilityReporter implements AgentObservations {
  private readonly agents = new Map<string, AgentState>();
  private readonly apiRoutes = new Map<string, ApiRouteState>();
  private readonly changeListeners: (() => void)[] = [];

  constructor(private readonly dependencies: CapabilityReporterDependencies) {}

  onChange(listener: () => void): void {
    this.changeListeners.push(listener);
  }

  agentIsReady(agentId: string): boolean {
    const state = this.agents.get(agentId);
    return state?.probe?.kind === "initialized" && state.observedStatus === null;
  }

  async discover(): Promise<void> {
    const { configuration } = this.dependencies;
    await Promise.all([
      ...Object.entries(configuration.agents).map(async ([agentId, agent]) => {
        if (agent === undefined) return;
        const previous = this.agents.get(agentId);
        this.agents.set(agentId, {
          probe: await probeAgent(agentId, agent, this.dependencies.probeOptions),
          observedStatus: null,
          models: previous?.models ?? [],
          modelsObservedAt: previous?.modelsObservedAt ?? null,
        });
      }),
      ...Object.keys(configuration.api_routes).map((routeId) => this.discoverApiRoute(routeId)),
    ]);
  }

  /** `capabilities.refresh`: one probe session per agent to observe its models. */
  async refreshModels(agentId: string | null): Promise<void> {
    const agentIds = agentId === null ? Object.keys(this.dependencies.configuration.agents) : [agentId];
    for (const id of agentIds) {
      const agent = this.dependencies.configuration.agents[id];
      if (agent === undefined) continue;
      const refreshed = await refreshAgentModels(id, agent, this.dependencies.probeOptions);
      if (refreshed.kind === "observed") {
        // A session opened, so an earlier login request or failure no longer holds.
        const state = this.agents.get(id);
        if (state !== undefined) state.observedStatus = null;
        this.observeModels(id, refreshed.models);
      }
      else if (refreshed.kind === "not_logged_in") this.observeStatus(id, "not_logged_in", "The agent asks for a login.");
      else this.observeStatus(id, "failed", refreshed.detail);
    }
    await Promise.all(Object.keys(this.dependencies.configuration.api_routes).map((routeId) => this.discoverApiRoute(routeId)));
    this.notifyChange();
  }

  observeModels(agentId: string, models: readonly OfferedModel[]): void {
    const state = this.agents.get(agentId);
    if (state === undefined || models.length === 0) return;
    const changed = JSON.stringify(state.models) !== JSON.stringify(models);
    state.models = models;
    state.modelsObservedAt = protocolTimestamp();
    if (changed) this.notifyChange();
  }

  observeStatus(agentId: string, status: Exclude<AgentReport["status"], "ready">, detail: string): void {
    const state = this.agents.get(agentId);
    if (state === undefined) return;
    state.observedStatus = { status, detail };
    this.notifyChange();
  }

  /** The report, with problems naming the message that will carry it. */
  buildReport(reportMessageId: string): CapabilityReport {
    const { configuration } = this.dependencies;
    return {
      connector_version: this.dependencies.connectorVersion,
      platform: { os: process.platform, arch: os.arch() },
      agents: Object.entries(configuration.agents).flatMap(([agentId, agent]) =>
        agent === undefined ? [] : [this.agentReport(agentId, agent.profile, reportMessageId)],
      ),
      api_routes: Object.entries(configuration.api_routes).flatMap(([routeId, route]) =>
        route === undefined ? [] : [this.apiRouteReport(routeId, route.base_url, reportMessageId)],
      ),
      permission_profiles: Object.entries(configuration.permission_profiles).flatMap(([name, profile]): ProfileReport[] =>
        profile === undefined
          ? []
          : [{
              name,
              has_workspace: profile.workspace !== "",
              read: profile.read,
              write: profile.write,
              execute: profile.execute,
              fetch: profile.fetch,
              skill_servers: [...profile.skill_servers],
            }],
      ),
      skill_servers: Object.keys(configuration.skill_servers),
      maximum_concurrent_turns: configuration.limits.maximum_concurrent_turns,
    };
  }

  private agentReport(agentId: string, profileKind: AgentReport["profile_kind"], reportMessageId: string): AgentReport {
    const state = this.agents.get(agentId);
    const probe = state?.probe ?? null;
    const initialized = probe?.kind === "initialized" ? probe : null;
    let status: AgentReport["status"] = "failed";
    let problem: ReportedProblem | null = { code: "agent_unavailable", detail: "The agent has not been probed yet." };
    if (state?.observedStatus) {
      status = state.observedStatus.status;
      problem = { code: "agent_unavailable", detail: state.observedStatus.detail };
    } else if (probe?.kind === "initialized") {
      status = "ready";
      problem = null;
    } else if (probe !== null) {
      status = probe.kind;
      problem = { code: "agent_unavailable", detail: probe.detail };
    }
    return {
      agent_id: agentId,
      status,
      problem: problem === null ? null : createProblem(problem.code, problem.detail, reportMessageId, { agent_id: agentId }),
      agent_info: initialized?.agentInfo ?? null,
      adapter: probe?.adapter ?? null,
      acp_protocol_version: initialized?.acpProtocolVersion ?? null,
      prompt_capabilities: initialized?.promptCapabilities ?? null,
      mcp_transports: initialized?.mcpTransports ?? null,
      models: [...(state?.models ?? [])],
      models_observed_at: state?.modelsObservedAt ?? null,
      profile_kind: profileKind,
    };
  }

  private apiRouteReport(routeId: string, baseUrl: string, reportMessageId: string): ApiRouteReport {
    const state = this.apiRoutes.get(routeId);
    return {
      route_id: routeId,
      status: state !== undefined && state.problem === null ? "ready" : "failed",
      problem:
        state === undefined
          ? createProblem("agent_unavailable", "The route has not been checked yet.", reportMessageId, { route_id: routeId })
          : state.problem === null
            ? null
            : createProblem(state.problem.code, state.problem.detail, reportMessageId, { route_id: routeId }),
      base_url_host: new URL(baseUrl).host,
      key_present: state?.keyPresent ?? false,
      models: [...(state?.models ?? [])],
      models_source: state?.modelsSource ?? "configured",
      models_observed_at: state?.modelsObservedAt ?? null,
    };
  }

  private async discoverApiRoute(routeId: string): Promise<void> {
    const route = this.dependencies.configuration.api_routes[routeId];
    if (route === undefined) return;
    const configured = route.models.map((modelId) => ({ model_id: modelId, display_name: modelId }));
    const state: ApiRouteState = {
      keyPresent: await this.dependencies.apiKeys.isApiKeyPresent(route.key),
      models: configured,
      modelsSource: "configured",
      modelsObservedAt: configured.length > 0 ? protocolTimestamp() : null,
      problem: null,
    };
    if (!state.keyPresent) {
      state.problem = { code: "agent_unavailable", detail: `The key ${route.key} is not in the keychain.` };
    } else if (configured.length === 0) {
      try {
        const apiKey = await this.dependencies.apiKeys.resolveApiKey(route.key);
        const modelIds = await this.dependencies
          .createChatClient(route.base_url, apiKey ?? "")
          .listModels(AbortSignal.timeout(this.dependencies.providerRequestTimeoutMilliseconds));
        state.models = modelIds.map((modelId) => ({ model_id: modelId, display_name: modelId }));
        state.modelsSource = "provider_list";
        state.modelsObservedAt = protocolTimestamp();
      } catch {
        state.problem = { code: "provider_request_failed", detail: "The provider's model list could not be read." };
      }
    }
    this.apiRoutes.set(routeId, state);
  }

  private notifyChange(): void {
    for (const listener of this.changeListeners) listener();
  }
}
