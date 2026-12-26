import { parseNTriplesTerm } from "../../../shared/rdf/nTriples";
import { iriLocalName } from "../../../shared/references/shortReferences";

/** A cell of a question's expected results as people read it: a term by its name, a value as its text with its language
 * or type, since the text "8" and the number 8 are different answers to a check; `null` where the result leaves the
 * place empty. `whole` is what the name or text stands for, for the hover. */
export interface ExpectedCell {
  readonly text: string;
  readonly whole: string;
  /** Whether it reads as an address or a value; a blank node has no name to expect. The question's check decides. */
  readonly isTerm: boolean;
}

export function expectedCell(stored: string | null): ExpectedCell | null {
  if (stored === null) return null;
  const term = parseNTriplesTerm(stored);
  if (term?.kind === "iri") return { text: iriLocalName(term.iri), whole: term.iri, isTerm: true };
  if (term?.kind === "literal") {
    const kind = term.language ?? (term.datatype === null ? null : iriLocalName(term.datatype));
    const text = kind === null ? term.text : `${term.text} (${kind})`;
    return { text, whole: term.datatype ?? term.text, isTerm: true };
  }
  return { text: stored, whole: stored, isTerm: false };
}
