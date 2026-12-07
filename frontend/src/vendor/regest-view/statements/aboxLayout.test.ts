import { describe, expect, it } from "vitest";
import { individualsByView, type ServedStatement } from "../servedView";
import { LABEL, servedRegest, text, TYPE, type FixtureStatement, type Said } from "../testing/servedRegest";
import { type AboxViewProfile, absorbNamedIndividuals, describeStatement, type Individual, layOutStatement, type NestedDescription, nestSaid, NO_VIEW_PROFILE, saidFirst, type StatementLayout, viewProfileOf } from "./statementModel";
import "regest-view-host";

// A fictional model in the shape of a factoid ontology with an evidence layer (mentions, attestations,
// evidence sets, the entry's parts, a status on each claim); no real person, source or term.
const MODEL = "http://fictional.example.invalid/factoids#";
const ENTITY = "http://dmw.example.invalid/id/extractions/t1/4/entities/";
const line = (subject: string, predicate: string, object: Said[2]): Said => [`${ENTITY}${subject}`, predicate, object];
const statement = (number: number, says: Said[], note = ""): FixtureStatement => ({ number, says, note, words: [{ start: number, end: number + 5, quote: "Ortwin" }] });
// The statements as D serves them, the status a term of the data model, and the individuals they describe.
const serve = (fixtures: readonly FixtureStatement[]): { readonly statements: readonly ServedStatement[]; readonly individuals: ReadonlyMap<string, Individual> } => {
  const body = servedRegest([{ source: "t1#4", statements: fixtures }], { terms: { [`${MODEL}candidate`]: {} } });
  return { statements: body.results[0]?.statements ?? [], individuals: individualsByView(body).get(null) ?? new Map() };
};
const PROFILE: AboxViewProfile = {
  evidenceClasses: new Set([`${MODEL}Mention`, `${MODEL}Attestation`, `${MODEL}EvidenceSet`, `${MODEL}EntryPart`]),
  evidenceProperties: new Set([`${MODEL}hasStatus`]),
  statements: null,
  entities: [],
  entityLinks: new Set(),
  conclusions: null,
  texts: null,
  dates: null,
  amounts: null,
};
// The data model's parents: an explicit mention is a mention; a regest is a part of the entry.
const PARENTS: Record<string, string[]> = { [`${MODEL}ExplicitMention`]: [`${MODEL}Mention`], [`${MODEL}Regest`]: [`${MODEL}EntryPart`] };
const parentsOf = (iri: string) => PARENTS[iri] ?? [];

// One person with the layers the conventions ask for, and one claim about them, as an agent writes them.
const person = statement(1, [
  line("ortwin", TYPE, `${MODEL}Person`), line("ortwin", LABEL, text("Ortwin Fabelmann")),
  line("att", TYPE, `${MODEL}Attestation`), line("att", `${MODEL}attests`, `${ENTITY}ortwin`), line("att", `${MODEL}hasStatus`, `${MODEL}candidate`),
  line("mention", TYPE, `${MODEL}ExplicitMention`), line("mention", `${MODEL}refersTo`, `${ENTITY}att`), line("mention", `${MODEL}surfaceForm`, text("Ortwin")),
], "Source-near entity, local attestation and mention.");
const claim = statement(2, [
  line("claim", TYPE, `${MODEL}Factoid`),
  line("claim", `${MODEL}asserts`, `${ENTITY}ordination`),
  line("claim", `${MODEL}hasSource`, `${ENTITY}regest1`),
  line("claim", `${MODEL}usesEvidenceSet`, `${ENTITY}set`),
  line("claim", `${MODEL}hasStatus`, `${MODEL}candidate`),
  line("ordination", TYPE, `${MODEL}OrdinationState`), line("ordination", `${MODEL}participant`, `${ENTITY}ortwin`),
  line("set", TYPE, `${MODEL}EvidenceSet`), line("set", `${MODEL}evidences`, `${ENTITY}ortwin`),
  line("regest1", TYPE, `${MODEL}Regest`),
]);
const { statements: [servedPerson, servedClaim], individuals } = serve([person, claim]);
const personSays = servedPerson as ServedStatement, claimSays = servedClaim as ServedStatement;
const shape = (layout: StatementLayout) => ({
  said: layout.said.map((description) => [description.individual.iri.split("/").at(-1), description.rows.map((row) => row.property.split("#")[1])]),
  evidence: layout.evidence.map((description) => [description.individual.iri.split("/").at(-1), description.rows.map((row) => row.property.split("#")[1])]),
});

