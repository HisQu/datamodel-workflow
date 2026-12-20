// Spec: #250 and the Sol review of 2 Dec (S5, S6): a module's change names every term it touches, the removed ones by
// label with their change, and the statements' fold shows only when there are statements to show.
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { beforeEach, expect, it } from "vitest";
import type { TermChange } from "../../../api/content/conflictCheckDecoders";
import type { Review, TripleChanges } from "../../../api/content/reviewDecoders";
import i18n from "../../../i18n";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import ChangedTermsTree from "./ChangedTermsTree";

const EX = "http://example.invalid/fictional#";
const PRIORY: TermChange = {
  iri: `${EX}Priory`,
  kinds: ["removed"],
  labels: [{ text: "Priory", language: "en" }],
  renamedTo: null,
} as unknown as TermChange;
const REVIEW = {
  changeSet: { projectId: "0192f0c6-0000-7000-8000-0000000000a1" },
  head: "0".repeat(40),
} as unknown as Review;
const changes = (counts: { added: number; removed: number }): TripleChanges => ({
  added: Array.from(
    { length: counts.added },
    (_, index) => `<${EX}Abbey${String(index)}> <http://www.w3.org/2000/01/rdf-schema#label> "Abbey" .`,
  ),
  removed: [],
  addedCount: counts.added,
  removedCount: counts.removed,
  touchedTerms: [],
  termChanges: [PRIORY],
});
const text = (triples: TripleChanges) =>
  renderToStaticMarkup(
    withWorkspace(
      createElement(MemoryRouter, null, createElement(ChangedTermsTree, { review: REVIEW, triples, labels: {} })),
    ),
  )
    .replace(/<[^>]+>/gu, " ")
    .replace(/\s+/gu, " ");

beforeEach(async () => {
  await i18n.changeLanguage("en");
});

it("names a removed term by its label, with its change", () => {
  const markup = text(changes({ added: 1, removed: 0 }));

  expect(markup).toContain(i18n.t("reviews.item.terms.removed", { count: 1 }));
  expect(markup).toContain(`Priory ${i18n.t("reviews.curation.changes.removed")}`);
});

it("offers the statements' fold only when there are statements", () => {
  const fold = i18n.t("reviews.item.statements", { count: 2 });

  expect(text(changes({ added: 2, removed: 0 }))).toContain(fold);
  expect(text(changes({ added: 0, removed: 0 }))).not.toContain(i18n.t("reviews.item.statements", { count: 0 }));
});
