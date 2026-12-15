import type { Review } from "../../../api/content/reviewDecoders";
import { inLanguage } from "../../../shared/formatting/inLanguage";

/**
 * The review with each changed item named in the reader's `language`, as the item pages and the Run's steps name it
 * (processes.md P-21): its translated name, else its own (14 Dec: a German review read "Extract person names" beside
 * the Run's "Personennamen gewinnen"). Applied where the review loads, so every part of the page names it alike.
 */
export function withReaderNames(review: Review, language: string): Review {
  return {
    ...review,
    items: review.items.map((item) => {
      const name = inLanguage(item.translatedNames, language);
      return name === undefined || name === "" ? item : { ...item, name };
    }),
  };
}
