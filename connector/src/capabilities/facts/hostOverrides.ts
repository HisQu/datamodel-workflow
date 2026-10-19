import type { HostCapabilityOverride } from "../../config/generated/connectorConfiguration.js";
import { globMatches, type FoundFact } from "./capabilityFacts.js";

/**
 * The PC owner's assertions in `connector.toml` as facts of source `override_host`
 * (capabilities.md CAP-1). `model = "*"` speaks for the whole route, so also for an
 * agent's default model; another glob speaks for each known model it matches.
 */
export function hostOverrideFacts(overrides: readonly HostCapabilityOverride[], modelIds: readonly string[]): FoundFact[] {
  return overrides.flatMap((override): FoundFact[] => {
    const evidence = override.note === "" ? "connector.toml" : `connector.toml: ${override.note}`.slice(0, 200);
    if (override.model === "*") return [{ modelId: null, key: override.key, value: override.value, evidence }];
    return modelIds
      .filter((modelId) => globMatches(override.model, modelId))
      .map((modelId) => ({ modelId, key: override.key, value: override.value, evidence }));
  });
}
