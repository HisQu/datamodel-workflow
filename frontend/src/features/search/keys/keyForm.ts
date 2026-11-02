import { storedChoice } from "../../../shared/storage/storedChoice";

/**
 * How the Documents screen writes documents' keys (F136; v1's "Kurz-ID Format"): in full, as
 * imported, or in the short form its corpus declares (`3/134` for `10300134`). One choice for
 * every corpus, kept in this browser; in full at first, as v1 had it.
 */
export type KeyForm = "full" | "short";

const KEY_FORM = storedChoice<KeyForm>("dmw.documentKeyForm", ["full", "short"], "full");

export const useKeyForm = KEY_FORM.use;
export const setKeyForm = KEY_FORM.set;

/** A document's key in `form`: its short form where its corpus writes one, else in full. */
export function shownKey(document: { readonly key: string; readonly shortKey: string | null }, form: KeyForm): string {
  return form === "short" && document.shortKey !== null ? document.shortKey : document.key;
}
