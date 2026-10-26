import type { UsageUpdate } from "@agentclientprotocol/sdk";

/**
 * A context window an agent stated in a turn's ACP `usage_update.size`. ACP marks no size
 * as the provider's own: claude-agent-acp sends an estimate until the provider's answer
 * states the window, and may send one again after it. So an observation is a hint, never
 * a decision, until an adapter marks it; `authoritative` is where that marker would arrive.
 */
export interface ContextWindowObservation {
  readonly tokens: number;
  readonly authoritative: boolean;
}

/** A turn's window so far, filed under the model the session had confirmed when it came. */
export interface TurnWindow {
  readonly modelId: string;
  readonly observation: ContextWindowObservation;
}

/** The window one `usage_update` states, or `null` when it states none usable. */
export function contextWindowOf(update: UsageUpdate): ContextWindowObservation | null {
  return Number.isSafeInteger(update.size) && update.size > 0 ? { tokens: update.size, authoritative: false } : null;
}

/**
 * The turn's window after one more `usage_update`: the last the adapter sent, except that
 * an estimate does not replace an authoritative size of the same model. A size while no
 * model is confirmed is not filed; when the confirmed model changes, the mapping drops the
 * turn's window, so sizes of two models never mix.
 */
export function nextTurnWindow(kept: TurnWindow | null, modelId: string | null, observation: ContextWindowObservation): TurnWindow | null {
  if (modelId === null) return kept;
  if (kept !== null && kept.modelId === modelId && kept.observation.authoritative && !observation.authoritative) return kept;
  return { modelId, observation };
}