describe("a statement's evidence folds by its project's view profile (AB-5)", () => {
  it("shows what a statement says and sets its evidence apart, losing no row", () => {
    // Spec: Johannes, 4 Nov 06:51, "clarity and focus"; the brief: the claims first, the evidence on demand.
    // The profile names the evidence layer: an individual of an evidence class or a class under one (an explicit
    // mention is a mention) is evidence with all its rows; so is a row of an evidence property (the status), or one
    // whose every value is evidence (the claim's source part, its evidence set). The rest is what it says.
    const layouts = [personSays, claimSays].map((each) => layOutStatement(describeStatement(each, individuals), PROFILE, parentsOf));
    expect(layouts.map(shape)).toEqual([
      { said: [["ortwin", []]], evidence: [["att", ["attests", "hasStatus"]], ["mention", ["refersTo", "surfaceForm"]]] },
      {
        said: [["claim", ["asserts"]], ["ordination", ["participant"]]],
        evidence: [["claim", ["hasSource", "usesEvidenceSet", "hasStatus"]], ["set", ["evidences"]], ["regest1", []]],
      },
    ]);
    // shows every row open for a project without a profile.
    {
      // Spec: AB-5: "a project without one gets a plain list"; DMW names no project's classes.
      const layout = layOutStatement(describeStatement(claimSays, individuals), NO_VIEW_PROFILE, parentsOf);
      expect(layout.evidence).toEqual([]);
      expect(layout.said.flatMap((description) => description.rows)).toHaveLength(6);
    }
  });

  it("keeps a class under an evidence class open until the data model's parents are read", () => {
    // Spec: AB-5 decides by the data model, not by names: without its parents, an explicit mention is not known to
    // be a mention, so it shows rather than being hidden on a guess.
    const layout = layOutStatement(describeStatement(personSays, individuals), PROFILE, () => []);
    expect(shape(layout).said.map(([iri]) => iri)).toEqual(["ortwin", "mention"]);
  });
});

it("reads a part's lines that say something first, and those that are only evidence after them", () => {
  // Spec: the brief, 4 Nov: "the claims first, the evidence on demand"; a line that only holds evidence (the entry's
  // structure, its extraction run) showed as a bare fold above the claims on Demo 2's accept step.
  const structure = statement(3, [line("regest1", TYPE, `${MODEL}Regest`)]);
  const all = serve([structure, person, claim]);
  const keyed = all.statements.map((each) => ({ key: String(each.number), statement: each }));
  const shown = saidFirst(absorbNamedIndividuals(keyed, (item) => layOutStatement(describeStatement(item.statement, all.individuals), PROFILE, parentsOf)));
  expect(shown.map((item) => item.shown.key)).toEqual(["1", "2", "3"]);
});

it("reads a claim as one whole: what a statement describes sits under the value that names it", () => {
  // Spec: usability round 1 (4 Nov), P2: one fact spread over flat cards (factoid, event, participations) that the reader
  // joins by matching long labels; "show one nested claim per event, with its actors and roles inside".
  const { said } = layOutStatement(describeStatement(claimSays, individuals), PROFILE, parentsOf);
  const shape = (nested: readonly NestedDescription[]): unknown => nested.map((description) => [
    description.individual.iri.split("/").at(-1),
    description.rows.map((row) => [row.property.split("#")[1], row.values.map((value) => (value.kind === "nested" ? shape([value.description]) : value.kind))]),
  ]);
  expect(shape(nestSaid(said))).toEqual([
    ["claim", [["asserts", [[["ordination", [["participant", ["individual"]]]]]]]]],
  ]);
});

