import { expect, it } from "vitest";
import { regestParts } from "../regestParts";
import { documentEntities, entityGroups, type EntitySource } from "./regestEntities";
import { type DocumentSegment, type JsonObject } from "../../host";
import { individualsByView } from "../../servedView";
import { servedRegest, type FixtureStatement, type Said } from "../../testing/servedRegest";
import { absorbNamedIndividuals, describeStatement, type Individual, layOutStatement, NO_VIEW_PROFILE, viewProfileOf } from "../../statements/statementModel";
import "regest-view-host";

// A fictional register entry shaped like Demo 2's extraction (VII 00441, 4 Nov): each entity introduced by a
// statement holding its mention, attestation and evidence set; a coreferent mention that names only the
// attestation; claims naming a person as participant or through its evidence set; a relation. No real person.
const EX = "http://example.invalid/fictional#";
const TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type";
const segments: DocumentSegment[] = [
  { segmentPath: "head", segmentType: "head", text: "Ortwin Fabelmann cler. Sonstwo dioc.", start: 0, end: 40 },
  { segmentPath: "subentry.1", segmentType: "subentry", text: "d. prov. de par. eccl., lis contra Elsewho", start: 40, end: 90 },
  { segmentPath: "subentry.2", segmentType: "subentry", text: "Arch. 12 fol. 3", start: 90, end: 110 },
];
const iri = (name: string) => (name.startsWith("http") ? name : `${EX}${name}`);
const triple = (subject: string, predicate: string, object: string): Said => [iri(subject), iri(predicate), iri(object)];
// Words in a part of the text; D serves only placed words, by document-wide offsets.
const span = (_segment: string, start: number, quote: string) => ({ start, end: start + quote.length, quote });
const statement = (number: number, says: Said[], words: ReturnType<typeof span>[]): FixtureStatement => ({ number, says, words });
// The statements as D serves them, laid out by the view: placed in the text, described, the individuals D pooled.
const served = (statements: readonly FixtureStatement[], parts: readonly DocumentSegment[]) => {
  const body = servedRegest([{ source: "r1", model: "c1@commit1", statements }]);
  const pool = individualsByView(body).get(null) ?? new Map<string, Individual>();
  return { placement: regestParts(parts, body.results.map((result) => ({ ...result, accepted: true }))), pool, individuals: [...pool.values()] };
};
const introduces = (entity: string, kind: string, n: number) => [
  triple(`mention${String(n)}`, TYPE, "Mention"), triple(`mention${String(n)}`, "refersTo", `attestation${String(n)}`),
  triple(`attestation${String(n)}`, TYPE, "Attestation"), triple(`attestation${String(n)}`, "attests", entity),
  triple(`attestation${String(n)}`, "context", "head"), triple(`attestation${String(n)}`, "status", "candidate"),
  triple(`set${String(n)}`, TYPE, "EvidenceSet"), triple(`set${String(n)}`, "evidences", entity), triple(entity, TYPE, kind),
];

const STATEMENTS = [
  statement(1, [triple("head", TYPE, "Fragment")], [span("head", 0, "Ortwin Fabelmann cler. Sonstwo dioc.")]),
  statement(2, introduces("ortwin", "Person", 2), [span("head", 0, "Ortwin Fabelmann")]),
  statement(3, [triple("mention3", TYPE, "Mention"), triple("mention3", "refersTo", "attestation2")], [span("subentry.1", 40, "d.")]),
  statement(4, introduces("sonstwo", "Diocese", 4), [span("head", 23, "Sonstwo dioc.")]),
  statement(5, introduces("elsewho", "Person", 5), [span("subentry.1", 75, "Elsewho")]),
  statement(6, introduces("arch12", "ArchiveUnit", 6), [span("subentry.2", 90, "Arch. 12")]),
  statement(7, [
    triple("factoid7", TYPE, "Factoid"), triple("factoid7", "assertsEvent", "provision7"), triple("provision7", TYPE, "Provision"),
    triple("provision7", "participation", "part7"), triple("part7", TYPE, "Participation"), triple("part7", "actor", "ortwin"),
    triple("factoid7", "usesSet", "set2"), triple("factoid7", "source", "head"),
  ], [span("subentry.1", 43, "prov. de par. eccl.")]),
  statement(8, [
    triple("factoid8", TYPE, "Factoid"), triple("factoid8", "assertsEvent", "lawsuit8"), triple("lawsuit8", TYPE, "Lawsuit"),
    triple("factoid8", "usesSet", "set2"), triple("factoid8", "usesSet", "set5"),
  ], [span("subentry.1", 64, "lis contra Elsewho")]),
  statement(9, [triple("ortwin", "incardinatedIn", "sonstwo")], [span("head", 17, "cler. Sonstwo dioc.")]),
];
const EVIDENCE = new Set(["Mention", "Attestation", "EvidenceSet", "Fragment"].map((name) => `${EX}${name}`));
const PARENTS = new Map([[`${EX}Diocese`, [`${EX}Place`]]]);

