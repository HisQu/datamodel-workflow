import { describe, expect, it } from "vitest";
import type { TermCard } from "../../../api/content/ontologyApi";
import type { TermCards } from "../../ontology";
import { runLinkKind } from "./runLinks";

const NS = "https://example.invalid/fictional-model#";
const EXTENSION = "https://example.invalid/fictional-extension#";
const DOCS = "https://example.invalid/docs/modelling-guide";
const card = (iri: string): TermCard => ({
  iri,
  kind: "class",
  labels: [{ text: "Fictional", language: "en" }],
  definitions: [],
  parents: [],
  domain: [],
  range: [],
  module: "core@a",
  deprecated: false,
  replacedBy: [],
});
const CARDS: TermCards = new Map([`${NS}Person`, `${NS}Place`].map((iri) => [iri, card(iri)]));
/** The namespaces the model's modules declare: its own, and an extension with no term yet. */
const DECLARED: ReadonlySet<string> = new Set([NS, EXTENSION]);

// Spec: Johannes, 4 Nov 15:59/16:00 ("Stop showing we can register later, we should not assume things that aren't
// there yet" / "So just the recommendation that grilling gave me": "DMW stops showing addresses that lead nowhere as
// clickable links"). Which IRIs are the model's comes from the model data, never a list in code.
describe("a link in a Run's text", () => {
  it("is a term DMW knows when the model at the Run's version has it", () => {
    expect(runLinkKind(`${NS}Person`, CARDS, DECLARED)).toBe("term");
  });

  it("is an address DMW can't vouch for when it is in the model's namespace but not a term of it", () => {
    expect(runLinkKind(`${NS}ProposedTerm`, CARDS, new Set())).toBe("unvouched");
    // The orchestrator's b89 decision (19:10, relaxing its rule of 16:21): the model's modules declare their
    // namespaces, a project's own extension too before its first term; an unknown address there is plain text.
    // is an address DMW can't vouch for when it is in a declared namespace with no term yet.
    expect(runLinkKind(`${EXTENSION}ProposedTerm`, CARDS, DECLARED)).toBe("unvouched");
  });

  // The relaxation's point: a docs address an agent writes bare is a link again.
  it("stays a link outside the model's namespaces, bare or not, and as an anchor", () => {
    expect(runLinkKind(DOCS, CARDS, DECLARED)).toBe("web");
    expect(runLinkKind("#a-heading", CARDS, DECLARED)).toBe("web");
  });

  // Sol round 1 (S2): before the model says what an address is, or when it can't be read, nothing is vouched for; a
  // heading's own anchor in the same text stays a link.
  it("vouches for no address while the model isn't known, but keeps an anchor in the text", () => {
    expect(runLinkKind(`${NS}ProposedTerm`, null, new Set())).toBe("unvouched");
    expect(runLinkKind(DOCS, null, new Set())).toBe("unvouched");
    expect(runLinkKind("#a-heading", null, new Set())).toBe("web");
  });
});