describe("absorption and layout agree (Sol review R1, 4 Nov)", () => {
  // A person named in a statement of its own, and their attestation in another: the attestation is evidence.
  const named = statement(1, [line("ada", TYPE, `${MODEL}Person`), line("ada", LABEL, text("Ada Fictional"))]);
  const attested = statement(2, [line("att2", TYPE, `${MODEL}Attestation`), line("att2", `${MODEL}attests`, `${ENTITY}ada`)]);
  const petition = statement(3, [line("petition", TYPE, `${MODEL}Petition`), line("petition", `${MODEL}petitioner`, `${ENTITY}ada`)]);
  const both = serve([named, attested, petition]);
  const [namedSays, attestedSays, petitionSays] = both.statements as [ServedStatement, ServedStatement, ServedStatement];
  const layOut = (item: { statement: ServedStatement }) => layOutStatement(describeStatement(item.statement, both.individuals), PROFILE, parentsOf);
  const keyed = (each: ServedStatement) => ({ key: String(each.number), statement: each });

  it("never hides a name under another statement's evidence", () => {
    // Spec: Sol review R1: absorbed into an evidence-only statement, the person's only shown name would be folded.
    // A value under the evidence doesn't show the name, so the naming statement keeps its line.
    const shown = absorbNamedIndividuals([namedSays, attestedSays].map(keyed), layOut);
    expect(shown.map((item) => [item.shown.key, item.absorbed.map((absorbed) => absorbed.key)])).toEqual([["1", []], ["2", []]]);
  });

  it("still shows a name by the open value that gives it", () => {
    // Spec: O-1, "condense and nonredundant": a claim that shows the person open takes the naming statement.
    const shown = absorbNamedIndividuals([namedSays, attestedSays, petitionSays].map(keyed), layOut);
    expect(shown.map((item) => [item.shown.key, item.absorbed.map((absorbed) => absorbed.key)])).toEqual([["2", []], ["3", ["1"]]]);
  });
});

describe("a project's view profile is read from the artifact it binds (AB-5)", () => {
  it("reads the classes and properties of a dmw-abox-view/1 artifact, and nothing from any other", () => {
    // Spec: AB-5: the profile is data, `dmw-abox-view/1`; an artifact of another schema is no view (document-view.md DV-5).
    const content = { evidence: { classes: [`${MODEL}Mention`], properties: [`${MODEL}hasStatus`] } };
    expect(viewProfileOf({ schema: "dmw-abox-view/1", content })).toEqual({ evidenceClasses: new Set([`${MODEL}Mention`]), evidenceProperties: new Set([`${MODEL}hasStatus`]), statements: null, entities: [], entityLinks: new Set(), conclusions: null, texts: null, dates: null, amounts: null });
    expect(viewProfileOf({ schema: "dmw-term-properties/1", content })).toBeNull();
    expect(viewProfileOf(null)).toBeNull();
  });

  it("reads its entity groups, in order with their titles, and how a conclusion names its premises", () => {
    // Spec: Daniel's viewer, the bar (4 Nov): titled groups of entity cards and conclusions with their premises, as
    // data in the profile (abox-view.md AB-5), for the entity cards and conclusions after the texts.
    const content = {
      evidence: { classes: [`${MODEL}Mention`] },
      entities: [{ classes: [`${MODEL}Person`], title: [{ language: "de", text: "Personen" }] }, { classes: [`${MODEL}Place`] }],
      entity_links: [`${MODEL}attests`],
      conclusions: { premises: `${MODEL}derivedFrom` },
    };
    const profile = viewProfileOf({ schema: "dmw-abox-view/1", content });
    expect(profile?.entities).toEqual([{ classes: [`${MODEL}Person`], title: [{ language: "de", text: "Personen" }] }, { classes: [`${MODEL}Place`], title: [] }]);
    expect(profile?.conclusions).toEqual({ premises: `${MODEL}derivedFrom` });
    expect(profile?.entityLinks).toEqual(new Set([`${MODEL}attests`]));
    expect(profile?.entityLayer).toBeUndefined();
  });

  it("takes the name of a project's entity marks from its view, in each language it gives", () => {
    // Spec: Johannes, 25 Nov 02:23: "we ave the viewer on a DMW level", a project's own words at its level: the layer's
    // name is the project's, DMW keeps a general word for a project that names none.
    const entityLayer = [{ language: "en", text: "Entity annotation" }, { language: "de", text: "Entitätsannotation" }];
    const profile = viewProfileOf({ schema: "dmw-abox-view/1", content: { evidence: { classes: [] }, entity_layer: [...entityLayer, { language: "fr" }] } });
    expect(profile?.entityLayer).toEqual(entityLayer);
  });
});