function sourceOf(statements: readonly FixtureStatement[]): EntitySource {
  const { placement, pool, individuals } = served(statements, segments);
  const profile = { ...NO_VIEW_PROFILE, evidenceClasses: EVIDENCE };
  const placed = [...placement.parts.values(), placement.unplaced].flat();
  const lines = absorbNamedIndividuals(placed, (item) => layOutStatement(describeStatement(item.statement, pool), profile, (term) => PARENTS.get(term) ?? []));
  const classesAbove = (classes: readonly string[]) => new Set(classes.flatMap((term) => PARENTS.get(term) ?? []));
  return {
    lines,
    individuals,
    isEvidence: (individual: Individual) => individual.classes.some((term) => EVIDENCE.has(term)),
    classesAbove,
    links: new Set([`${EX}attests`, `${EX}evidences`]),
    partOf: new Map([...placement.parts].flatMap(([segmentPath, inPart]) => inPart.map((one) => [one.key, segmentPath] as const))),
  };
}
const shortly = (groups: ReturnType<typeof entityGroups>) => groups.map((group) => [
  group.shape === null ? "other" : group.shape.classes.map((term) => term.slice(EX.length)).join("+"),
  group.cards.map((card) => card.individual.iri.slice(EX.length)),
]);

it("gives each person, place and other entity a card with its words in reading order and the lines that say something about it", () => {
  // Spec: Daniel's regest_viewer.py render_entity: per entity its mentions (the source's words, each with the
  // text it stands in) and the statements about it (involved: its participations and the evidence sets naming
  // it); a coreferent mention counts through its attestation. AB-5's Persons section; brief, 4 Nov: "each with
  // what touches it across a document's statements". A group's cards follow their IRIs, as his follow his attestations'
  // (`sorted(attestations)`; review of 25 Nov: "his order of groups and of cards within a group").
  const groups = entityGroups(sourceOf(STATEMENTS), [{ classes: [`${EX}Person`] }, { classes: [`${EX}Place`] }]);
  expect(shortly(groups)).toEqual([["Person", ["elsewho", "ortwin"]], ["Place", ["sonstwo"]], ["other", ["arch12"]]]);
  const ortwin = groups[0]?.cards[1];
  expect(ortwin?.name).toBe("Ortwin Fabelmann");
  expect(ortwin?.mentions.map((mention) => [mention.words, mention.segmentPath])).toEqual([["Ortwin Fabelmann", "head"], ["d.", "subentry.1"]]);
  expect(ortwin?.statements).toEqual(["r1#9", "r1#7", "r1#8"]);
  expect(groups[0]?.cards[0]?.statements).toEqual(["r1#8"]);
});

it("puts an entity in the group that names its class before one that names a class above it, and draws no card for the evidence layer", () => {
  // Spec: Daniel's ENTITY_KINDS ("first match wins" on the entity's own class: a diocese is a place, but listed as
  // its own kind first); C-B7 AB-5: the profile's groups. The text's fragment, which every attestation names, and
  // a status term are not entities, and link no two entities.
  const groups = entityGroups(sourceOf(STATEMENTS), [{ classes: [`${EX}Place`] }, { classes: [`${EX}Diocese`] }, { classes: [`${EX}Person`] }]);
  expect(shortly(groups)).toEqual([["Diocese", ["sonstwo"]], ["Person", ["elsewho", "ortwin"]], ["other", ["arch12"]]]);
  const elsewho = groups[1]?.cards[0];
  expect(elsewho?.mentions.map((mention) => mention.words)).toEqual(["Elsewho"]);
});

