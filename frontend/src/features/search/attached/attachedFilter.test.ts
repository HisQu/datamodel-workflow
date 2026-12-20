import { describe, expect, it } from "vitest";
import { ANY_ATTACHED, type AttachedChoices } from "../../../api/content/searchApi";
import { termName, type TermCards } from "../../ontology/terms/termNames";
import {
  chosenFacets,
  facetsOf,
  findFacets,
  narrowingCount,
  placedLabelOf,
  withFacet,
  withKindChoice,
  withLabelPlace,
  withoutFacet,
  type AttachedFacet,
} from "./attachedFilter";

const ANNOTATION = "https://w3id.org/hisqu/dmw/process#Annotation";
const ABBOT = "https://dmw.example.org/model#Abbot";
const CHOICES: AttachedChoices = {
  kinds: [{ kind: ANNOTATION, documents: 2 }],
  labels: [
    {
      label: "list-1#person",
      labelList: `list-1@${"1".repeat(40)}`,
      key: "person",
      documents: 2,
      segments: { head: 2 },
    },
  ],
  statedDocuments: 0,
  terms: [{ term: ABBOT, documents: 1 }],
  termsNamedAt: null,
};

function facetsNamed(names: ReadonlyMap<string, string>): [AttachedFacet, AttachedFacet] {
  const [label, term] = facetsOf(CHOICES, names, (iri) => termName(iri, null, "en"));
  if (label === undefined || term === undefined) throw new Error("The choices hold one label and one term.");
  return [label, term];
}

// Spec: F88 with Simeon's search: every label and term named is required, and "nothing attached"
// (v1's raw regests) stands alone, as the server takes it.
describe("the attached-data filter", () => {
  it("leaves nothing attached alone, and a label or term turns it back into 'attached with'", () => {
    const [label, term] = facetsNamed(new Map());
    const nothing = withKindChoice(withFacet(ANY_ATTACHED, label), { kind: "nothing" });
    expect(nothing).toEqual({ kind: "nothing", acceptedOnly: false });
    expect(narrowingCount(nothing)).toBe(1);
    expect(withFacet(nothing, term)).toEqual({ ...ANY_ATTACHED, terms: [ABBOT] });
    expect(withoutFacet(withFacet(ANY_ATTACHED, term), term)).toEqual(ANY_ATTACHED);
  });

  it("names labels by their label list and terms by their local name, and offers only what isn't chosen", () => {
    const facets = facetsNamed(new Map([["list-1#person", "Person"]]));
    expect(facets.map((facet) => facet.name)).toEqual(["Person", "Abbot"]);
    const withPerson = withFacet(ANY_ATTACHED, facets[0]);
    expect(findFacets(facets, withPerson, "").map((facet) => facet.name)).toEqual(["Abbot"]);
    expect(findFacets(facets, ANY_ATTACHED, "per").map((facet) => facet.value)).toEqual(["list-1#person"]);
  });

  // Spec: PC-5 (F77, F94): a model term is named and found by its label in the reader's language,
  // through the one term-name owner, as ontology browsers do; its local name still finds it.
  it("places a chosen label in a kind of segment, as v1's header and subentry labels, and back", () => {
    const facets = facetsNamed(new Map([["list-1#person", "Person"]]));
    const inHead = withLabelPlace(withFacet(ANY_ATTACHED, facets[0]), "list-1#person", "head");
    expect(inHead).toEqual({ ...ANY_ATTACHED, labels: ["head:list-1#person"] });
    expect(placedLabelOf("head:list-1#person")).toEqual({ label: "list-1#person", segmentType: "head" });
    expect(placedLabelOf("list-1#a:b")).toEqual({ label: "list-1#a:b", segmentType: null });
    expect(chosenFacets(facets, inHead)).toEqual([
      { facet: facets[0], value: "head:list-1#person", segmentType: "head" },
    ]);
    // Placed in the head, Person is offered again, to be required in a subentry as well.
    expect(findFacets(facets, inHead, "").map((facet) => facet.name)).toEqual(["Person", "Abbot"]);
    const both = withLabelPlace(withFacet(inHead, facets[0]), "list-1#person", "subentry");
    expect(both).toEqual({ ...ANY_ATTACHED, labels: ["head:list-1#person", "subentry:list-1#person"] });
    expect(withLabelPlace(inHead, "head:list-1#person", null)).toEqual({ ...ANY_ATTACHED, labels: ["list-1#person"] });
    expect(withoutFacet(inHead, { kind: "label", value: "head:list-1#person" })).toEqual(ANY_ATTACHED);
  });

  it("names a model term by its label and finds it by label or local name", () => {
    const issuer = "https://dmw.example.org/model#issuer";
    const choices: AttachedChoices = {
      kinds: [],
      labels: [],
      statedDocuments: 0,
      terms: [{ term: issuer, documents: 3 }],
      termsNamedAt: null,
    };
    const cards: TermCards = new Map([
      [
        issuer,
        {
          iri: issuer,
          kind: "object_property",
          labels: [
            { text: "issuer", language: "en" },
            { text: "Aussteller", language: "de" },
          ],
          definitions: [],
          parents: [],
          domain: [],
          range: [],
          module: `module-1@${"1".repeat(40)}`,
          deprecated: false,
          replacedBy: [],
        },
      ],
    ]);
    const facets = facetsOf(choices, new Map(), (iri) => termName(iri, cards, "de"));
    expect(facets.map((facet) => facet.name)).toEqual(["Aussteller"]);
    expect(findFacets(facets, ANY_ATTACHED, "Aus").map((facet) => facet.value)).toEqual([issuer]);
    expect(findFacets(facets, ANY_ATTACHED, "issu").map((facet) => facet.value)).toEqual([issuer]);
  });
});
