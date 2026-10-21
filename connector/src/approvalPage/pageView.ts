import type { ToolConsentConfiguration } from "../config/generated/connectorConfiguration.js";
import type { LibraryOffer, ToolConsentAnswer, ToolConsentRecord, ToolConsentRequest, ToolConsentStore } from "../tools/consent/consentStore.js";
import { describeRule } from "../tools/consent/autoApproval.js";
import { requestRows, toolRows, vouchOf, type DetailRow } from "../tools/consent/describeTool.js";
import type { ToolDetails } from "../tools/consent/toolDetails.js";

/** A tool as the page shows it: its details, plus the lines the terminal shows too. */
type Shown<T extends ToolDetails> = T & { readonly rows: readonly DetailRow[]; readonly vouch: ReturnType<typeof vouchOf> };

export interface LibraryOfferView extends Omit<LibraryOffer, "tools"> {
  readonly tools: readonly Shown<ToolDetails & { readonly answer: ToolConsentAnswer | null }>[];
  readonly unanswered: number;
}

/** What the page shows: everything comes from the consent store on this PC. */
export interface ApprovalPageView {
  readonly waiting: readonly Shown<ToolConsentRequest>[];
  readonly libraries: readonly LibraryOfferView[];
  /** Newest first. */
  readonly answers: readonly ToolConsentRecord[];
  readonly rule: { readonly on: boolean; readonly summary: string };
  readonly mode: ToolConsentConfiguration["mode"];
}

export function approvalPageView(store: ToolConsentStore, settings: ToolConsentConfiguration): ApprovalPageView {
  const answers = store.answers();
  const answerOf = new Map(answers.map((record) => [record.tool_ref, record.answer]));
  const rule = settings.auto_approve;
  return {
    waiting: store.openRequests().map((request) => ({ ...request, rows: [...toolRows(request), ...requestRows(request)], vouch: vouchOf(request) })),
    libraries: store.openLibraryOffers().map((offer) => {
      const tools = offer.tools.map((tool) => ({ ...tool, answer: answerOf.get(tool.tool_ref) ?? null, rows: toolRows(tool), vouch: vouchOf(tool) }));
      return { ...offer, tools, unanswered: tools.filter((tool) => tool.answer === null).length };
    }),
    answers: [...answers].reverse(),
    rule: { on: rule.libraries.length > 0, summary: describeRule(rule) },
    mode: settings.mode,
  };
}

export type PageAction =
  | { readonly kind: "answer"; readonly tool_ref: string; readonly answer: ToolConsentAnswer }
  | { readonly kind: "approve_library"; readonly version: string }
  | { readonly kind: "forget"; readonly tool_ref: string };

/** Parses a write's JSON body; `null` if it is not one of the page's actions. */
export function pageActionOf(path: string, body: unknown): PageAction | null {
  if (body === null || typeof body !== "object") return null;
  const fields = body as Record<string, unknown>;
  const text = (name: string): string | null => {
    const value = fields[name];
    return typeof value === "string" && value.length > 0 && value.length <= 200 ? value : null;
  };
  const toolRef = text("tool_ref");
  switch (path) {
    case "/api/answer": {
      const answer = fields["answer"];
      return toolRef !== null && (answer === "approved" || answer === "denied") ? { kind: "answer", tool_ref: toolRef, answer } : null;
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

/**
 * Applies the owner's click; whether it named something the page offers. Only tool
 * versions this PC was asked about, or already answered, can be answered: the page never
 * approves a version the connector has not seen.
 */
export function applyPageAction(store: ToolConsentStore, action: PageAction, now: Date): boolean {
  switch (action.kind) {
    case "answer": {
      const name = knownToolName(store, action.tool_ref);
      if (name === null) return false;
      store.answer(action.tool_ref, name, action.answer, now, "page");
      return true;
    }
    case "approve_library":
      return store.approveLibrary(action.version, now) !== null;
    case "forget":
      return store.forget(action.tool_ref);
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
