import { parseDocumentVersionRef } from "../../../../shared/references/contentReferences";

/**
 * What an "Edit an item" Thread edits, as its step's `item` input names it (ADR-0031 D2): an
 * item at its exact version, or one term of an ontology module version, which the term card
 * edits in place. The input is text, so the agent in the Thread reads it as it is.
 */
export type EditedItem =
  /** `<item id>@<version>`. */
  | { readonly kind: "item"; readonly reference: string }
  /** `<module id>@<version>#<term IRI>`: the module version the term's edits go into. */
  | { readonly kind: "term"; readonly module: string; readonly iri: string };

const TERM_SEPARATOR = "#";

export function formatEditedItem(edited: EditedItem): string {
  return edited.kind === "item" ? edited.reference : `${edited.module}${TERM_SEPARATOR}${edited.iri}`;
}

/** The edited item a step's input names; `null` for text that names none. A term's IRI is absolute, so it has a scheme. */
export function parseEditedItem(text: string): EditedItem | null {
  const separator = text.indexOf(TERM_SEPARATOR);
  const reference = separator < 0 ? text : text.slice(0, separator);
  if (parseDocumentVersionRef(reference) === null) return null;
  if (separator < 0) return { kind: "item", reference };
  const iri = text.slice(separator + 1);
  return /^[A-Za-z][A-Za-z0-9+.-]*:\S+$/.test(iri) ? { kind: "term", module: reference, iri } : null;
}