it("reaches an entity only through what stands for it, so a text that names its archive joins nothing to the archive", () => {
  // Spec: Daniel's render_entity reaches an entity through its attestations (mentions) and evidence sets (claims),
  // attestsEntity and evidencesEntity (the profile's entity links), never through the source text the claims are
  // anchored in, which in the register names its archival unit (hasLocationInArchive; Demo 2, VII 00441: Daniel's
  // viewer and these rules compared, regest-entities.logs/compare-d2-1.log). The same passage shows once.
  const archive = statement(10, [triple("head", "locationInArchive", "arch12")], [span("subentry.2", 90, "Arch. 12")]);
  const groups = entityGroups(sourceOf([...STATEMENTS, archive]), [{ classes: [`${EX}Person`] }]);
  const arch12 = groups.find((group) => group.shape === null)?.cards.find((card) => card.individual.iri === iri("arch12"));
  expect(arch12?.mentions.map((mention) => mention.words)).toEqual(["Arch. 12"]);
  expect(arch12?.statements).toEqual([]);
  expect(groups[0]?.cards[1]?.statements).toEqual(["r1#9", "r1#7", "r1#8"]);
});

it("draws no cards for a project whose profile names no groups", () => {
  // Spec: C-B7 AB-5: "a project without one gets a plain list"; the section is omitted when empty, as Daniel's.
  expect(entityGroups(sourceOf(STATEMENTS), [])).toEqual([]);
});

