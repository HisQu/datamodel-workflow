import { newMessageId } from "../../protocol/identifiers.js";
import type { PendingToolApproval, ToolApprovalAnswer, ToolApprovalOutcome, ToolRunStart, WebAppAnswers } from "../../protocol/messages.js";
import type { ToolConsentAsk, ToolConsentRequest, ToolConsentStore } from "./consentStore.js";

/**
 * Answers in the DMW web app, relayed by the server (connector.md TA-6, 29 Oct; built
 * provisionally, awaiting acceptance). Pure but for `answerFromWebApp`'s write.
 *
 * The connector stays the one owner of whether a request waits. A relayed answer is taken
 * only from the account this PC is paired with, for the exact request a turn waits on (its
 * ID, the tool version and the turn's input digest), once, while that turn asks within the
 * request's lifetime, and only while the owner allows answers from the web app.
 */

/** A relayed answer must name a turn that asked within this; each attempt of a waiting turn renews it. */
export const webAppAnswerLifetimeMilliseconds = 2 * 60 * 1000;

/**
 * The request as it is stored when `turn` asks again: the waiting version keeps its ID, and
 * the turns that asked within the lifetime are kept, newest last, each once.
 */
export function askedAgain(
  request: ToolConsentRequest,
  open: ToolConsentRequest | undefined,
  turn: ToolRunStart,
  at: Date,
): { readonly request: ToolConsentRequest & { readonly request_id: string }; readonly ask: ToolConsentAsk } {
  const ask: ToolConsentAsk = { turn_id: turn.turn_id, input_digest: turn.input_digest, asked_at: at.toISOString() };
  const earlier = (open?.asks ?? []).filter((other) => other.turn_id !== turn.turn_id && isCurrent(other, at));
  return { request: { ...request, request_id: open?.request_id ?? newMessageId(), asks: [...earlier, ask] }, ask };
}

/** What `turn.rejected` reports of the request `turn` waits on. */
export function pendingApprovalOf(request: ToolConsentRequest & { readonly request_id: string }, ask: ToolConsentAsk, webAppAnswers: WebAppAnswers): PendingToolApproval {
  const { tool_ref, tool_name, description, runtime, requires_python, dependencies, author, reviewers, provenance_known, model_use, model, limits, input_kinds, workspace_files, reads_sources, sdk } = request;
  return {
    request_id: request.request_id,
    input_digest: ask.input_digest,
    expires_at: new Date(Date.parse(ask.asked_at) + webAppAnswerLifetimeMilliseconds).toISOString(),
    web_app_answers: webAppAnswers,
    tool: {
      tool_ref, tool_name, description, runtime, requires_python, dependencies: [...dependencies], author, reviewers: [...reviewers], provenance_known, model_use, model, limits, input_kinds: [...input_kinds], workspace_files: [...workspace_files], reads_sources,
      // The SDK the request also asks about, so the owner sees it wherever they answer (design T-1 (a)).
      ...(sdk === undefined || sdk === null ? {} : { sdk: { version: sdk.version, digest: sdk.digest, files: [...sdk.files] } }),
    },
  };
}

export interface WebAppAnswerContext {
  readonly webAppAnswers: WebAppAnswers;
  /** The account the server says this connector is paired with (`connection.welcome`); `null` before it said. */
  readonly pairedUserId: string | null;
  readonly now: Date;
}

/** What a relayed answer may do with the open requests: which one it answers, or why none. */
export function webAppAnswerOutcome(
  open: readonly ToolConsentRequest[],
  answer: ToolApprovalAnswer,
  context: WebAppAnswerContext,
): { readonly outcome: Exclude<ToolApprovalOutcome, "recorded"> } | { readonly outcome: "recorded"; readonly request: ToolConsentRequest } {
  if (context.webAppAnswers === "off") return { outcome: "off" };
  if (context.pairedUserId === null || answer.answered_by !== context.pairedUserId) return { outcome: "not_owner" };
  const request = open.find((candidate) => candidate.request_id === answer.request_id && candidate.tool_ref === answer.tool_ref);
  const ask = request?.asks?.find((candidate) => candidate.turn_id === answer.turn_id && candidate.input_digest === answer.input_digest);
  if (request === undefined || ask === undefined) return { outcome: "not_pending" };
  if (!isCurrent(ask, context.now)) return { outcome: "expired" };
  return { outcome: "recorded", request };
}

/**
 * Records a relayed answer as the owner's, given in the web app, if it answers a waiting
 * request, and only if no other answer came first; the answer then closes the request
 * everywhere, the page and the Thread alike.
 */
export function answerFromWebApp(store: ToolConsentStore, answer: ToolApprovalAnswer, context: WebAppAnswerContext): ToolApprovalOutcome {
  const decided = webAppAnswerOutcome(store.openRequests(), answer, context);
  if (decided.outcome !== "recorded") return decided.outcome;
  return store.answerWhileWaiting(decided.request.target, answer.answer, context.now, "web_app", answer.request_id) ? "recorded" : "not_pending";
}

function isCurrent(ask: ToolConsentAsk, now: Date): boolean {
  return now.getTime() - Date.parse(ask.asked_at) < webAppAnswerLifetimeMilliseconds;
}
