import { refreshAgentModels } from "../../capabilities/agentProbe.js";
import { readModelCatalogue, type CatalogueFailureCause } from "../../capabilities/catalogues/modelCatalogue.js";
import { CapabilityReporter } from "../../capabilities/capabilityReporter.js";
import { sessionConfigFacts } from "../../capabilities/facts/acpFacts.js";
import type { FoundFact } from "../../capabilities/facts/capabilityFacts.js";
import { FactStore } from "../../capabilities/facts/factStore.js";
import { gtaFacts } from "../../capabilities/facts/gtaFacts.js";
import type { GtaSidecar } from "../../gta/gtaSidecar.js";
import type { CapabilityFact } from "../../protocol/messages.js";
import { offeredModelsOf } from "../../routes/acp/acpSessionOpener.js";
import { gtaProblemOf } from "../../routes/apiKey/apiFailures.js";
import { connectorVersion } from "../../config/connectorVersion.js";
import { LocalFirstApiKeyResolver } from "../../secrets/apiKeyResolver.js";
import { createCommandContext, UsageError, withCommandGta, type CommandContext, type CommonFlags } from "../commandContext.js";
import { printLine } from "../terminal.js";

const usage = "Usage: dmw-connector capabilities [list] | capabilities probe <agent> | capabilities probe <api-route> [model]";

/**
 * `dmw-connector capabilities …` (capabilities.md CAP-1, CAP-2): `list` shows every fact the
 * connector would report, with its source; `probe` refreshes one route explicitly. The
 * connector probes an API model by itself before its first turn with tools (Q-93); this is
 * the manual refresh: the model listing again, or one small tool-call request to a model,
 * which the provider may bill.
 */
export async function capabilitiesCommand(positionals: readonly string[], flags: CommonFlags): Promise<number> {
  const [action, routeId, modelId] = positionals;
  const context = createCommandContext(flags);
  switch (action) {
    case undefined:
    case "list":
      return await withCommandGta(context, (gta) => listFacts(context, gta));
    case "probe":
      if (routeId === undefined) throw new UsageError(usage);
      if (context.configuration.agents[routeId] !== undefined) return await probeAgentRoute(context, routeId);
      if (context.configuration.api_routes[routeId] !== undefined) return await withCommandGta(context, (gta) => probeApiRoute(gta, routeId, modelId));
      throw new UsageError(`No agent or API route named ${routeId} in ${context.paths.configurationFile}.`);
    default:
      throw new UsageError(usage);
  }
}

async function listFacts(context: CommandContext, gta: GtaSidecar): Promise<number> {
  const reporter = new CapabilityReporter({
    configuration: context.configuration,
    connectorVersion,
    probeOptions: {
      dataDirectory: context.paths.dataDirectory,
      connectorVersion,
      initializeTimeoutMilliseconds: context.configuration.limits.agent_initialize_timeout_seconds * 1000,
    },
    apiKeys: new LocalFirstApiKeyResolver(context.apiKeys),
    factStore: new FactStore(context.paths.dataDirectory),
    gta,
  });
  await reporter.discover();
  const unsupported = new FactStore(context.paths.dataDirectory).unsupportedFormat();
  if (unsupported !== null) printLine(`capability-facts.json is in ${unsupported}, which this connector does not read: it is kept, and probes are not stored.`);
  const facts = reporter.facts();
  if (facts.length === 0) printLine("No facts: no route answered, or none is configured.");
  const byRoute = new Map<string, CapabilityFact[]>();
  for (const fact of facts) {
    const label = `${fact.subject.route_kind === "agent" ? "agent" : "API route"} ${fact.subject.route_id}`;
    byRoute.set(label, [...(byRoute.get(label) ?? []), fact]);
  }
  for (const [label, routeFacts] of byRoute) {
    printLine(`\n${label}`);
    for (const fact of routeFacts) {
      printLine(`  ${fact.subject.model_id ?? "(every model)"}  ${fact.key} = ${String(fact.value)}  [${fact.source}, ${fact.evidence}, ${fact.observed_at}]`);
    }
  }
  return 0;
}

const catalogueFailureLines: Readonly<Record<CatalogueFailureCause, string>> = {
  not_started: "its program did not start",
  timed_out: "its program did not answer in time",
  no_catalogue: "its program printed no catalogue",
};

async function probeAgentRoute(context: CommandContext, agentId: string): Promise<number> {
  const agent = context.configuration.agents[agentId];
  if (agent === undefined) return 1;
  const timeoutMilliseconds = context.configuration.limits.agent_initialize_timeout_seconds * 1000;
  const catalogue = await readModelCatalogue(agentId, agent, { dataDirectory: context.paths.dataDirectory, timeoutMilliseconds });
  if (catalogue.kind === "read") {
    printLine(`The agent's model catalogue (${String(catalogue.facts.length)} fact(s)):`);
    printFound(catalogue.facts);
  } else if (catalogue.kind === "failed") {
    printLine(`The agent's LLM catalogue could not be read: ${catalogueFailureLines[catalogue.cause]}.`);
  }
  printLine(`Opening one session of ${agentId} without a prompt to see its models…`);
  const refreshed = await refreshAgentModels(agentId, agent, {
    dataDirectory: context.paths.dataDirectory,
    connectorVersion,
    initializeTimeoutMilliseconds: timeoutMilliseconds,
  });
  if (refreshed.kind === "not_logged_in") {
    printLine(`${agentId} asks for a login.${agent.login_hint === undefined ? "" : ` ${agent.login_hint}`}`);
    return 1;
  }
  if (refreshed.kind === "failed") {
    printLine(`${agentId}: ${refreshed.detail}.`);
    return 1;
  }
  const models = offeredModelsOf(refreshed.configOptions);
  printLine(models.length === 0 ? "The agent offers no model choice." : `Models: ${models.map((model) => model.model_id).join(", ")}`);
  const facts = sessionConfigFacts(refreshed.configOptions);
  new FactStore(context.paths.dataDirectory).probed("agent", agentId, facts);
  printFound(facts);
  printLine("The running connector reports the models after its next session of this agent, and the catalogue after its next refresh.");
  return 0;
}

/** A model: GTA's tool-use probe, forced; no model: GTA's listing again. Both land in GTA's cache. */
async function probeApiRoute(gta: GtaSidecar, routeId: string, modelId: string | undefined): Promise<number> {
  try {
    if (modelId === undefined) {
      printLine(`Reading the model listing of ${routeId} again (free)…`);
      const discovered = await gta.discover(routeId, true);
      printLine(`${discovered.models.length} model(s) listed.`);
      return 0;
    }
    printLine(`Probing ${modelId} on ${routeId} with one small tool-call request (the provider may bill it)…`);
    for (const fact of gtaFacts(routeId, [await gta.probe(routeId, modelId, true)], new Date().toISOString())) {
      printLine(`  ${fact.key} = ${String(fact.value)}  [${fact.source}, ${fact.evidence}]`);
    }
    printLine("A running connector reports this with its next report.");
    return 0;
  } catch (error) {
    printLine(`${routeId}: not refreshed: ${gtaProblemOf(error).detail}`);
    return 1;
  }
}

function printFound(facts: readonly FoundFact[]): void {
  for (const fact of facts) printLine(`  ${fact.modelId ?? "(every model)"}  ${fact.key} = ${String(fact.value)}  (${fact.evidence})`);
}
