// @vitest-environment happy-dom
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { expect, it } from "vitest";
import i18n from "../../../i18n";
import LibraryPinningField from "./LibraryPinningField";

const HIDDEN = "0192f0e2-bbbb-7000-8000-00000000abcd";

// Spec: docs/vocabulary-review-2026-11-03.md row 15, decided 3 Nov: an ID is never shown as a name. A listed project the
// reader can't see reads "Unavailable project"; its ID stays in the details (the row's title), not in the text.
it.each([
  ["en", "Unavailable project"],
  ["de", "Nicht verfügbares Projekt"],
])("names a project the reader can't see without its ID (%s)", async (language, words) => {
  await i18n.changeLanguage(language);
  const markup = renderToStaticMarkup(
    createElement(LibraryPinningField, { pinningProjects: [HIDDEN], choices: [], onChange: () => undefined }),
  );
  const text = markup.replace(/<[^>]+>/gu, " ");
  expect(text).toContain(words);
  expect(text).not.toContain(HIDDEN);
  expect(markup).toContain(`title="${HIDDEN}"`);
});
