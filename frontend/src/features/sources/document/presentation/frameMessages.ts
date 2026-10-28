/** What a framed presentation page posts when a term link or a statement is clicked: an IRI.
 * The page's tool writes it (the presentation's `term_link`, its statement cards); the app
 * opens the term at the page's model version, or the statement's result. */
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
 * The result a statement belongs to, among the document's results: a statement's IRI lies
 * below its result's (knowledge-data K-4). Only a result of this document opens; any other
 * IRI a page posts opens nothing.
 */
export function resultOfStatement<Result extends { readonly iri: string }>(statement: string, results: readonly Result[]): Result | null {
  return results.find((result) => statement.startsWith(`${result.iri}/statements/`)) ?? null;
}

function iriOfMessage(data: unknown, type: string): string | null {
  if (typeof data !== "object" || data === null) return null;
  const message = data as Readonly<Record<string, unknown>>;
  const iri = message["iri"];
  if (message["type"] !== type || typeof iri !== "string") return null;
  return iri.length <= MAXIMUM_IRI_LENGTH && ABSOLUTE_IRI.test(iri) ? iri : null;
}
