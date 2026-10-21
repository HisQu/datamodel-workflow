import type { ToolConsentConfiguration } from "../../config/generated/connectorConfiguration.js";
import type { ToolTurnStart } from "../../protocol/messages.js";
import { autoApprovalOf, reviewEvidenceIsVerifiable, type ReviewEvidenceCheck } from "./autoApproval.js";
import type { LibraryLabel, ToolConsentAnswer, ToolConsentRequest, ToolConsentStore } from "./consentStore.js";
import { libraryOfferOf } from "./libraryOffer.js";
import { toolDetailsOfTurn } from "./toolDetails.js";

/** What admission does with a tool version: run it, refuse it, or refuse it and ask the owner. */
export type ToolConsentDecision = "run" | "denied" | "ask";

/**
 * The decision for one tool version: an answer the owner gave wins (a denied version stays
 * denied in every mode); without one, `never` runs it, `trusted_projects` runs versions of
 * the listed projects, and everything else is asked (or approved by the owner's rule).
 */
export function consentDecision(settings: ToolConsentConfiguration, projectId: string, answer: ToolConsentAnswer | null): ToolConsentDecision {
  if (answer === "approved") return "run";
  if (answer === "denied") return "denied";
  if (settings.mode === "never") return "run";
  if (settings.mode === "trusted_projects" && settings.trusted_projects.includes(projectId)) return "run";
  return "ask";
}

/** The request the owner sees for this turn's tool version. */
export function consentRequestOf(turn: ToolTurnStart, library: LibraryLabel | null, requestedAt: Date): ToolConsentRequest {
  return {
    ...toolDetailsOfTurn(turn),
    project_id: turn.project_id,
    thread_id: turn.thread_id,
    requested_at: requestedAt.toISOString(),
    library: library === null ? null : { project_id: library.project_id, name: library.name, version: library.version },
  };
}

/** Admission's view of consent: decides, and records the request when the owner must be asked. */
export interface ToolConsentGate {
  check(turn: ToolTurnStart): ToolConsentDecision;
}

export interface ToolConsentEvents {
  /** A tool version waits for the owner; its step failed. */
  readonly onRequest: (request: ToolConsentRequest) => void;
  /** The owner's rule approved a tool version; it runs now. */
  readonly onAutoApproval?: (request: ToolConsentRequest, rule: string) => void;
}

/**
 * The gate: an earlier answer or the mode decides first. A version that would be asked is
 * approved by the owner's rule if it matches and its reviews are verifiable (recorded as
 * `policy`; today they never are, so nothing is); otherwise the request
 * is recorded, with its library version on offer, and the owner is asked.
 */
export function toolConsentGate(
  settings: ToolConsentConfiguration,
  store: ToolConsentStore,
  events: ToolConsentEvents,
  now: () => Date = () => new Date(),
  evidenceIsVerifiable: ReviewEvidenceCheck = reviewEvidenceIsVerifiable,
): ToolConsentGate {
  return {
    check(turn) {
      const decision = consentDecision(settings, turn.project_id, store.answerFor(turn.tool.tool.ref));
      if (decision !== "ask") return decision;
      const at = now();
      const offer = libraryOfferOf(turn, at);
      const request = consentRequestOf(turn, offer, at);
      const verdict = autoApprovalOf(settings.auto_approve, request, evidenceIsVerifiable);
      if (verdict.kind === "approve") {
        store.answer(request.tool_ref, request.tool_name, "approved", at, "policy", verdict.rule);
        events.onAutoApproval?.(request, verdict.rule);
        return "run";
      }
      if (offer !== null) store.recordLibraryOffer(offer);
      store.recordRequest(request);
      events.onRequest(request);
      return "ask";
    },
  };
}
