import type { ModelCatalogueReport, OfferedModel } from "../protocol/messages.js";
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
