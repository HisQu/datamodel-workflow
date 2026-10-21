import os from "node:os";

import type { SessionConfigOption } from "@agentclientprotocol/sdk";

import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import type { AgentReport, CapabilityFact, CapabilityReport, OfferedModel, ProfileReport } from "../protocol/messages.js";
import { protocolTimestamp } from "../protocol/identifiers.js";
import { offeredModelsOf } from "../routes/acp/acpSessionOpener.js";
import type { ApiKeyResolver } from "../secrets/apiKeyResolver.js";
import type { AgentObservations } from "./agentObservations.js";
import { probeAgent, refreshAgentModels, type AgentProbeOptions, type AgentProbeResult, type ModelRefreshResult } from "./agentProbe.js";
import type { GtaSidecar } from "../gta/gtaSidecar.js";
import { ApiRouteReports, type ApiCapabilitySource } from "./apiRouteReports.js";
import { sessionConfigFacts } from "./facts/acpFacts.js";
import { factsOf, mergeFacts } from "./facts/capabilityFacts.js";
import type { FactStore } from "./facts/factStore.js";
import { hostOverrideFacts } from "./facts/hostOverrides.js";
import { reportedProblem, type ReportedProblem } from "./reportedProblem.js";

interface AgentState {
  probe: AgentProbeResult | null;
  /** A status learned later than the probe, such as a login request (CN-4). */
  observedStatus: { readonly status: Exclude<AgentReport["status"], "ready">; readonly detail: string } | null;
  models: readonly OfferedModel[];
  modelsObservedAt: string | null;
  sessionFacts: readonly CapabilityFact[];
}

export interface CapabilityReporterDependencies {
  readonly configuration: ConnectorConfiguration;
  readonly connectorVersion: string;
  readonly probeOptions: AgentProbeOptions;
  readonly apiKeys: ApiKeyResolver;
  readonly factStore: FactStore;
  /** GTA's discovery and route status for the API-key routes (ADR-0020). */
  readonly gta: ApiCapabilitySource & Pick<GtaSidecar, "identity">;
  /** The local tool approval page's address (connector.md TA-4); never a token. */
  readonly approvalPageUrl?: string | null;
}

/**
 * Discovers the configured agents and API routes and builds the capability report
 * (connector.md CN-4, capabilities.md CAP-1, CAP-2): statuses, models and every fact with
 * its source. Resolution and matching against step requirements happen on the server.
 */
export class CapabilityReporter implements AgentObservations {
  private readonly agents = new Map<string, AgentState>();
  private readonly apiRoutes: ApiRouteReports;
  private readonly changeListeners: (() => void)[] = [];

  constructor(private readonly dependencies: CapabilityReporterDependencies) {
    this.apiRoutes = new ApiRouteReports({ configuration: dependencies.configuration, apiKeys: dependencies.apiKeys, gta: dependencies.gta });
  }

  onChange(listener: () => void): void {
    this.changeListeners.push(listener);
  }

  agentIsReady(agentId: string): boolean {
    const state = this.agents.get(agentId);
    return state?.probe?.kind === "initialized" && state.observedStatus === null;
  }

  /** Agents and API routes, both before returning (the commands). */
  async discover(): Promise<void> {
    await Promise.all([this.discoverAgents(), this.apiRoutes.discoverAll()]);
  }

  /**
   * The agents only; the API routes report "not checked yet" until `refreshApiRoutes`, so
   * the connector does not wait for GTA's install and start before it connects.
   */
  async discoverAgents(): Promise<void> {
    const { configuration } = this.dependencies;
    await Promise.all(
      Object.entries(configuration.agents).map(async ([agentId, agent]) => {
        if (agent === undefined) return;
        const previous = this.agents.get(agentId);
        this.agents.set(agentId, {
          probe: await probeAgent(agentId, agent, this.dependencies.probeOptions).catch(
            (): AgentProbeResult => ({ kind: "failed", detail: "the probe failed unexpectedly", adapter: null }),
          ),
          observedStatus: null,
          models: previous?.models ?? [],
          modelsObservedAt: previous?.modelsObservedAt ?? null,
          sessionFacts: previous?.sessionFacts ?? [],
        });
      }),
    );
  }

  /** `capabilities.refresh`: one probe session per agent to observe its models, and the API listings again (forced). */
  async refreshModels(agentId: string | null): Promise<void> {
    const agentIds = agentId === null ? Object.keys(this.dependencies.configuration.agents) : [agentId];
    for (const id of agentIds) await this.refreshAgent(id);
    await this.apiRoutes.discoverAll(true);
    this.notifyChange();
  }

  /**
   * At start, in the background: one probe session, without a prompt, for each ready agent
   * whose models are not known yet. Go live then offers its models, and what its sessions
   * report, before the Thread's first turn; without it, a step that requires `reasoning`
   * could never start, since only a turn's session would report it (CN-4).
   */
  async observeUnknownModels(): Promise<void> {
    const unknown = [...this.agents].filter(([, state]) => state.probe?.kind === "initialized" && state.models.length === 0);
    for (const [id] of unknown) await this.refreshAgent(id);
  }

