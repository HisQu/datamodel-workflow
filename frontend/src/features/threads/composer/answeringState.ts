import type { ThreadSettings } from "../../../api/threads/liveMessages";
import type { ThreadState, TurnState } from "../../../api/threads/threadDecoders";

/**
 * What the composer tells the user before they send (threads.md T-6, T-8; FR-THREAD-4, 7):
 * whether they may write, and whether the agent will answer this message, now or later.
 * Pure, so the rules are tested in one place.
 */
export interface ComposerFacts {
  readonly threadState: ThreadState;
  readonly viewerIsHost: boolean;
  readonly connectorAttached: boolean;
  readonly connectorOnline: boolean;
  readonly routeChosen: boolean;
  readonly answeringPolicy: ThreadSettings["answering_policy"];
  /** The open turn's state; `undefined` when no turn is open, `null` while it is written. */
  readonly openTurnState: TurnState | null | undefined;
  readonly draftAddressesAgent: boolean;
}

export type ComposerAvailability =
  | { readonly canWrite: true }
  /** `savedNotHost`: only the host appends while saved; others fork (T-8). */
  | { readonly canWrite: false; readonly reason: "closed" | "savedNotHost" };

export type AgentOutlook =
  /** The agent takes this message in a new turn. */
  | "answersNow"
  /** The agent is working; the message joins its next turn (no steering, T-6). */
  | "joinsNextTurn"
  /** The policy counts only addressed messages: this one costs no model call. */
  | "notAddressed"
  /** No live connector: the agent answers once the host's connector is back. */
  | "waitsForHost"
  /** The host has not chosen an agent and model yet. */
  | "needsRoute";

export interface ComposerOutlook {
  readonly availability: ComposerAvailability;
  /** `null` when the user cannot write. */
  readonly agentOutlook: AgentOutlook | null;
  /** A turn is open: show it as working, and offer to cancel. */
  readonly agentBusy: boolean;
}

const FINAL_TURN_STATES: ReadonlySet<TurnState> = new Set<TurnState>(["completed", "failed", "cancelled"]);

export function isTurnOpen(state: TurnState | null | undefined): boolean {
  return state !== undefined && (state === null || !FINAL_TURN_STATES.has(state));
}

export function describeComposer(facts: ComposerFacts): ComposerOutlook {
  const agentBusy = isTurnOpen(facts.openTurnState);
  if (facts.threadState === "closed") {
    return { availability: { canWrite: false, reason: "closed" }, agentOutlook: null, agentBusy };
  }
  if (facts.threadState === "saved" && !facts.viewerIsHost) {
    return { availability: { canWrite: false, reason: "savedNotHost" }, agentOutlook: null, agentBusy };
  }
  return { availability: { canWrite: true }, agentOutlook: agentOutlookOf(facts, agentBusy), agentBusy };
}

function agentOutlookOf(facts: ComposerFacts, agentBusy: boolean): AgentOutlook {
  if (facts.answeringPolicy === "addressed_or_step_due" && !facts.draftAddressesAgent) {
    return "notAddressed";
  }
  if (!facts.routeChosen) {
    return "needsRoute";
  }
  if (facts.threadState !== "live" || !facts.connectorAttached || !facts.connectorOnline) {
    return "waitsForHost";
  }
  return agentBusy ? "joinsNextTurn" : "answersNow";
}
