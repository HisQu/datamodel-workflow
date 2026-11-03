import type { ConsentTarget, LibraryOffer, ToolConsentAnswer, ToolConsentRecord, ToolConsentRequest, ToolConsentStore } from "../tools/consent/consentStore.js";
import { requestRows, toolRows, vouchOf, type DetailRow } from "../tools/consent/describeTool.js";
import type { ToolDetails } from "../tools/consent/toolDetails.js";
import type { PageLanguage } from "./pageTexts.js";

/** A tool as the page shows it: its details, plus the lines the terminal shows too. */
type Shown<T extends ToolDetails> = T & { readonly rows: readonly DetailRow[]; readonly vouch: ReturnType<typeof vouchOf> };

/** A waiting request, with the way back to the Thread and step that asked (TR-B1b-03). */
type ShownRequest = Shown<ToolConsentRequest> & { readonly back_url: string };

export interface LibraryOfferView extends Omit<LibraryOffer, "tools"> {
  readonly tools: readonly Shown<ToolDetails & { readonly answer: ToolConsentAnswer | null }>[];
  readonly unanswered: number;
}

/** What the page shows: everything comes from the consent store on this PC. */
export interface ApprovalPageView {
  readonly waiting: readonly ShownRequest[];
  readonly libraries: readonly LibraryOfferView[];
  /** Newest first. */
  readonly answers: readonly ToolConsentRecord[];
}

/** The web app's address of the Thread, at the step that asked when there was one (`appPaths.threadStep`). */
export function backUrlOf(webAppOrigin: string, request: Pick<ToolConsentRequest, "thread_id" | "step_key">): string {
  const thread = `${webAppOrigin}/threads/${encodeURIComponent(request.thread_id)}`;
  return request.step_key ? `${thread}?${new URLSearchParams({ step: request.step_key }).toString()}` : thread;
}

/** The view in the page's language: the tool rows and who vouches are worded for it. */
export function approvalPageView(store: ToolConsentStore, webAppOrigin: string, language: PageLanguage = "en"): ApprovalPageView {
  const answers = store.answers();
  const answerOf = new Map(answers.map((record) => [record.tool_ref, record.answer]));
  return {
    waiting: store.openRequests().map((request) => ({
      ...request,
      // Stored before the tool's own words were kept: none to show.
      description: request.description ?? null,
      rows: [...toolRows(request, language), ...requestRows(request, language)],
      vouch: vouchOf(request, language),
      back_url: backUrlOf(webAppOrigin, request),
    })),
    libraries: store.openLibraryOffers().map((offer) => {
      const tools = offer.tools.map((tool) => ({ ...tool, description: tool.description ?? null, answer: answerOf.get(tool.tool_ref) ?? null, rows: toolRows(tool, language), vouch: vouchOf(tool, language) }));
      return { ...offer, tools, unanswered: tools.filter((tool) => tool.answer === null).length };
    }),
    answers: [...answers].reverse(),
  };
}

export type PageAction =
  /** An answer on the list of answers: the owner changes the answer to a tool version. */
  | { readonly kind: "answer"; readonly tool_ref: string; readonly answer: ToolConsentAnswer }
  /** An answer on a waiting card: it counts only while that request still waits, for exactly what it asks about (the first answer wins, TA-6, design I-3). */
  | { readonly kind: "answer_waiting"; readonly target: ConsentTarget; readonly answer: ToolConsentAnswer }
  | { readonly kind: "approve_library"; readonly version: string }
  | { readonly kind: "forget"; readonly tool_ref: string };

/** Parses a write's JSON body; `null` if it is not one of the page's actions. */
export function pageActionOf(path: string, body: unknown): PageAction | null {
  if (body === null || typeof body !== "object") return null;
  const fields = body as Record<string, unknown>;
  const text = (name: string, from: Record<string, unknown> = fields): string | null => {
    const value = from[name];
    return typeof value === "string" && value.length > 0 && value.length <= 200 ? value : null;
  };
  const toolRef = text("tool_ref");
  switch (path) {
    case "/api/answer": {
      const answer = fields["answer"];
      if (toolRef === null || (answer !== "approved" && answer !== "denied")) return null;
      if (fields["waiting_only"] !== true) return { kind: "answer", tool_ref: toolRef, answer };
      // A card names its request's target; without one, the target of a request stored before SDKs were asked about.
      const shown = fields["target"];
      if (shown === undefined) return { kind: "answer_waiting", target: { tool_ref: toolRef }, answer };
      if (shown === null || typeof shown !== "object") return null;
      const tool = text("tool_ref", shown as Record<string, unknown>);
      const sdk = text("sdk_digest", shown as Record<string, unknown>);
      return tool === null && sdk === null ? null : { kind: "answer_waiting", target: { ...(tool === null ? {} : { tool_ref: tool }), ...(sdk === null ? {} : { sdk_digest: sdk }) }, answer };
    }
    case "/api/library": {
      const version = text("version");
      return version === null ? null : { kind: "approve_library", version };
    }
    case "/api/forget":
      return toolRef === null ? null : { kind: "forget", tool_ref: toolRef };
    default:
      return null;
  }
}

/** What came of the owner's click: done, not something the page offers, or a card answered elsewhere first. */
export type PageActionResult = "applied" | "not_offered" | "answered_meanwhile";

/**
 * Applies the owner's click. Only tool versions this PC was asked about, or already
 * answered, can be answered: the page never approves a version the connector has not seen.
 * A waiting card's answer comes too late once the version was answered in the terminal or
 * the web app; changing a given answer stays possible from the list of answers.
 */
export function applyPageAction(store: ToolConsentStore, action: PageAction, now: Date): PageActionResult {
  switch (action.kind) {
    case "answer": {
      const name = knownToolName(store, action.tool_ref);
      if (name === null) return "not_offered";
      store.answer(action.tool_ref, name, action.answer, now, "page");
      return "applied";
    }
    case "answer_waiting":
      return store.answerWhileWaiting(action.target, action.answer, now, "page") ? "applied" : "answered_meanwhile";
    case "approve_library":
      return store.approveLibrary(action.version, now) === null ? "not_offered" : "applied";
    case "forget":
      return store.forget(action.tool_ref) ? "applied" : "not_offered";
  }
}

function knownToolName(store: ToolConsentStore, toolRef: string): string | null {
  const known = [
    ...store.openRequests(),
    ...store.libraryOffers().flatMap((offer) => offer.tools),
    ...store.answers(),
  ];
  return known.find((tool) => tool.tool_ref === toolRef)?.tool_name ?? null;
}
