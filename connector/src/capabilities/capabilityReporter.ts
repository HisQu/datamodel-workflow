import os from "node:os";

import type { SessionConfigOption } from "@agentclientprotocol/sdk";

import type { AgentConfiguration } from "../config/generated/connectorConfiguration.js";
import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import type { AgentReport, AgentSetupKind, CapabilityFact, CapabilityReport, ProfileReport } from "../protocol/messages.js";
import { protocolTimestamp } from "../protocol/identifiers.js";
import { currentModelIdOf, offeredModelsOf, offeredPermissionModesOf, offeredReasoningEffortsOf } from "../routes/acp/acpSessionOpener.js";
import { isModelIdShaped, reportedAgentInfo, reportedProgram } from "../routes/acp/agentIdentity.js";
import { effectiveAgentSetup } from "../routes/acp/adapterLaunch.js";
import type { ApiKeyResolver } from "../secrets/apiKeyResolver.js";
import { agentProgramLine, checkAgentProgram, programFingerprint, type AgentProgramCheck } from "../agentPrograms/agentPrograms.js";
import { agentCompatibility, type AgentCompatibility } from "./agentCompatibility.js";
import { AgentAccounts, type LoginCheck } from "../agentAccounts/agentAccounts.js";
import type { AgentObservations } from "./agentObservations.js";
import { probeAgent, refreshAgentModels, type AgentProbeOptions, type AgentProbeResult, type ModelRefreshResult } from "./agentProbe.js";
import type { GtaSidecar } from "../gta/gtaSidecar.js";
import { ApiRouteReports, type ApiCapabilitySource } from "./apiRouteReports.js";
import { catalogueFailureLines, readModelCatalogue, type ModelCatalogueRead } from "./catalogues/modelCatalogue.js";
import { sessionConfigFacts } from "./facts/acpFacts.js";
import type { ContextWindowObservation } from "../routes/acp/contextWindows.js";
import { observedWindowFact } from "./facts/observedWindows.js";
import { isValidCapabilityFact, reportFactLimit } from "../protocol/validation.js";
import { assembleReportFacts, withBudget, type AssembledFacts, type CatalogueBudget, type RoutedOverride } from "./reportFacts.js";
import { factsOf, mergeFacts } from "./facts/capabilityFacts.js";
import type { FactStore } from "./facts/factStore.js";
import { hostOverrideExpansions } from "./facts/hostOverrides.js";
import { reportedProblem, type ReportedProblem } from "./reportedProblem.js";
import { catalogueReport, reportedAgentModels, reportedPermissionModes } from "./agentModelReport.js";
import { repeatWithoutOverlap } from "../timing/repeating.js";
import type { AgentState } from "./agentState.js";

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
  /** Each agent's account state (IM-CONNECTORS), which the runtime's agent control moves too; none kept for a one-off report. */
  readonly accounts?: AgentAccounts;
  /** The server agreed `run_boxes/1` and knows `execute = "sandboxed"`; an older one is told `deny` (T-3c). */
  readonly serverKnowsSandboxed?: () => boolean;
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
  /** Per agent, the newer version a turn showed that discovery ran again for, at most once. */
  private readonly rediscoveredFor = new Map<string, string | null>();
  /** The one owner of each agent's login; the report's login part reads from it. */
  private readonly accounts: AgentAccounts;

  constructor(private readonly dependencies: CapabilityReporterDependencies) {
    this.accounts = dependencies.accounts ?? new AgentAccounts(dependencies.configuration.agents, null);
    this.accounts.onChange(() => { this.notifyChange(); });
    this.apiRoutes = new ApiRouteReports({ configuration: dependencies.configuration, apiKeys: dependencies.apiKeys, gta: dependencies.gta, ...(dependencies.probeOptions.logger === undefined ? {} : { logger: dependencies.probeOptions.logger }) });
  }

  onChange(listener: () => void): void {
    this.changeListeners.push(listener);
  }

  /** Something the report carries changed outside the reporter: a setting (agents at once, CN-14), or an agent's failed sign-in or sign-out (IM-CONNECTORS). The server hears of it. */
  reportedStateChanged(): void {
    this.notifyChange();
  }

  beginLoginCheck(agentId: string, setup: AgentSetupKind | undefined): LoginCheck {
    return this.accounts.beginCheck(agentId, setup);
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
        await this.discoverAgent(agentId, agent);
      }),
    );
  }

  /** `initialize` and the agent's model catalogue, both read only (CN-4). */
  private async discoverAgent(agentId: string, agent: AgentConfiguration): Promise<void> {
    const [probe, catalogue, program] = await Promise.all([
      probeAgent(agentId, agent, this.dependencies.probeOptions).catch(
        (): AgentProbeResult => ({ kind: "failed", detail: "the probe failed unexpectedly", adapter: null }),
      ),
      this.readCatalogue(agentId, agent),
      checkAgentProgram(agent, this.dependencies.probeOptions.dataDirectory).catch(() => null),
    ]);
    const fingerprint = programFingerprint(agent, this.dependencies.probeOptions.dataDirectory);
    // Facts seen in sessions belong to the program that ran them: a replaced program starts over.
    const previous = this.agents.get(agentId);
    const kept = previous !== undefined && previous.fingerprint === fingerprint ? previous : undefined;
    this.agents.set(agentId, {
      probe,
      program,
      fingerprint,
      observedStatus: null,
      models: kept?.models ?? [],
      modelsObservedAt: kept?.modelsObservedAt ?? null,
      defaultModelId: kept?.defaultModelId ?? null,
      reasoningEfforts: kept?.reasoningEfforts ?? [],
      permissionModes: kept?.permissionModes ?? [],
      sessionFacts: kept?.sessionFacts ?? [],
      catalogue,
    });
  }

  /** The catalogue, and in the PC's log why one was not read (#203). */
  private async readCatalogue(agentId: string, agent: AgentConfiguration): Promise<ModelCatalogueRead> {
    const { probeOptions } = this.dependencies;
    const read = await readModelCatalogue(agentId, agent, { dataDirectory: probeOptions.dataDirectory, timeoutMilliseconds: probeOptions.initializeTimeoutMilliseconds }).catch(
      (): ModelCatalogueRead => ({ kind: "failed", cause: "no_catalogue" }),
    );
    if (read.kind === "failed") probeOptions.logger?.log("warn", "model_catalogue_failed", { agent_id: agentId, cause: read.cause, detail: catalogueFailureLines[read.cause] });
    return read;
  }

  /**
   * `capabilities.refresh`: per agent its model catalogue and one probe session to observe
   * its models, and the API listings again (forced).
   */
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
    // Discovery read the catalogues just before.
    for (const [id] of unknown) await this.refreshAgent(id, false);
  }

  /**
   * For LLMs released while the connector runs (discover-provider-facts; Johannes, 25 Nov): one unattended probe
   * session, as at start, per ready agent no session (a turn's included) showed LLMs of for `olderThanMilliseconds`.
   */
  async observeStaleModels(olderThanMilliseconds: number, now: number = Date.now()): Promise<void> {
    const stale = [...this.agents].filter(([id, state]) => this.agentStatus(id).status === "ready" && (state.modelsObservedAt === null || now - Date.parse(state.modelsObservedAt) >= olderThanMilliseconds));
    for (const [id] of stale) await this.refreshAgent(id, true, true);
  }

  /** One probe session, the agent's catalogue beside it with `readingCatalogue`; an `unattended` one that fails changes nothing. */
  private async refreshAgent(id: string, readingCatalogue = true, unattended = false): Promise<void> {
    const agent = this.dependencies.configuration.agents[id];
    if (agent === undefined) return;
    // The probe opens the agent's default setup, so it checks that login only; DMW's own login keeps its state (TA-5b).
    const login = this.accounts.beginCheck(id);
    // The catalogue is reported as soon as it is read, whatever the probe session does.
    const catalogueRead = readingCatalogue
      ? this.readCatalogue(id, agent).then((catalogue) => {
          const known = this.agents.get(id);
          if (known === undefined || (unattended && catalogue.kind === "failed")) return;
          known.catalogue = catalogue;
          this.notifyChange();
        })
      : Promise.resolve();
    const [, refreshed] = await Promise.all([
      catalogueRead,
      // A probe never ends the connector (F-1): whatever it throws becomes the agent's status.
      refreshAgentModels(id, agent, this.dependencies.probeOptions).catch(
        (): ModelRefreshResult => ({ kind: "failed", detail: "the probe session failed unexpectedly", evidence: { call: "session/new", outcome: "failed" } }),
      ),
    ]);
    if (refreshed.kind === "observed") {
      // A session opened, so an earlier status no longer holds; one set during an unattended probe, which started ready, stands.
      const state = this.agents.get(id);
      if (state !== undefined && !unattended) state.observedStatus = null;
      this.observeFreshSession(id, refreshed.configOptions);
    } else if (unattended) this.dependencies.probeOptions.logger?.log("warn", "model_check_failed", { agent_id: id, outcome: refreshed.kind });
    else if (refreshed.kind === "failed") this.observeStatus(id, "failed", refreshed.detail);
    // What it proves of the login is the account state's to decide.
    login.observe(refreshed.evidence);
  }

  /** Every API route from GTA, reported when changed; `force` lists again past GTA's cache, as after a new key. */
  async refreshApiRoutes(force = false, unattended = false): Promise<void> {
    await this.reportIfChanged(() => this.apiRoutes.discoverAll(force, unattended));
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

  /**
   * What any open session shows: the models it offers, the permission modes and the
   * model-keyed facts. Its current model is that session's own, perhaps a resumed one's, so it
   * says nothing about the model a new session starts with (BA16-05); its modes, as the port says.
   */
  observeSession(agentId: string, configOptions: readonly SessionConfigOption[], setup: AgentSetupKind): void {
    const state = this.agents.get(agentId);
    const agent = this.dependencies.configuration.agents[agentId];
    const ownSetup = agent !== undefined && setup === effectiveAgentSetup(agent);
    if (state !== undefined && this.recordSession(agentId, state, configOptions, false, ownSetup)) this.notifyChange();
  }

  /**
   * The fresh probe's session (`refreshAgentModels`): besides what any session shows, the model
   * a new session starts with and that model's efforts. The only writer of those (BA16-05).
   */
  private observeFreshSession(agentId: string, configOptions: readonly SessionConfigOption[]): void {
    const state = this.agents.get(agentId);
    if (state === undefined) return;
    const defaultModelId = currentModelIdOf(configOptions);
    const reasoningEfforts = offeredReasoningEffortsOf(configOptions);
    const changedDefault = state.defaultModelId !== defaultModelId || JSON.stringify(state.reasoningEfforts) !== JSON.stringify(reasoningEfforts);
    state.defaultModelId = defaultModelId;
    state.reasoningEfforts = reasoningEfforts;
    if (this.recordSession(agentId, state, configOptions, true, true) || changedDefault) this.notifyChange();
  }

  /** Records what a session shows, the default route's claims only from a `fresh` one, its permission modes only from one in the agent's own setup; whether the report changed. */
  private recordSession(agentId: string, state: AgentState, configOptions: readonly SessionConfigOption[], fresh: boolean, ownSetup: boolean): boolean {
    const models = offeredModelsOf(configOptions);
    const found = sessionConfigFacts(configOptions).filter((fact) => fresh || fact.modelId !== null);
    const sessionFacts = factsOf("agent", agentId, found, "reported");
    const changed =
      JSON.stringify(state.models) !== JSON.stringify(models) ||
      JSON.stringify(state.sessionFacts.map((fact) => [fact.subject, fact.key, fact.value])) !==
        JSON.stringify(sessionFacts.map((fact) => [fact.subject, fact.key, fact.value]));
    if (models.length > 0) {
      state.models = models;
      state.modelsObservedAt = protocolTimestamp();
    }
    const permissionModes = ownSetup ? offeredPermissionModesOf(configOptions) : [];
    const modesChanged = permissionModes.length > 0 && JSON.stringify(state.permissionModes) !== JSON.stringify(permissionModes);
    if (permissionModes.length > 0) state.permissionModes = permissionModes;
    state.sessionFacts = mergeFacts(state.sessionFacts, sessionFacts);
    return changed || modesChanged;
  }

  observeStatus(agentId: string, status: "not_installed" | "failed", detail: string): void {
    const state = this.agents.get(agentId);
    if (state === undefined) return;
    state.observedStatus = { status, detail };
    this.notifyChange();
  }

  /** What the connector found of the agent's program, for a turn, the PC's own page and the tray (O-3). */
  discoveredProgram(agentId: string): AgentProgramCheck | null {
    return this.agents.get(agentId)?.program ?? null;
  }

  observeAgentVersion(agentId: string, version: string | null): void {
    const state = this.agents.get(agentId);
    const agent = this.dependencies.configuration.agents[agentId];
    if (state?.probe?.kind !== "initialized" || agent === undefined) return;
    if ((state.probe.agentInfo?.version ?? null) === version || this.rediscoveredFor.get(agentId) === version) return;
    // Updated since its probe: what it and its catalogue report may have changed.
    this.rediscoveredFor.set(agentId, version);
    void this.discoverAgent(agentId, agent).then(() => { this.notifyChange(); });
  }

  observeContextWindow(agentId: string, modelId: string, observation: ContextWindowObservation): void {
    const stored = this.dependencies.factStore
      .facts()
      .find((fact) => fact.source === "observed" && fact.key === "context_tokens" && fact.subject.route_id === agentId && fact.subject.route_kind === "agent" && fact.subject.model_id === modelId);
    const found = observedWindowFact(
      modelId,
      observation,
      stored !== undefined && typeof stored.value === "number" ? { tokens: stored.value, provenance: stored.provenance ?? "stated" } : null,
    );
    if (found !== null && this.dependencies.factStore.observed("agent", agentId, [found])) this.notifyChange();
  }

  /**
   * Watches each agent's program (provider-updates report §4): when one appears, goes, moves or
   * is replaced in place, as a self-updating CLI does, that agent is discovered again. A stat
   * per agent per check; nothing is started unless something changed.
   */
  watchAgentPrograms(intervalMilliseconds: number): () => void {
    return repeatWithoutOverlap(intervalMilliseconds, async () => {
      const changed = Object.entries(this.dependencies.configuration.agents).flatMap(([agentId, agent]) => {
        const known = this.agents.get(agentId);
        return agent !== undefined && known !== undefined && programFingerprint(agent, this.dependencies.probeOptions.dataDirectory) !== known.fingerprint ? [agentId] : [];
      });
      await Promise.all(changed.map((agentId) => this.recheckAgent(agentId)));
    }, () => { this.dependencies.probeOptions.logger?.log("warn", "agent_program_check_failed", {}); });
  }

  /** Calls the change listeners when another process (a probe) recorded facts. */
  watchFactStore(intervalMilliseconds: number): () => void {
    return this.dependencies.factStore.watch(() => { this.notifyChange(); }, intervalMilliseconds);
  }

  /** The report, with problems naming the message that will carry it. */
  buildReport(reportMessageId: string): CapabilityReport {
    const { configuration } = this.dependencies;
    const assembled = this.assembledFacts();
    return {
      connector_version: this.dependencies.connectorVersion,
      platform: { os: process.platform, arch: os.arch() },
      agents: Object.entries(configuration.agents).flatMap(([agentId, agent]) =>
        agent === undefined
          ? []
          : [withBudget(this.agentReport(agentId, agent.profile, reportMessageId, assembled.catalogues.get(agentId)), assembled, `agent:${agentId}`, reportMessageId, { agent_id: agentId })],
      ),
      api_routes: this.apiRoutes.reports(reportMessageId).map((route) => withBudget(route, assembled, `api_key:${route.route_id}`, reportMessageId, { route_id: route.route_id })),
      permission_profiles: Object.entries(configuration.permission_profiles).flatMap(([name, profile]): ProfileReport[] =>
        profile === undefined
          ? []
          : [{
              name,
              has_workspace: profile.workspace !== "",
              read: profile.read,
              write: profile.write,
              execute: profile.execute === "sandboxed" && this.dependencies.serverKnowsSandboxed?.() === false ? "deny" : profile.execute,
              fetch: profile.fetch,
              skill_servers: [...profile.skill_servers],
              item_tools_workspace: profile.item_tools_workspace,
            }],
      ),
      skill_servers: Object.keys(configuration.skill_servers),
      // The PC owner's agents at once (CN-14); `null`: unlimited.
      maximum_concurrent_turns: configuration.limits.agents_at_once === "unlimited" ? null : configuration.limits.agents_at_once,
      // An observed LLM ID is the agent's text: it leaves the PC only shape-checked (D-4); the PC's facts keep it.
      facts: assembled.facts.filter((fact) => fact.source !== "observed" || fact.subject.model_id == null || isModelIdShaped(fact.subject.model_id)),
      gta: this.dependencies.gta.identity,
      approval_page: this.dependencies.approvalPageUrl == null ? null : { url: this.dependencies.approvalPageUrl },
    };
  }

  /** Every fact of the configured routes: reported, probed, observed and the host's overrides. */
  facts(): CapabilityFact[] {
    return this.assembledFacts().facts;
  }

  /** The report's facts within one budget (`assembleReportFacts`), with what each catalogue lost. */
  private assembledFacts(): AssembledFacts {
    return assembleReportFacts(this.overrideFacts(), this.optionalFacts(), this.catalogueFacts(), reportFactLimit, isValidCapabilityFact);
  }

  /** The host's overrides, each entry with its facts: mandatory, so they keep room first (R4-2). */
  private *overrideFacts(): Generator<RoutedOverride> {
    const { configuration } = this.dependencies;
    for (const [agentId, agent] of Object.entries(configuration.agents)) {
      const state = this.agents.get(agentId);
      if (agent === undefined || state === undefined) continue;
      for (const expansion of hostOverrideExpansions(agent.capability_overrides, reportedAgentModels(state).models.map((model) => model.model_id))) {
        yield { ...expansion, route: `agent:${agentId}`, facts: factsOf("agent", agentId, expansion.facts, "override_host") };
      }
    }
    for (const [routeId, route] of Object.entries(configuration.api_routes)) {
      if (route === undefined) continue;
      for (const expansion of hostOverrideExpansions(route.capability_overrides, this.apiRoutes.modelIds(routeId))) {
        yield { ...expansion, route: `api_key:${routeId}`, facts: factsOf("api_key", routeId, expansion.facts, "override_host") };
      }
    }
  }

  /** Every other fact but the catalogues': stored observations and probes, then what agents and API routes report. */
  private *optionalFacts(): Generator<CapabilityFact> {
    const { configuration } = this.dependencies;
    for (const fact of this.dependencies.factStore.facts()) {
      const configured = fact.subject.route_kind === "agent" ? configuration.agents[fact.subject.route_id] : configuration.api_routes[fact.subject.route_id];
      if (configured !== undefined) yield fact;
    }
    for (const [agentId, agent] of Object.entries(configuration.agents)) {
      const state = this.agents.get(agentId);
      if (agent === undefined || state === undefined) continue;
      if (state.probe?.kind === "initialized") yield* factsOf("agent", agentId, state.probe.facts, "reported", state.probe.probedAt);
      yield* state.sessionFacts;
    }
    for (const [routeId, route] of Object.entries(configuration.api_routes)) {
      if (route !== undefined) yield* this.apiRoutes.reportedFacts(routeId);
    }
  }

  private catalogueFacts(): Map<string, CapabilityFact[]> {
    const catalogues = new Map<string, CapabilityFact[]>();
    for (const [agentId, state] of this.agents) {
      if (this.dependencies.configuration.agents[agentId] !== undefined && state.catalogue.kind === "read") {
        catalogues.set(agentId, factsOf("agent", agentId, state.catalogue.facts, "reported", state.catalogue.readAt));
      }
    }
    return catalogues;
  }

  /** An agent's status as reported, and why not ready, for a turn asking for `setup` (its login decides, TA-5b), by default the default setup's. */
  agentStatus(agentId: string, setup?: AgentSetupKind): { readonly status: AgentReport["status"]; readonly detail: string | null; readonly title: string | null } {
    const state = this.agents.get(agentId);
    const agent = this.dependencies.configuration.agents[agentId];
    // Only the default login is checked again and signed in here; the other is left to its turns, which see a refusal (TA-5b).
    const otherLogin = setup !== undefined && agent !== undefined && effectiveAgentSetup(agent, setup) !== effectiveAgentSetup(agent);
    const probe = state?.probe ?? null;
    const title = probe?.kind === "initialized" ? (probe.agentInfo?.title ?? probe.agentInfo?.name ?? null) : null;
    if (state?.observedStatus) return { status: state.observedStatus.status, detail: state.observedStatus.detail, title };
    // `initialize` shows no login: an agent never checked otherwise counts as ready (connector.md, agent account state).
    if (probe?.kind === "initialized") return !otherLogin && this.accounts.needsSignIn(agentId) ? { status: "not_logged_in", detail: "The agent asks for a login.", title } : { status: "ready", detail: null, title };
    // A missing program is said in its one line, with its install page (O-3).
    if (probe?.kind === "not_installed") return { status: probe.kind, detail: agentProgramLine(state?.program ?? null) ?? probe.detail, title };
    if (probe !== null) return { status: probe.kind, detail: probe.detail, title };
    return { status: "failed", detail: "The agent has not been probed yet.", title };
  }

  /** Whether the agent can run DMW turns, as discovered (provider-updates report §4); `null` when not installed. */
  agentCompatibility(agentId: string): AgentCompatibility | null {
    return agentCompatibility(this.agents.get(agentId)?.probe ?? null);
  }

  /** The adapter that runs the agent, as `package version`; `null` before it was resolved. */
  agentAdapter(agentId: string): string | null {
    const adapter = this.agents.get(agentId)?.probe?.adapter ?? null;
    return adapter === null ? null : `${adapter.package}${adapter.version === null ? "" : ` ${adapter.version}`}`;
  }

  /** "Check again" (O-3): every agent looked for, probed and reported anew. */
  async recheckAgents(): Promise<void> {
    await Promise.all(Object.keys(this.dependencies.configuration.agents).map((agentId) => this.recheckAgent(agentId)));
  }

  /**
   * After a sign-in, or the agent turned on: `initialize` again, then one probe session, so the
   * status is the agent's own. An agent turned off leaves the report.
   */
  async recheckAgent(agentId: string): Promise<void> {
    const agent = this.dependencies.configuration.agents[agentId];
    if (agent === undefined) {
      if (this.agents.delete(agentId)) this.notifyChange();
      return;
    }
    await this.discoverAgent(agentId, agent);
    if (this.agents.get(agentId)?.probe?.kind === "initialized") await this.refreshAgent(agentId, false);
    this.notifyChange();
  }

  private agentReport(agentId: string, profileKind: AgentReport["profile_kind"], reportMessageId: string, budget: CatalogueBudget | undefined): AgentReport {
    const state = this.agents.get(agentId);
    const models = reportedAgentModels(state);
    const probe = state?.probe ?? null;
    const initialized = probe?.kind === "initialized" ? probe : null;
    const { status, detail } = this.agentStatus(agentId);
    const problem: ReportedProblem | null = detail === null ? null : { code: "agent_unavailable", detail };
    return {
      agent_id: agentId,
      status,
      status_by_setup: { extend: this.agentStatus(agentId, "extend").status, dmw_only: this.agentStatus(agentId, "dmw_only").status },
      problem: reportedProblem(problem, reportMessageId, { agent_id: agentId }),
      agent_info: initialized?.agentInfo == null ? null : reportedAgentInfo(initialized.agentInfo, agentId),
      adapter: probe?.adapter ?? null,
      acp_protocol_version: initialized?.acpProtocolVersion ?? null,
      prompt_capabilities: initialized?.promptCapabilities ?? null,
      mcp_transports: initialized?.mcpTransports ?? null,
      models: [...models.models],
      models_observed_at: models.observedAt,
      default_model_id: state?.defaultModelId ?? null,
      reasoning_efforts: state?.reasoningEfforts ?? [],
      permission_modes: reportedPermissionModes(this.dependencies.configuration.agents[agentId], state?.permissionModes ?? []),
      profile_kind: profileKind,
      runtime: "acp",
      model_catalogue: catalogueReport(state?.catalogue, budget),
      program: reportedProgram(state?.program ?? null),
      account_change_failed: this.accounts.failure(agentId),
    };
  }

  private notifyChange(): void {
    for (const listener of this.changeListeners) listener();
  }
}
