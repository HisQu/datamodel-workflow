import { describe, expect, it } from "vitest";
import type { TermCard } from "../../../api/content/ontologyApi";
import type { TermCards } from "../../ontology";
import { runLinkKind } from "./runLinks";

const NS = "https://example.invalid/fictional-model#";
const DOCS = "https://example.invalid/docs/modelling-guide";
const card = (iri: string): TermCard => ({ iri, kind: "class", labels: [{ text: "Fictional", language: "en" }], definition: null, parents: [], domain: [], range: [], module: "core@a" });
const CARDS: TermCards = new Map([`${NS}Person`, `${NS}Place`].map((iri) => [iri, card(iri)]));
const BARE = true;
const WORDED = false;

// Spec: Johannes, 4 Nov 15:59/16:00 ("Stop showing we can register later, we should not assume things that aren't
// there yet" / "So just the recommendation that grilling gave me": "DMW stops showing addresses that lead nowhere as
// clickable links"). Which IRIs are the model's comes from the model data, never a list in code.
describe("a link in a Run's text", () => {
  it("is a term DMW knows when the model at the Run's version has it, bare or worded", () => {
    expect(runLinkKind(`${NS}Person`, CARDS, BARE)).toBe("term");
    expect(runLinkKind(`${NS}Person`, CARDS, WORDED)).toBe("term");
  });

  it("is an address DMW can't vouch for when it is in the model's namespace but not a term of it", () => {
    expect(runLinkKind(`${NS}ProposedTerm`, CARDS, WORDED)).toBe("unvouched");
  });

  // The orchestrator's decision of 4 Nov 16:21 (option 2, built provisionally): no model data declares a namespace
  // such as a project's own unregistered extension, so an address the agent wrote bare that isn't a known term is plain text, wherever it
  // points. The cost: a bare docs address loses its click; written with its own words, it stays a link.
  it("is an address DMW can't vouch for when written bare and not a known term, in any namespace", () => {
    expect(runLinkKind("https://example.invalid/unregistered-extension#ProposedTerm", CARDS, BARE)).toBe("unvouched");
    expect(runLinkKind(DOCS, CARDS, BARE)).toBe("unvouched");
  });

  it("stays a link when written with its own words outside the model's namespaces, and as an anchor", () => {
    expect(runLinkKind(DOCS, CARDS, WORDED)).toBe("web");
    expect(runLinkKind("#a-heading", CARDS, WORDED)).toBe("web");
  });

  // Sol round 1 (S2): before the model says what an address is, or when it can't be read, nothing is vouched for; a
  // heading's own anchor in the same text stays a link.
  it("vouches for no address while the model isn't known, but keeps an anchor in the text", () => {
    expect(runLinkKind(`${NS}ProposedTerm`, null, WORDED)).toBe("unvouched");
    expect(runLinkKind(DOCS, null, WORDED)).toBe("unvouched");
    expect(runLinkKind("#a-heading", null, WORDED)).toBe("web");
  });
});