it("marks the exact words of an entity its own line attests, with or without a mention, and none of a claim's", () => {
  // Spec: #256 (Johannes, 30 Nov 03:32: "no exact entities for entitätenannotaion ticked ... for the ones that are not
  // shown by default"; intent map: "A mark is ... a thin coloured line under exactly the words"). An entity's own line,
  // which the view reads as no statement and folds away by default, is anchored on that entity's words; where it attests
  // the entity without a mention (a project's accepted result of 27 Nov 16:00: attestations, no mentions), the attestation
  // names whose words they are, as a mention's does. A claim's words stay the claim's. Daniel's 01482: "eccl. Bremen." an
  // Institution, "Bremen." an Ort, inside "vic. in eccl. Bremen."; here fictional.
  const text = "Fabel vic. in eccl. Sonstburg. per Elsa";
  const at = (quote: string) => text.indexOf(quote);
  const words = (number: number, triples: Said[], quote: string) => statement(number, triples, [span("subentry.1", at(quote), quote)]);
  const statements = [
    words(1, [triple("m1", TYPE, "Mention"), triple("m1", "refersTo", "ea1"), triple("ea1", TYPE, "Attestation"), triple("ea1", "attests", "fabel"), triple("fabel", TYPE, "Person")], "Fabel"),
    words(2, [triple("m2", TYPE, "Mention"), triple("m2", "refersTo", "ea2"), triple("ea2", TYPE, "Attestation"), triple("ea2", "attests", "vic"), triple("vic", TYPE, "Benefice"), triple("vic", "attachedTo", "eccl")], "vic. in eccl. Sonstburg."),
    words(3, [triple("ea3", TYPE, "Attestation"), triple("ea3", "attests", "eccl"), triple("eccl", TYPE, "Institution"), triple("eccl", "locatedIn", "burg")], "eccl. Sonstburg."),
    words(4, [triple("ea4", TYPE, "Attestation"), triple("ea4", "attests", "burg"), triple("burg", TYPE, "Place")], "Sonstburg."),
    words(5, [triple("f5", TYPE, "Factoid"), triple("f5", "assertsState", "st5"), triple("st5", TYPE, "Holding"), triple("st5", "participation", "p5"), triple("p5", "actor", "fabel"), triple("p5", "role", "vic")], text),
    // A claim whose first description is a date, so no statement card reads it, naming Fabel through his evidence set
    // (Sol review of 30 Nov: its words must not become his mark).
    words(6, [triple("d6", TYPE, "Date"), triple("d6", "calendar", "julian"), triple("f6", TYPE, "Factoid"), triple("f6", "assertsEvent", "e6"),
      triple("e6", TYPE, "Petition"), triple("f6", "usesSet", "set1"), triple("set1", TYPE, "EvidenceSet"), triple("set1", "evidences", "fabel")], text),
    // A row of evidence alone, an attestation and its evidence set on the entity's words, the entity typed in a claim
    // (orchestrator, 30 Nov 14:32, from a live Run's shape: seven such rows went unmarked).
    words(7, [triple("ea7", TYPE, "Attestation"), triple("ea7", "attests", "elsa"), triple("set7", TYPE, "EvidenceSet"), triple("set7", "evidences", "elsa"),
      triple("set7", "holdsAttestation", "ea7")], "Elsa"),
    words(8, [triple("f8", TYPE, "Factoid"), triple("f8", "assertsState", "st8"), triple("st8", TYPE, "Holding"), triple("st8", "participation", "p8"),
      triple("p8", "actor", "elsa"), triple("elsa", TYPE, "Person")], "per Elsa"),
    // A row whose attestation names Elsa beside an evidence set naming Fabel, and one whose only link is an evidence set
    // naming Fabel (Sol re-checks, 30 Nov 14:52 and 15:14): an evidence set ties evidence to a claim and says nobody's
    // words; the attestation, by the link the view names as giving words, says they are Elsa's.
    words(9, [triple("ea9", TYPE, "Attestation"), triple("ea9", "attests", "elsa"), triple("set9", TYPE, "EvidenceSet"), triple("set9", "evidences", "fabel")], "per"),
    words(10, [triple("set10", TYPE, "EvidenceSet"), triple("set10", "evidences", "fabel")], "in"),
    // Attestations of two entities in one row: whose words they are is not said.
    words(11, [triple("ea11", TYPE, "Attestation"), triple("ea11", "attests", "elsa"), triple("eb11", TYPE, "Attestation"), triple("eb11", "attests", "fabel")], "vic."),
  ];
  const view = {
    evidence: { classes: [`${EX}Mention`, `${EX}Attestation`, `${EX}EvidenceSet`] },
    mentions: [`${EX}Mention`],
    entity_links: [`${EX}attests`, `${EX}evidences`],
    entities: ["Benefice", "Institution", "Place", "Person"].map((name) => ({ classes: [`${EX}${name}`] })),
    statements: { content: [`${EX}assertsState`], participation: { property: `${EX}participation`, actor: `${EX}actor`, role: `${EX}role` } },
  };
  const spansWith = (content: JsonObject) => {
    const profile = viewProfileOf({ schema: "dmw-abox-view/1", content }) ?? NO_VIEW_PROFILE;
    const { placement, pool, individuals } = served(statements, [{ segmentPath: "subentry.1", segmentType: "subentry", text, start: 0, end: text.length }]);
    const lines = absorbNamedIndividuals([...placement.parts.values(), placement.unplaced].flat(), (item) => layOutStatement(describeStatement(item.statement, pool), profile, () => []));
    return Object.fromEntries(documentEntities({ lines, individuals, placement, profile, parentsOf: () => [] })
      .flatMap((group) => group.cards).map((card) => [card.individual.iri.slice(EX.length), card.spans.map(({ start, end }) => text.slice(start, end))]));
  };
  const own = { vic: ["vic. in eccl. Sonstburg."], eccl: ["eccl. Sonstburg."], burg: ["Sonstburg."], fabel: ["Fabel"] };
  expect(spansWith({ ...view, word_links: [`${EX}attests`] })).toEqual({ ...own, elsa: ["per", "Elsa"] });
  // The same where the view names no mention classes: the links that give words decide alone (Sol re-check, 15:57).
  const { mentions: _mentions, ...noMentions } = view;
  expect(spansWith({ ...noMentions, word_links: [`${EX}attests`] })).toEqual({ ...own, elsa: ["per", "Elsa"] });
  // A view that names no links giving words: a row of evidence alone gives none; mentions and entities' own rows still do.
  expect(spansWith(view)).toEqual({ ...own, elsa: [] });
});

