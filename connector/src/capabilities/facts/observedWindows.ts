import type { FactProvenance } from "../../protocol/messages.js";
import type { ContextWindowObservation } from "../../routes/acp/contextWindows.js";
import type { FoundFact } from "./capabilityFacts.js";

/** A stored observed window of one model, as `observedWindowFact` compares it. */
export interface StoredWindow {
  readonly tokens: number;
  readonly provenance: FactProvenance;
}

/**
 * The observed fact to store for a model after a completed turn: the size the adapter
 * reported last, as an estimate (a hint the server shows and never matches, D17) unless the
 * adapter marked it as the provider's. An estimate never replaces a stated size.
 * `null`: keep what is stored.
 */
export function observedWindowFact(modelId: string, observation: ContextWindowObservation, stored: StoredWindow | null): FoundFact | null {
  const provenance: FactProvenance = observation.authoritative ? "stated" : "estimate";
  if (stored !== null && stored.provenance === "stated" && provenance === "estimate") return null;
  return {
    modelId,
    key: "context_tokens",
    value: observation.tokens,
    evidence: "acp usage_update: size at the end of a completed turn",
    provenance,
  };
}
