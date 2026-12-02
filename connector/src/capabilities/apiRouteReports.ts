import type { ApiRouteConfiguration } from "../config/generated/connectorConfiguration.js";
import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import type { GtaRouteCapabilities, GtaRouteStatus } from "../gta/gtaContract.js";
import { routeHost } from "../gta/gtaRoutes.js";
import type { GtaSidecar } from "../gta/gtaSidecar.js";
import type { Logger } from "../logging/logger.js";
import type { ApiRouteReport, CapabilityFact, OfferedModel } from "../protocol/messages.js";
import { gtaProblemOf } from "../routes/apiKey/apiFailures.js";
import type { ApiKeyResolver } from "../secrets/apiKeyResolver.js";
import { factsOf } from "./facts/capabilityFacts.js";
import { gtaFacts, gtaRouteFacts, gtaTimestamp } from "./facts/gtaFacts.js";
import { reportedProblem, type ReportedProblem } from "./reportedProblem.js";

/** What the report needs of GTA (ADR-0020). */
export type ApiCapabilitySource = Pick<GtaSidecar, "discover" | "routesStatus">;

interface ApiRouteState {
  readonly keyPresent: boolean;
  readonly models: readonly OfferedModel[];
  readonly modelsSource: ApiRouteReport["models_source"];
  readonly modelsObservedAt: string | null;
  readonly facts: readonly CapabilityFact[];
  readonly problem: ReportedProblem | null;
}

export interface ApiRouteReportsDependencies {
  readonly configuration: ConnectorConfiguration;
  readonly apiKeys: ApiKeyResolver;
  readonly gta: ApiCapabilitySource;
  /** Where a status that couldn't be read is noted (NFR-5): the report keeps the last known one. */
  readonly logger?: Logger;
}

/**
 * The API-key routes' part of the report (CN-4, CAP-2): whether the key is there (never the
 * key), what GTA's discovery found with each fact's source, and GTA's latest status of the
 * route's key and account. Configured `models` narrow what is offered. GTA keeps its
 * findings in its cache, so a report reads them again without new provider requests.
 */
export class ApiRouteReports {
  private readonly states = new Map<string, ApiRouteState>();
  private statuses = new Map<string, GtaRouteStatus>();

  constructor(private readonly dependencies: ApiRouteReportsDependencies) {}

  /**
   * Every route's discovery; `force` lists again although GTA's cache is valid. An `unattended`
   * one that GTA fails keeps a route as last discovered without a problem; the next check tries again.
   */
  async discoverAll(force = false, unattended = false): Promise<void> {
    await Promise.all(Object.keys(this.dependencies.configuration.api_routes).map((routeId) => this.discover(routeId, force, unattended)));
    await this.refreshStatuses();
  }

  /** One route again from GTA's cache, and every route's status: after a turn on it. */
  async refresh(routeId: string): Promise<void> {
    await this.discover(routeId, false);
    await this.refreshStatuses();
  }

  /** GTA's latest status of each route; GTA is not started for it when no route has a key. */
  private async refreshStatuses(): Promise<void> {
    if (![...this.states.values()].some((state) => state.keyPresent)) return;
    try {
      this.statuses = new Map((await this.dependencies.gta.routesStatus()).map((status) => [status.route_id, status]));
    } catch (error) {
      // GTA could not answer: the statuses known so far stand, and the failure is logged, never dropped.
      const problem = gtaProblemOf(error);
      this.dependencies.logger?.log("warn", "api_route_status_unavailable", { code: problem.code });
    }
  }

  modelIds(routeId: string): string[] {
    return (this.states.get(routeId)?.models ?? []).map((model) => model.model_id);
  }

  /** What the report says about the API routes, to tell whether a refresh changed it. */
  summary(): string {
    return JSON.stringify([this.reports(""), [...this.states.values()].map((state) => state.facts)]);
  }

  reportedFacts(routeId: string): readonly CapabilityFact[] {
    return this.states.get(routeId)?.facts ?? [];
  }

  reports(reportMessageId: string): ApiRouteReport[] {
    return Object.entries(this.dependencies.configuration.api_routes).flatMap(([routeId, route]) =>
      route === undefined ? [] : [this.report(routeId, route, reportMessageId)],
    );
  }

  private report(routeId: string, route: ApiRouteConfiguration, reportMessageId: string): ApiRouteReport {
    const state = this.states.get(routeId);
    const problem = state === undefined ? { code: "agent_unavailable" as const, detail: "The route has not been checked yet." } : state.problem;
    const status = this.statuses.get(routeId);
    return {
      route_id: routeId,
      status: problem === null ? "ready" : "failed",
      problem: reportedProblem(problem, reportMessageId, { route_id: routeId }),
      base_url_host: routeHost(route),
      key_present: state?.keyPresent ?? false,
      models: [...(state?.models ?? [])],
      models_source: state?.modelsSource ?? "configured",
      models_observed_at: state?.modelsObservedAt ?? null,
      api: route.api,
      provider_status: status === undefined ? null : { state: status.state, observed_at: gtaTimestamp(status.observed_at), retry_after_seconds: status.retry_after_seconds ?? null },
    };
  }

  private async discover(routeId: string, force: boolean, unattended = false): Promise<void> {
    const route = this.dependencies.configuration.api_routes[routeId];
    if (route === undefined) return;
    const configured = route.models.map((modelId) => ({ model_id: modelId, display_name: modelId }));
    const keyPresent = await this.dependencies.apiKeys.isApiKeyPresent(route.key);
    const base = { keyPresent, models: configured, modelsSource: "configured" as const, modelsObservedAt: null, facts: [] };
    if (!keyPresent) {
      this.states.set(routeId, { ...base, problem: { code: "agent_unavailable", detail: `The key ${route.key} is not in the keychain.` } });
      return;
    }
    let discovered: GtaRouteCapabilities;
    try {
      discovered = await this.dependencies.gta.discover(routeId, force);
    } catch (error) {
      if (unattended && this.states.get(routeId)?.problem === null) return;
      const problem = gtaProblemOf(error);
      // A provider without a readable listing is still usable with the models configured for it.
      const usable = configured.length > 0 && problem.code === "provider_request_failed";
      this.states.set(routeId, { ...base, problem: usable ? null : { code: problem.code, detail: problem.detail } });
      return;
    }
    const listed = discovered.models.map((model) => ({ model_id: model.model, display_name: model.display_name ?? model.model }));
    const wanted = new Set(route.models);
    // An empty listing is authoritative: it clears the models (T3 Code's rule, CAP-2).
    const models = configured.length === 0 ? listed : listed.filter((model) => wanted.has(model.model_id));
    const offered = new Set(models.map((model) => model.model_id));
    const listedAt = gtaTimestamp(discovered.listed_at);
    this.states.set(routeId, {
      keyPresent,
      models,
      modelsSource: configured.length === 0 ? "provider_list" : "configured",
      modelsObservedAt: listedAt,
      facts: [
        ...factsOf("api_key", routeId, gtaRouteFacts, "reported", listedAt),
        ...gtaFacts(routeId, discovered.models.filter((model) => offered.has(model.model)), listedAt),
      ],
      problem: null,
    });
  }
}
