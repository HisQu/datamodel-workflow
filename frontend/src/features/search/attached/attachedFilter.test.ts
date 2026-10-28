import { describe, expect, it } from "vitest";
import { ANY_ATTACHED, type AttachedChoices } from "../../../api/content/searchApi";
import { facetsOf, findFacets, narrowingCount, withFacet, withKindChoice, withoutFacet, type AttachedFacet } from "./attachedFilter";

const ANNOTATION = "https://w3id.org/hisqu/dmw/process#Annotation";
const ABBOT = "https://dmw.example.org/model#Abbot";
const CHOICES: AttachedChoices = {
  kinds: [{ kind: ANNOTATION, documents: 2 }],
  labels: [{ label: "list-1#person", labelList: `list-1@${"1".repeat(40)}`, key: "person", documents: 2 }],
  terms: [{ term: ABBOT, documents: 1 }],
};

function facetsNamed(names: ReadonlyMap<string, string>): [AttachedFacet, AttachedFacet] {
  const [label, term] = facetsOf(CHOICES, names);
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
});