  private async refreshAgent(id: string): Promise<void> {
    const agent = this.dependencies.configuration.agents[id];
    if (agent === undefined) return;
    // A probe never ends the connector (F-1): whatever it throws becomes the agent's status.
    const refreshed = await refreshAgentModels(id, agent, this.dependencies.probeOptions).catch(
      (): ModelRefreshResult => ({ kind: "failed", detail: "the probe session failed unexpectedly" }),
    );
    if (refreshed.kind === "observed") {
      // A session opened, so an earlier login request or failure no longer holds.
      const state = this.agents.get(id);
      if (state !== undefined) state.observedStatus = null;
      this.observeSession(id, refreshed.configOptions);
    } else if (refreshed.kind === "not_logged_in") this.observeStatus(id, "not_logged_in", "The agent asks for a login.");
    else this.observeStatus(id, "failed", refreshed.detail);
  }

  /** Every API route from GTA, reported when done (at start, in the background). */
  async refreshApiRoutes(): Promise<void> {
    await this.reportIfChanged(() => this.apiRoutes.discoverAll());
  }

  /**
   * After an API-key turn: GTA's cache may hold the model's new probe, and the route's
   * status may have changed (credit used up, key refused). Reported when it did (Q-93).
   */
  async refreshApiRoute(routeId: string): Promise<void> {
    await this.reportIfChanged(() => this.apiRoutes.refresh(routeId));
  }

  private async reportIfChanged(refresh: () => Promise<void>): Promise<void> {
    const before = this.apiRoutes.summary();
    await refresh();
    if (this.apiRoutes.summary() !== before) this.notifyChange();
  }

  observeSession(agentId: string, configOptions: readonly SessionConfigOption[]): void {
    const state = this.agents.get(agentId);
    if (state === undefined) return;
    const models = offeredModelsOf(configOptions);
    const sessionFacts = factsOf("agent", agentId, sessionConfigFacts(configOptions), "reported");
    const changed =
      JSON.stringify(state.models) !== JSON.stringify(models) ||
      JSON.stringify(state.sessionFacts.map((fact) => [fact.subject, fact.key, fact.value])) !==
        JSON.stringify(sessionFacts.map((fact) => [fact.subject, fact.key, fact.value]));
    if (models.length > 0) {
      state.models = models;
      state.modelsObservedAt = protocolTimestamp();
    }
    state.sessionFacts = mergeFacts(state.sessionFacts, sessionFacts);
    if (changed) this.notifyChange();
  }

  observeStatus(agentId: string, status: Exclude<AgentReport["status"], "ready">, detail: string): void {
    const state = this.agents.get(agentId);
    if (state === undefined) return;
    state.observedStatus = { status, detail };
    this.notifyChange();
  }

  /** Calls the change listeners when another process (a probe) recorded facts. */
  watchFactStore(intervalMilliseconds: number): () => void {
    return this.dependencies.factStore.watch(() => { this.notifyChange(); }, intervalMilliseconds);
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
      api_routes: this.apiRoutes.reports(reportMessageId),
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
              item_tools_workspace: profile.item_tools_workspace,
            }],
      ),
      skill_servers: Object.keys(configuration.skill_servers),
      maximum_concurrent_turns: configuration.limits.maximum_concurrent_turns,
      facts: this.facts(),
      gta: this.dependencies.gta.identity,
      approval_page: this.dependencies.approvalPageUrl == null ? null : { url: this.dependencies.approvalPageUrl },
    };
  }

  /** Every fact of the configured routes: reported, probed, observed and the host's overrides. */
  facts(): CapabilityFact[] {
    const { configuration } = this.dependencies;
    const agentFacts = Object.entries(configuration.agents).flatMap(([agentId, agent]) => {
      const state = this.agents.get(agentId);
      if (agent === undefined || state === undefined) return [];
      const probe = state.probe?.kind === "initialized" ? state.probe : null;
      const modelIds = state.models.map((model) => model.model_id);
      return [
        ...(probe === null ? [] : factsOf("agent", agentId, probe.facts, "reported", probe.probedAt)),
        ...state.sessionFacts,
        ...factsOf("agent", agentId, hostOverrideFacts(agent.capability_overrides, modelIds), "override_host"),
      ];
    });
    const apiFacts = Object.entries(configuration.api_routes).flatMap(([routeId, route]) =>
      route === undefined
        ? []
        : [
            ...this.apiRoutes.reportedFacts(routeId),
            ...factsOf("api_key", routeId, hostOverrideFacts(route.capability_overrides, this.apiRoutes.modelIds(routeId)), "override_host"),
          ],
    );
    const configured = (fact: CapabilityFact): boolean =>
      fact.subject.route_kind === "agent"
        ? configuration.agents[fact.subject.route_id] !== undefined
        : configuration.api_routes[fact.subject.route_id] !== undefined;
    return [...agentFacts, ...apiFacts, ...this.dependencies.factStore.facts().filter(configured)];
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
      problem: reportedProblem(problem, reportMessageId, { agent_id: agentId }),
      agent_info: initialized?.agentInfo ?? null,
      adapter: probe?.adapter ?? null,
      acp_protocol_version: initialized?.acpProtocolVersion ?? null,
      prompt_capabilities: initialized?.promptCapabilities ?? null,
      mcp_transports: initialized?.mcpTransports ?? null,
      models: [...(state?.models ?? [])],
      models_observed_at: state?.modelsObservedAt ?? null,
      profile_kind: profileKind,
      runtime: "acp",
    };
  }

  private notifyChange(): void {
    for (const listener of this.changeListeners) listener();
  }
}
