import type { PendingToolApproval, ToolRunStart } from "../../protocol/messages.js";
import { sdkDigestOf } from "../sdkIdentity.js";
import { type ConsentTarget, type LibraryLabel, type ToolConsentAnswer, type ToolConsentRequest, type ToolConsentStore } from "./consentStore.js";
import { libraryOfferOf } from "./libraryOffer.js";
import { toolDetailsOfTurn } from "./toolDetails.js";
import { askedAgain, pendingApprovalOf } from "./webAppAnswers.js";

/** What admission does with a tool run: run it, refuse it, or refuse it and ask the owner. */
export type ToolConsentDecision = "run" | "denied" | "ask";

/**
 * Whether the permission mode a tool run follows asks (connector.md TA-3): `never_asks` for a
 * run an agent asked for while in its mode that never asks; `asks` for every other run.
 */
export type ApprovalLevel = "asks" | "never_asks";

/**
 * The decision for one run, from the owner's answers to its tool version and to the SDK it
 * brings (design T-1 (a)): an answer the owner gave wins, and a declined key stays declined at
 * every level; with both approved it runs; otherwise a level that never asks runs it, and any
 * other asks about what is unanswered.
 */
export function consentDecision(level: ApprovalLevel, tool: ToolConsentAnswer | null, sdk: ToolConsentAnswer | null): ToolConsentDecision {
  if (tool === "denied" || sdk === "denied") return "denied";
  if (tool === "approved" && sdk === "approved") return "run";
  return level === "never_asks" ? "run" : "ask";
}

/**
 * The request the owner sees for this run: its tool version's details and, when the SDK it
 * brings is not answered yet, the SDK's version, digest and files. `target` names the keys it
 * asks about; by default the tool version and the SDK.
 */
export function consentRequestOf(turn: ToolRunStart, library: LibraryLabel | null, requestedAt: Date, target: ConsentTarget = { tool_ref: turn.run.tool.ref, sdk_digest: sdkDigestOf(turn.run.sdk.files) }): ToolConsentRequest {
  return {
    ...toolDetailsOfTurn(turn),
    ...(target.sdk_digest === undefined ? {} : { sdk: { version: turn.run.sdk.version, digest: target.sdk_digest, files: turn.run.sdk.files.map((file) => file.name) } }),
    project_id: turn.project_id,
    thread_id: turn.thread_id,
    step_key: turn.step_key === "ad_hoc" ? null : turn.step_key,
    requested_at: requestedAt.toISOString(),
    library: library === null ? null : { project_id: library.project_id, name: library.name, version: library.version },
    target,
  };
}

/** Admission's answer for one turn: with "ask", the request it waits on, for the server to show (TA-6). */
export type ToolConsentCheck =
  | { readonly decision: "run" | "denied" }
  | { readonly decision: "ask"; readonly pending: PendingToolApproval };

/** Admission's view of consent: decides, and records the request when the owner must be asked. */
export interface ToolConsentGate {
  check(turn: ToolRunStart, level: ApprovalLevel): ToolConsentCheck;
}

/**
 * Who stands behind the tool SDK a run brings (design T-1): the answer the gate takes for it.
 * Today (a), the PC owner's answer to its digest, given once per version. A release signature
 * (b) replaces this check once DMW's release key exists (RE-1; Johannes, 3 Nov 12:43); the
 * gate needs nothing else changed.
 */
export type SdkTrust = (sdk: ToolRunStart["run"]["sdk"], digest: string) => ToolConsentAnswer | null;

/** T-1 (a): the PC owner's answer to the SDK's digest. */
export function ownerAnswerForSdk(store: ToolConsentStore): SdkTrust {
  return (_sdk, digest) => store.sdkAnswerFor(digest);
}

export interface ToolConsentEvents {
  /** A run waits for the owner, newly asked; its step waits until it is approved. */
  readonly onRequest: (request: ToolConsentRequest) => void;
}

/**
 * The gate: the owner's earlier answers decide first, then the PC's setting in the web app
 * (`approval`, Johannes, 3 Nov 18:47): Automatic runs what is unanswered, as a level that never
 * asks does; Ask in the app follows the run's level. Otherwise the request for what is
 * unanswered is recorded, with its library version on offer, and the owner is asked in the web
 * app's Run (TA-6); this PC prompts nothing.
 */
export function toolConsentGate(
  store: ToolConsentStore,
  events: ToolConsentEvents,
  now: () => Date = () => new Date(),
  sdkTrust: SdkTrust = ownerAnswerForSdk(store),
): ToolConsentGate {
  return {
    check(turn, level) {
      const tool = turn.run.tool.ref;
      const sdk = sdkDigestOf(turn.run.sdk.files);
      const toolAnswer = store.answerFor(tool);
      const sdkAnswer = sdkTrust(turn.run.sdk, sdk);
      const decision = consentDecision(turn.approval === "automatic" ? "never_asks" : level, toolAnswer, sdkAnswer);
      if (decision !== "ask") return { decision };
      const at = now();
      const offer = libraryOfferOf(turn, at);
      if (offer !== null) store.recordLibraryOffer(offer);
      const unanswered: ConsentTarget = { ...(toolAnswer === null ? { tool_ref: tool } : {}), ...(sdkAnswer === null ? { sdk_digest: sdk } : {}) };
      // The server sends a waiting turn again until it runs: the owner is asked once, and a
      // request that still waits on what this run needs keeps its ID and its target.
      const open = store.openRequests().find((existing) => covers(existing.target, unanswered, tool, sdk));
      const { request, ask } = askedAgain(consentRequestOf(turn, offer, at, open?.target ?? unanswered), open, turn, at);
      store.recordRequest(request);
      if (open === undefined) events.onRequest(request);
      return { decision: "ask", pending: pendingApprovalOf(request, ask) };
    },
  };
}

/**
 * Whether an open request answers for this run: it asks about nothing but this run's tool
 * version and SDK, and about every key of them still unanswered. Its other keys are approved,
 * since a declined key closes a request.
 */
function covers(target: ConsentTarget, unanswered: ConsentTarget, tool: string, sdk: string): boolean {
  const ownKeys = (target.tool_ref === undefined || target.tool_ref === tool) && (target.sdk_digest === undefined || target.sdk_digest === sdk);
  return ownKeys && (unanswered.tool_ref === undefined || target.tool_ref !== undefined) && (unanswered.sdk_digest === undefined || target.sdk_digest !== undefined);
}
