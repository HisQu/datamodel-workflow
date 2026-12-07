// Spec: usability round 6 on the b88 sandbox, P1 (4 Nov 21:30 brief, item 1): a change set's item card in a Run showed
// "Changed fields: inference, question, tags", the item's internal field names. Names and labels show; raw values go
// behind the existing "Technical details" fold.
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { beforeAll, expect, it, vi } from "vitest";
import type { ItemChange, Review } from "../../../api/content/reviewDecoders";
import i18n from "../../../i18n";
import ItemUnit from "./ItemUnit";

vi.mock("../conflicts/conflictTermNames", () => ({ useReviewTermNames: () => ({}) }));

const QUESTION: ItemChange = {
  kind: "competency_question",
  itemId: "0192f0c6-0000-7000-8000-0000000000e1",
  change: "added",
  name: "Which fictional persons asked for a dispensation?",
  oldReference: null,
  newReference: null,
  triples: null,
  changedFields: ["inference", "question", "tags"],
  librarySource: null,
} as unknown as ItemChange;

beforeAll(async () => {
  await i18n.changeLanguage("de");
});

it("keeps an item's changed field names under its technical details", () => {
  const markup = renderToStaticMarkup(createElement(MemoryRouter, null, createElement(ItemUnit, { item: QUESTION, review: {} as Review, edits: null })));
  const folded = /<details[^>]*>.*<\/details>/su.exec(markup)?.[0] ?? "";
  const visible = markup.replace(folded, "");

  expect(visible).toContain("Which fictional persons asked for a dispensation?");
  expect(visible).not.toContain("inference");
  expect(folded).toContain(i18n.t("reviews.curation.technical"));
  expect(folded).toContain("inference, question, tags");
});
