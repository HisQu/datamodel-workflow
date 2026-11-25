import { expect, it } from "vitest";
import type { InstanceStatement } from "../../../../../api/knowledgeData/knowledgeDataDecoders";
import { absorbNamedIndividuals, describeStatement, groupIndividuals, layOutStatement, NO_VIEW_PROFILE, type AboxViewProfile } from "../../../../knowledgeData";
import type { PlacedStatement } from "../regestParts";
import { conclusionsOf, withoutPremiseRows } from "./regestConclusions";

// A fictional vita shaped like the two inferences of Daniel's mockup vita (III 01482): two factoids drawn from
// their regests, a conclusion from both, and a conclusion from a factoid and the first conclusion.
const EX = "http://example.invalid/fictional#";
const TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type";
const DERIVED_FROM = "http://www.w3.org/ns/prov#wasDerivedFrom";
const iri = (name: string) => (name.startsWith("http") ? `<${name}>` : `<${EX}${name}>`);
const triple = (subject: string, predicate: string, object: string) => `${iri(subject)} ${iri(predicate)} ${iri(object)} .`;
const statement = (number: number, triples: string[], words = true): InstanceStatement => ({
  number, iri: "", note: "", triples,
  evidence: words ? [{ segment: "d1@aaa#subentry.1", segmentIri: "", start: number * 10, end: number * 10 + 5, quote: "words" }] : [],
});

const STATEMENTS = [
  statement(1, [triple("regest1", TYPE, "Fragment")]),
  statement(2, [
    triple("factoidProvision", TYPE, "Factoid"), triple("factoidProvision", "assertsEvent", "provision"),
    triple("provision", TYPE, "ProvisionEvent"), triple("factoidProvision", DERIVED_FROM, "regest1"),
  ]),
  statement(3, [
    triple("factoidAnnates", TYPE, "Factoid"), triple("factoidAnnates", "assertsEvent", "payment"),
    triple("payment", TYPE, "AnnatesPayment"), triple("factoidAnnates", DERIVED_FROM, "regest1"),
  ]),
  statement(4, [
    triple("inferenceAnnates", TYPE, "Assertion"), triple("inferenceAnnates", "assertsEvent", "annatesFor"),
    triple("annatesFor", TYPE, "AnnatesForBenefice"),
    triple("inferenceAnnates", DERIVED_FROM, "factoidAnnates"), triple("inferenceAnnates", DERIVED_FROM, "factoidProvision"),
  ], false),
  statement(5, [
    triple("inferenceHolding", TYPE, "Assertion"), triple("inferenceHolding", "assertsState", "holding"),
    triple("holding", TYPE, "HoldingState"),
    triple("inferenceHolding", DERIVED_FROM, "factoidProvision"), triple("inferenceHolding", DERIVED_FROM, "inferenceAnnates"),
  ], false),
];

const EVIDENCE_PROFILE: AboxViewProfile = { ...NO_VIEW_PROFILE, evidenceClasses: new Set([`${EX}Fragment`]) };

function linesOf(statements: readonly InstanceStatement[], profile: AboxViewProfile) {
  const individuals = groupIndividuals(statements, "en");
  const placed: PlacedStatement[] = statements.map((one) => ({ key: `r1#${String(one.number)}`, source: "r1", modelCommit: "c1", accepted: true, statement: one }));
  return absorbNamedIndividuals(placed, (item) => layOutStatement(describeStatement(item.statement, individuals, () => false), profile, () => []));
}

/** Without a card shape, every line that says something is a statement. */
const says = (line: { readonly layout: { readonly said: readonly unknown[] } }) => line.layout.said.length > 0;

it("finds each statement concluded from others, with the statements it rests on, a conclusion among them", () => {
  // Spec: Daniel's regest_viewer.py render_vita (inferences: statements derived from factoids, a later one from an
  // earlier) and render_statement ("Beruht auf", the premises by number); C-B7 AB-3 (inference: concluded from
  // other statements, "inferred from a2, a6"), AB-5 (the Inferred section). Profile: the seed's `prov:wasDerivedFrom`.
  const conclusions = conclusionsOf(linesOf(STATEMENTS, EVIDENCE_PROFILE), { premises: DERIVED_FROM }, says);
  expect(conclusions.map((conclusion) => [conclusion.line.shown.key, conclusion.premises])).toEqual([
    ["r1#4", ["r1#2", "r1#3"]],
    ["r1#5", ["r1#2", "r1#4"]],
  ]);
});

it("makes no conclusion of a statement drawn from its source text, nor of anything without the profile's premise property", () => {
  // Spec: Daniel's viewer counts as an inference only what rests on statements, never on the source text it is
  // anchored in (factoids carry prov:wasDerivedFrom to their regest); the section must not invent conclusions
  // (brief, 4 Nov). Without an evidence layer the regest is said, and its note keeps it a line of its own; it
  // names the regest but says nothing about it, so nothing rests on it.
  const regestWithNote = { ...statement(1, [triple("regest1", TYPE, "Fragment")]), note: "the regest" };
  const factoidsOnly = [regestWithNote, ...STATEMENTS.slice(1, 3)];
  expect(conclusionsOf(linesOf(factoidsOnly, NO_VIEW_PROFILE), { premises: DERIVED_FROM }, says)).toEqual([]);
  expect(conclusionsOf(linesOf(STATEMENTS, EVIDENCE_PROFILE), null, says)).toEqual([]);
});

it("shows a conclusion's premises once: as the statements they are, not again as a row of the individuals they assert", () => {
  // Spec: Daniel's render_statement shows premises only as "Based on #n Kind"; IM-RULES "Useful words": no repeated text.
  const [first] = conclusionsOf(linesOf(STATEMENTS, EVIDENCE_PROFILE), { premises: DERIVED_FROM }, says);
  if (first === undefined) throw new Error("no conclusion");
  const shown = withoutPremiseRows(first.line, { premises: DERIVED_FROM });
  const properties = shown.layout.said.flatMap((description) => description.rows.map((row) => row.property));
  expect(properties).toContain(`${EX}assertsEvent`);
  expect(properties).not.toContain(DERIVED_FROM);
});
