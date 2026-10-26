import type { ContextWindowObservation } from "../../routes/acp/contextWindows.js";
import type { FoundFact } from "./capabilityFacts.js";

/** The evidence of an observation the agent marked as the model's own window. */
export const authoritativeWindowEvidence = "acp usage_update: size, stated by the agent as the model's window";
const largestWindowEvidence = "acp usage_update: size, the largest seen in completed turns (at least this many)";

/** A stored observed window, as `observedWindowFact` compares it. */
export interface StoredWindow {
  readonly tokens: number;
  readonly evidence: string;
}

/**
 * The observed fact to keep for a model, given what is stored. An estimate never replaces
 * a larger stored one, nor an authoritative one, so the fact reads "observed at least N";
 * an authoritative statement replaces it either way. `null`: keep what is stored.
 */
export function observedWindowFact(modelId: string, observation: ContextWindowObservation, stored: StoredWindow | null): FoundFact | null {
  if (!observation.authoritative && stored !== null && (stored.evidence === authoritativeWindowEvidence || stored.tokens >= observation.tokens)) {
    return null;
  }
  return {
    modelId,
    key: "context_tokens",
    value: observation.tokens,
    evidence: observation.authoritative ? authoritativeWindowEvidence : largestWindowEvidence,
  };
}
