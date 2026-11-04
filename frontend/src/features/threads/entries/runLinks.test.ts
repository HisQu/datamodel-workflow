import { describe, expect, it } from "vitest";
import type { TermCard } from "../../../api/content/ontologyApi";
import type { TermCards } from "../../ontology";
import { runLinkKind } from "./runLinks";

const NS = "https://example.invalid/fictional-model#";
const card = (iri: string): TermCard => ({ iri, kind: "class", labels: [{ text: "Fictional", language: "en" }], definition: null, parents: [], domain: [], range: [], module: "core@a" });
const CARDS: TermCards = new Map([`${NS}Person`, `${NS}Place`].map((iri) => [iri, card(iri)]));

// Spec: Johannes, 4 Nov 15:59/16:00 ("Stop showing we can register later, we should not assume things that aren't
// there yet" / "So just the recommendation that grilling gave me": "DMW stops showing addresses that lead nowhere as
// clickable links"). Which IRIs are the model's comes from the model data, never a list in code.
describe("a link in a Run's text", () => {
  it("is a term DMW knows when the model at the Run's version has it", () => {
    expect(runLinkKind(`${NS}Person`, CARDS)).toBe("term");
  });

  it("is an address DMW can't vouch for when it is in the model's namespace but not a term of it", () => {
    expect(runLinkKind(`${NS}ProposedTerm`, CARDS)).toBe("unvouched");
  });

  it("stays an ordinary web link outside the model's namespaces", () => {
    expect(runLinkKind("https://example.invalid/docs/modelling-guide", CARDS)).toBe("web");
    expect(runLinkKind("#a-heading", CARDS)).toBe("web");
  });

  // Sol round 1 (S2): before the model says what an address is, or when it can't be read, nothing is vouched for; a
  // heading's own anchor in the same text stays a link.
  it("vouches for no address while the model isn't known, but keeps an anchor in the text", () => {
    expect(runLinkKind(`${NS}ProposedTerm`, null)).toBe("unvouched");
    expect(runLinkKind("https://example.invalid/docs/modelling-guide", null)).toBe("unvouched");
    expect(runLinkKind("#a-heading", null)).toBe("web");
  });
});
