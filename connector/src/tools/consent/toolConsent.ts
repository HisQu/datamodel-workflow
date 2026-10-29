import type { PendingToolApproval, ToolTurnStart, WebAppAnswers } from "../../protocol/messages.js";
import type { LibraryLabel, ToolConsentAnswer, ToolConsentRequest, ToolConsentStore } from "./consentStore.js";
import { libraryOfferOf } from "./libraryOffer.js";
import { toolDetailsOfTurn } from "./toolDetails.js";
import { askedAgain, pendingApprovalOf } from "./webAppAnswers.js";

/** What admission does with a tool version: run it, refuse it, or refuse it and ask the owner. */
export type ToolConsentDecision = "run" | "denied" | "ask";

/**
 * Whether the permission mode a tool run follows asks (connector.md TA-3): `never_asks` for a
 * run an agent asked for while in its mode that never asks; `asks` for every other run.
 */
export type ApprovalLevel = "asks" | "never_asks";

/**
 * The decision for one tool version: an answer the owner gave wins (a declined version stays
 * declined at every level); without one, a level that never asks runs it, and any other asks.
 */
export function consentDecision(level: ApprovalLevel, answer: ToolConsentAnswer | null): ToolConsentDecision {
  if (answer === "approved") return "run";
  if (answer === "denied") return "denied";
  return level === "never_asks" ? "run" : "ask";
}

/** The request the owner sees for this turn's tool version. */
export function consentRequestOf(turn: ToolTurnStart, library: LibraryLabel | null, requestedAt: Date): ToolConsentRequest {
  return {
    ...toolDetailsOfTurn(turn),
    project_id: turn.project_id,
    thread_id: turn.thread_id,
    step_key: turn.step_key === "ad_hoc" ? null : turn.step_key,
    requested_at: requestedAt.toISOString(),
    library: library === null ? null : { project_id: library.project_id, name: library.name, version: library.version },
  };
}

/** Admission's answer for one turn: with "ask", the request it waits on, for the server to show (TA-6). */
export type ToolConsentCheck =
  | { readonly decision: "run" | "denied" }
  | { readonly decision: "ask"; readonly pending: PendingToolApproval };

/** Admission's view of consent: decides, and records the request when the owner must be asked. */
export interface ToolConsentGate {
  check(turn: ToolTurnStart, level: ApprovalLevel): ToolConsentCheck;
}

export interface ToolConsentEvents {
  /** A tool version waits for the owner, newly asked; its step waits until it is approved. */
  readonly onRequest: (request: ToolConsentRequest) => void;
}

/**
 * The gate: an earlier answer or the run's level decides first. Otherwise the request is
 * recorded, with its library version on offer, and the owner is asked: on this PC, and in
 * the web app as far as `webAppAnswers` allows (TA-6).
 */
export function toolConsentGate(store: ToolConsentStore, events: ToolConsentEvents, webAppAnswers: WebAppAnswers, now: () => Date = () => new Date()): ToolConsentGate {
  return {
    check(turn, level) {
      const decision = consentDecision(level, store.answerFor(turn.tool.tool.ref));
      if (decision !== "ask") return { decision };
      const at = now();
      const offer = libraryOfferOf(turn, at);
      if (offer !== null) store.recordLibraryOffer(offer);
      // The server sends a waiting turn again until it runs: the owner is asked once per version.
      const open = store.openRequests().find((existing) => existing.tool_ref === turn.tool.tool.ref);
      const { request, ask } = askedAgain(consentRequestOf(turn, offer, at), open, turn, at);
      store.recordRequest(request);
      if (open === undefined) events.onRequest(request);
      return { decision: "ask", pending: pendingApprovalOf(request, ask, webAppAnswers) };
    },
  };
}
