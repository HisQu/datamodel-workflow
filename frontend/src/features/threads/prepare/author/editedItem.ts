import { parseDocumentVersionRef } from "../../../../shared/references/contentReferences";

/**
 * What an "Edit an item" Thread edits, as its step's `item` input names it (ADR-0031 D2): an
 * item at its exact version, or one term of an ontology module version, which the term card
 * edits in place. The input is text, so the agent in the Thread reads it as it is. Its one
 * grammar is the server's (`threads/domain/edited_items.py`); both read the cases of
 * `schema/edited-items/golden.json` the same way.
 */
export type EditedItem =
  /**
   * `<item id>@<version>`, with ` within <Workflow id>@<version>` when it is changed as that
   * Workflow version runs it: a version the project doesn't hold is then derived within it
   * (ADR-0037 D7).
   */
  | { readonly kind: "item"; readonly reference: string; readonly within?: string }
  /** `<module id>@<version>#<term IRI>`: the module version the term's edits go into. */
  | { readonly kind: "term"; readonly module: string; readonly iri: string };

const TERM_SEPARATOR = "#";
const WITHIN_SEPARATOR = " within ";

export function formatEditedItem(edited: EditedItem): string {
  if (edited.kind === "term") return `${edited.module}${TERM_SEPARATOR}${edited.iri}`;
  return edited.within === undefined ? edited.reference : `${edited.reference}${WITHIN_SEPARATOR}${edited.within}`;
}

/** The edited item a step's input names; `null` for text that names none. A term's IRI is absolute, so it has a scheme. */
export function parseEditedItem(text: string): EditedItem | null {
  const parts = text.split(WITHIN_SEPARATOR);
  if (parts.length > 1) {
    const [named = "", within = ""] = parts;
    return parts.length > 2 || parseDocumentVersionRef(named) === null || parseDocumentVersionRef(within) === null ? null : { kind: "item", reference: named, within };
  }
  const separator = text.indexOf(TERM_SEPARATOR);
  const reference = separator < 0 ? text : text.slice(0, separator);
  if (parseDocumentVersionRef(reference) === null) return null;
  if (separator < 0) return { kind: "item", reference };
  const iri = text.slice(separator + 1);
  return /^[A-Za-z][A-Za-z0-9+.-]*:\S+$/.test(iri) ? { kind: "term", module: reference, iri } : null;
}
