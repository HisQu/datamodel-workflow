import type { HostCapabilityOverride } from "../../config/generated/connectorConfiguration.js";
import { globMatches, type FoundFact } from "./capabilityFacts.js";

/** One `capability_overrides` entry and the facts it expands to, so a report can say which entry did not fit (R4-3). */
export interface OverrideExpansion {
  /** The entry's position in its route's `capability_overrides`, from 1. */
  readonly entry: number;
  readonly key: string;
  readonly model: string;
  readonly facts: FoundFact[];
}

/**
 * The PC owner's assertions in `connector.toml` as facts of source `override_host`
 * (capabilities.md CAP-1), each entry with its own facts. `model = "*"` speaks for the
 * whole route, so also for an agent's default model; another glob speaks for each known
 * model it matches.
 */
export function hostOverrideExpansions(overrides: readonly HostCapabilityOverride[], modelIds: readonly string[]): OverrideExpansion[] {
  return overrides.map((override, index): OverrideExpansion => {
    const evidence = override.note === "" ? "connector.toml" : `connector.toml: ${override.note}`.slice(0, 200);
    const facts =
      override.model === "*"
        ? [{ modelId: null, key: override.key, value: override.value, evidence }]
        : modelIds.filter((modelId) => globMatches(override.model, modelId)).map((modelId) => ({ modelId, key: override.key, value: override.value, evidence }));
    return { entry: index + 1, key: override.key, model: override.model, facts };
  });
}
