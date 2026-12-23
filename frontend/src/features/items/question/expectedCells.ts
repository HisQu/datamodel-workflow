import { parseNTriplesTerm } from "../../../shared/rdf/nTriples";
import { iriLocalName } from "../../../shared/references/shortReferences";

/** A cell of a question's expected results as people read it: a term by its name, a value as its text; `null` where the
 * result leaves the place empty. `whole` is the term as the question holds it, for the hover. */
export interface ExpectedCell {
  readonly text: string;
  readonly whole: string;
}

export function expectedCell(stored: string | null): ExpectedCell | null {
  if (stored === null) return null;
  const term = parseNTriplesTerm(stored);
  if (term?.kind === "iri") return { text: iriLocalName(term.iri), whole: term.iri };
  if (term?.kind === "literal") {
    return { text: term.language === null ? term.text : `${term.text} (${term.language})`, whole: term.text };
  }
  return { text: stored, whole: stored };
}