it("lists a claim on the cards of its own participants alone, where the view says how statements take part", () => {
  // Spec: Daniel's `involved` (contract of 25 Nov): a statement is about the actors and roles of its own content's
  // participations, not about what its content names otherwise, such as a benefice's place.
  const claim = statement(11, [
    triple("factoid11", TYPE, "Factoid"), triple("factoid11", "assertsEvent", "event11"), triple("event11", TYPE, "Provision"),
    triple("event11", "participation", "part11"), triple("part11", "actor", "elsewho"), triple("event11", "inPlace", "sonstwo"),
  ], [span("subentry.1", 43, "prov.")]);
  const groups = [{ classes: [`${EX}Person`] }, { classes: [`${EX}Place`] }];
  const involvement = { content: new Set([`${EX}assertsEvent`]), participation: `${EX}participation`, parties: new Set([`${EX}actor`]) };
  const listed = (source: EntitySource) => entityGroups(source, groups).flatMap((group) => group.cards).filter((card) => card.statements.includes("r1#11")).map((card) => card.individual.iri);
  expect(listed(sourceOf([...STATEMENTS, claim]))).toEqual([iri("elsewho"), iri("sonstwo")]);
  expect(listed({ ...sourceOf([...STATEMENTS, claim]), involvement })).toEqual([iri("elsewho")]);
});

it("lists a claim on its participant's card when the claim also names a part of the text, and gives a text's own line no words", () => {
  // Spec: Daniel's `involved` (contract of 25 Nov) lists every live claim about an entity on its card. The conformance
  // diff of 19 Dec (viewer derivation M1) found five claims on no card at all: each also names the part of the text it is
  // stated in, as his RG IX 01338/4 states its lawsuit "in the head's addition", a part of the text (rgo:HeadAddition
  // under rgo:RGStructuralElement). A line that only describes a text still gives no entity its words (usability round
  // 5). Fictional names.
  const text = "Fabel actor litig. contra Elsa";
  const at = (quote: string) => ({ start: text.indexOf(quote), end: text.indexOf(quote) + quote.length, quote });
  const statements = [
    statement(1, [triple("fabel", TYPE, "Person")], [at("Fabel")]),
    statement(2, [triple("f2", TYPE, "Factoid"), triple("f2", "assertsState", "st2"), triple("st2", TYPE, "Lawsuit"), triple("st2", "participation", "p2"),
      triple("p2", "actor", "fabel"), triple("f2", "statedIn", "addition"), triple("addition", TYPE, "Addition")], [at(text)]),
    statement(3, [triple("part", TYPE, "Fragment"), triple("part", "names", "fabel")], [at("actor")]),
  ];
  const profile = viewProfileOf({ schema: "dmw-abox-view/1", content: {
    evidence: { classes: [`${EX}Fragment`] },
    entities: [{ classes: [`${EX}Person`] }],
    texts: { classes: [`${EX}Fragment`] },
    statements: { content: [`${EX}assertsState`], participation: { property: `${EX}participation`, actor: `${EX}actor`, role: `${EX}role` } },
  } }) ?? NO_VIEW_PROFILE;
  const parentsOf = (iri: string) => (iri === `${EX}Addition` ? [`${EX}Fragment`] : []);
  const { placement, pool, individuals } = served(statements, [{ segmentPath: "subentry.1", segmentType: "subentry", text, start: 0, end: text.length }]);
  const lines = absorbNamedIndividuals([...placement.parts.values(), placement.unplaced].flat(), (item) => layOutStatement(describeStatement(item.statement, pool), profile, parentsOf));
  const [fabel] = documentEntities({ lines, individuals, placement, profile, parentsOf }).flatMap((group) => group.cards);
  expect([fabel?.statements, fabel?.spans.map(({ start, end }) => text.slice(start, end))]).toEqual([["r1#2"], ["Fabel"]]);
});
