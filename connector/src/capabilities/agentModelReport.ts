import { permissionModesOf } from "../routes/acp/permissionModes.js";
import type { AgentConfiguration } from "../config/generated/connectorConfiguration.js";
import type { ModelCatalogueReport, OfferedModel, OfferedPermissionMode, PermissionModeKind } from "../protocol/messages.js";
import type { PermissionMode } from "../routes/acp/acpSessionOpener.js";
import type { ModelCatalogueRead } from "./catalogues/modelCatalogue.js";
import type { CatalogueBudget } from "./reportFacts.js";

/** A session's listing wins once seen; a catalogue can offer models before that. */
export function reportedAgentModels(state: { models: readonly OfferedModel[]; modelsObservedAt: string | null; catalogue: ModelCatalogueRead } | undefined): { models: readonly OfferedModel[]; observedAt: string | null } {
  if (state?.modelsObservedAt != null) return { models: state.models, observedAt: state.modelsObservedAt };
  return state?.catalogue.kind === "read" ? { models: state.catalogue.models, observedAt: state.catalogue.readAt } : { models: [], observedAt: null };
}

/** What came of the agent's catalogue, in counts only (R2-4); `null` without one. */
export function catalogueReport(catalogue: ModelCatalogueRead | undefined, budget: CatalogueBudget | undefined): ModelCatalogueReport | null {
  if (catalogue === undefined || catalogue.kind === "none") return null;
  if (catalogue.kind === "failed") return { state: "failed", read_at: null, facts_reported: 0, facts_invalid: 0, facts_over_budget: 0, cause: catalogue.cause };
  return {
    state: "read",
    read_at: catalogue.readAt,
    facts_reported: budget?.reported ?? 0,
    facts_invalid: (budget?.invalid ?? 0) + catalogue.rejected,
    facts_over_budget: budget?.overBudget ?? 0,
  };
}

const permissionModeKinds: readonly PermissionModeKind[] = ["standard", "auto_review", "full_access"];

/**
 * The kinds of mode a Run may choose for the agent (TA-3), each in the agent's own words from its latest session:
 * the ceiling the server checks a Run's choice against. Empty before a session showed them. An agent DMW carries no
 * adapter for, whose modes it can't tell apart, runs in its own mode, which a Run chooses as Auto (Sol R1 F5).
 */
export function reportedPermissionModes(agent: Pick<AgentConfiguration, "adapter" | "command"> | undefined, offered: readonly PermissionMode[]): OfferedPermissionMode[] {
  if (agent === undefined) return [];
  const modes = permissionModesOf(agent);
  if (modes === null) return [{ kind: "auto_review", display_name: null, description: null }];
  return permissionModeKinds.flatMap((kind) => {
    const mode = offered.find((candidate) => candidate.value === modes[kind]);
    if (mode === undefined) return [];
    const description = mode.description?.slice(0, 200) ?? "";
    return [{ kind, display_name: (mode.name || mode.value).slice(0, 200), description: description === "" ? null : description }];
  });
}
