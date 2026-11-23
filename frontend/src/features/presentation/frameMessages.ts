import type { AcceptedResult } from "../../api/knowledgeData/lensDecoders";

/** What a framed presentation page posts when a term link or a statement is clicked: an IRI.
 * The page's tool writes it (the presentation's `term_link`, its statement cards); the app
 * opens the term at the page's data model version, or the statement's result. */
const TERM_MESSAGE_TYPE = "dmw-term";
const STATEMENT_MESSAGE_TYPE = "dmw-statement";
const MAXIMUM_IRI_LENGTH = 2000;
const ABSOLUTE_IRI = /^[A-Za-z][A-Za-z0-9+.-]*:[^\s<>"{}|\\`^]+$/;

/** The IRI a term message names, or `null` for anything else the page might post. */
export function termOfMessage(data: unknown): string | null {
  return iriOfMessage(data, TERM_MESSAGE_TYPE);
}

/** The IRI a statement message names, or `null` for anything else the page might post. */
export function statementOfMessage(data: unknown): string | null {
  return iriOfMessage(data, STATEMENT_MESSAGE_TYPE);
}

/**
 * The accepted result a statement is one of, among those the document shows: only a statement
 * of this document opens its result; any other IRI a page posts opens nothing.
 */
export function resultOfStatement<Result extends Pick<AcceptedResult, "statements">>(statement: string, results: readonly Result[]): Result | null {
  return results.find((result) => result.statements.some((each) => each.iri === statement)) ?? null;
}

const HEIGHT_MESSAGE_TYPE = "dmw-presentation-height";
const MAXIMUM_PAGE_HEIGHT = 1_000_000;

/** The page's content height in CSS pixels, which the frame takes so the workspace alone
 * scrolls; `null` for anything else, or a height that is not a bounded positive whole number. */
export function heightOfMessage(data: unknown): number | null {
  if (typeof data !== "object" || data === null) return null;
  const message = data as Readonly<Record<string, unknown>>;
  const height = message["height"];
  if (message["type"] !== HEIGHT_MESSAGE_TYPE || typeof height !== "number") return null;
  return Number.isInteger(height) && height > 0 && height <= MAXIMUM_PAGE_HEIGHT ? height : null;
}

function iriOfMessage(data: unknown, type: string): string | null {
  if (typeof data !== "object" || data === null) return null;
  const message = data as Readonly<Record<string, unknown>>;
  const iri = message["iri"];
  if (message["type"] !== type || typeof iri !== "string") return null;
  return iri.length <= MAXIMUM_IRI_LENGTH && ABSOLUTE_IRI.test(iri) ? iri : null;
}
