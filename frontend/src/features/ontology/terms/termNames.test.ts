import { expect, it } from "vitest";
import type { OntologyTermListing, TermCard } from "../../../api/content/ontologyApi";
import { declaredNamespaces, termCardsOf } from "./termNames";

const card: TermCard = {
  iri: "https://example.invalid/fictional-model#Person",
  kind: "class",
  labels: [],
  definitions: [],
  parents: [],
  domain: [],
  range: [],
  module: "core@a",
  deprecated: false,
  replacedBy: [],
};
const listing: OntologyTermListing = {
  version: "content@" + "c".repeat(40),
  modules: [],
  terms: [card],
  namespaces: [
    { prefix: "ex", namespace: "https://example.invalid/fictional-model#" },
    { prefix: "ext", namespace: "https://example.invalid/fictional-extension#" },
  ],
  upstreamRepositories: [],
};

// Spec: b89, the orchestrator's decision of 4 Nov 19:10: the Run rule reads the namespaces the model's modules declare
// (the terms listing's `namespaces`) with the model's terms, from the one read of a model version, a namespace with
// no term yet too.
it("keeps the namespaces a model version declares with its term cards", () => {
  const cards = termCardsOf(listing);
  expect(cards.get(card.iri)).toBe(card);
  expect([...declaredNamespaces(cards)]).toEqual([
    "https://example.invalid/fictional-model#",
    "https://example.invalid/fictional-extension#",
  ]);
  // knows no declared namespace for cards it didn't read.
  expect(declaredNamespaces(new Map([[card.iri, card]])).size).toBe(0);
});
