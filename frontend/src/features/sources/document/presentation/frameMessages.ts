/** What a framed presentation page posts when a term link is clicked: the term's IRI. The
 * page's tool writes it (RG: `render-regests.py`, its `term_link`); the app opens that term
 * at the page's model version. */
const TERM_MESSAGE_TYPE = "dmw-term";
const MAXIMUM_IRI_LENGTH = 2000;
const ABSOLUTE_IRI = /^[A-Za-z][A-Za-z0-9+.-]*:[^\s<>"{}|\\`^]+$/;

/** The IRI a message names, or `null` for anything else the page might post. */
export function termOfMessage(data: unknown): string | null {
  if (typeof data !== "object" || data === null) return null;
  const message = data as Readonly<Record<string, unknown>>;
  const iri = message["iri"];
  if (message["type"] !== TERM_MESSAGE_TYPE || typeof iri !== "string") return null;
  return iri.length <= MAXIMUM_IRI_LENGTH && ABSOLUTE_IRI.test(iri) ? iri : null;
}
