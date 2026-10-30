import type { ThreadState, TurnState } from "../../../api/threads/threadDecoders";

/**
 * What the composer tells the user before they send (threads.md T-6, T-8; FR-THREAD-4, 7 as
 * amended by R2): whether they may write, and whether the agent answers now or later. Every
 * message is to the agent (F70) and runs as its sender's turn: on the host's PC only the
 * host's, on a server host anyone's. Pure, so the rules are tested in one place.
 */
export interface ComposerFacts {
  readonly threadState: ThreadState;
  readonly viewerIsHost: boolean;
  /** The attached connector also runs other participants' turns (a server host). */
  readonly servesParticipants: boolean;
  readonly connectorAttached: boolean;
  readonly connectorOnline: boolean;
  readonly routeChosen: boolean;
  /** The open turn's state; `undefined` when no turn is open, `null` while it is written. */
  readonly openTurnState: TurnState | null | undefined;
  /** The open turn waits for its tool's approval on the host's PC (TR-B1-01). */
  readonly openTurnAwaitsApproval: boolean;
  /** The open turn waits for a free slot on the host's PC (X-2). */
  readonly openTurnWaitsForSlot: boolean;
}

export type ComposerAvailability =
  | { readonly canWrite: true }
  /** `savedNotHost`: only the host appends while saved; others fork (T-8). */
  | { readonly canWrite: false; readonly reason: "closed" | "savedNotHost" };

/** Why the agent will not answer a message at once; one it takes now needs no word. */
export type AgentOutlook =
  /** Another person's PC runs this Thread: the message waits until the writer takes it over and runs it on their own agent. */
  | "runsWhenYouHost"
  /** The agent is working; the message joins its next turn (no steering, T-6). */
  | "joinsNextTurn"
  /** A tool of the open turn waits for its approval (TR-B1-01); the message joins the turn after it. */
  | "joinsAfterApproval"
  /** The open turn waits for a free slot on the host's PC (X-2); the message joins the turn after it. */
  | "joinsAfterSlot"
  /** No live connector: the agent answers once the host's connector is back. */
  | "waitsForHost"
  /** The host has not chosen an agent and model yet. */
  | "needsRoute";

export interface ComposerOutlook {
  readonly availability: ComposerAvailability;
  /** `null` when the user cannot write, or nothing needs saying. */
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

function agentOutlookOf(facts: ComposerFacts, agentBusy: boolean): AgentOutlook | null {
  if (!facts.viewerIsHost && !facts.servesParticipants) {
    return "runsWhenYouHost";
  }
  if (!facts.routeChosen) {
    return "needsRoute";
  }
  if (facts.threadState !== "live" || !facts.connectorAttached || !facts.connectorOnline) {
    return "waitsForHost";
  }
  if (!agentBusy) return null;
  if (facts.openTurnAwaitsApproval) return "joinsAfterApproval";
  return facts.openTurnWaitsForSlot ? "joinsAfterSlot" : "joinsNextTurn";
}
