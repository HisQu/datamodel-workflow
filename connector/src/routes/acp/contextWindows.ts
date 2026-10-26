import type { UsageUpdate } from "@agentclientprotocol/sdk";

/**
 * A context window an agent stated in a turn's ACP `usage_update.size`. ACP marks no size
 * as the provider's own: claude-agent-acp sends an estimate until the provider's answer
 * states the window, and may send one again after it. So no observation is authoritative
 * until an adapter says so; `authoritative` is where such a marker would arrive.
 */
export interface ContextWindowObservation {
  readonly tokens: number;
  readonly authoritative: boolean;
}

/** The window one `usage_update` states, or `null` when it states none usable. */
export function contextWindowOf(update: UsageUpdate): ContextWindowObservation | null {
  return Number.isSafeInteger(update.size) && update.size > 0 ? { tokens: update.size, authoritative: false } : null;
}

/** Within a turn, the larger of two estimates; an authoritative statement wins. */
export function largerWindow(kept: ContextWindowObservation | null, next: ContextWindowObservation): ContextWindowObservation {
  if (kept === null || next.authoritative) return next;
  if (kept.authoritative) return kept;
  return next.tokens > kept.tokens ? next : kept;
}
