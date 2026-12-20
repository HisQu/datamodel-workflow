import { expect, it } from "vitest";
import type { ItemChange } from "../../../api/content/reviewDecoders";
import { fictionalReview } from "./reviewFixtures";
import { withReaderNames } from "./readerNames";

// Spec: 14 Dec image check (a new user's walk, w09/w10): a German review named items by their English source names
// while the Run named them in German. Each item shows its translation for the reader's language or its primary one,
// else its own name. Fictional data.
it("names each item in the reader's language, else by its own name", () => {
  const review = fictionalReview();
  const item = review.items[0] as ItemChange;
  const translated = {
    ...review,
    items: [{ ...item, name: "Extract person names", translatedNames: { de: "Personennamen gewinnen" } }],
  };
  expect(withReaderNames(translated, "de-DE").items[0]?.name).toBe("Personennamen gewinnen");
  expect(withReaderNames(translated, "en").items[0]?.name).toBe("Extract person names");
  expect(withReaderNames(review, "de").items[0]?.name).toBe(item.name);
});
