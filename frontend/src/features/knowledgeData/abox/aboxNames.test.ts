import { describe, expect, it } from "vitest";
import type { InstanceStatement } from "../../../api/knowledgeData/knowledgeDataDecoders";
import { readableTriple } from "../../../shared/formatting/triples";
import { absorbNamedIndividuals, describeStatement, groupIndividuals, layOutStatement, mostSpecificClasses, NO_VIEW_PROFILE, type Individual } from "./aboxViewModel";

// A fictional entry and model; no real person or source.
const EX = "http://fictional.example.invalid/model#";
const ENTITY = "http://dmw.example.invalid/id/extractions/t1/4/entities/";
const TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type";
const LABEL = "http://www.w3.org/2000/01/rdf-schema#label";
const line = (subject: string, predicate: string, object: string) => `<${subject}> <${predicate}> ${object} .`;
const statement = (number: number, triples: string[], quote: string): InstanceStatement => ({
  number, iri: "", note: "", triples, evidence: [{ segment: "d1@aaa#head", segmentIri: "", start: number * 10, end: number * 10 + quote.length, quote }],
});
// Laid out without a view profile: every row shows, as for a project that binds none (AB-5).
const laidOutBy = (individuals: readonly Individual[]) => (item: { readonly statement: InstanceStatement }) => layOutStatement(describeStatement(item.statement, individuals, () => false), NO_VIEW_PROFILE, () => []);
const statements = [
  statement(1, [line(`${ENTITY}ortwin`, TYPE, `<${EX}Person>`), line(`${ENTITY}ortwin`, LABEL, '"Ortwin Fabelmann"@de')], "Ortwin Fabelmann"),
  statement(2, [
    line(`${ENTITY}petition`, TYPE, `<${EX}Event>`),
    line(`${ENTITY}petition`, TYPE, `<${EX}Petition>`),
    line(`${ENTITY}petition`, `${EX}petitioner`, `<${ENTITY}ortwin>`),
    line(`${ENTITY}petition`, `${EX}beneficeIn`, `<${ENTITY}sonstwo>`),
    line(`${ENTITY}petition`, `${EX}status`, `<${EX}Granted>`),
    line(`${ENTITY}petition`, `${EX}outcome`, '"granted"'),
    line(`${ENTITY}petition`, `${EX}witness`, `<${ENTITY}9f57cdd>`),
  ], "Asks for a benefice"),
  statement(3, [line(`${ENTITY}sonstwo`, TYPE, `<${EX}Place>`)], "Sonstwo"),
];

describe("instance data named by labels, not IDs (F94)", () => {
  it("names each individual by its label, and keeps the words that say it", () => {
    // Spec: F94, his answer: "semantic useful information instead of those arbitrary IDs -> like labels".
    const names = Object.fromEntries(groupIndividuals(statements, "en").map((individual) => [individual.iri, [individual.name, individual.words]]));
    expect(names).toEqual({
      [`<${ENTITY}ortwin>`]: ["Ortwin Fabelmann", "Ortwin Fabelmann"],
      [`<${ENTITY}petition>`]: [null, "Asks for a benefice"],
      [`<${ENTITY}sonstwo>`]: [null, "Sonstwo"],
    });
  });

  it("describes a statement by its properties: described individuals, model terms and text", () => {
    // Spec: Daniel's viewer: every field from the triples, the properties under the model's labels.
    const individuals = groupIndividuals(statements, "en");
    const [petition] = describeStatement(statements[1] ?? statement(0, [], ""), individuals, (iri) => iri === `${EX}Granted`);
    expect(petition?.individual.classes).toEqual([`${EX}Event`, `${EX}Petition`]);
    expect(petition?.rows.map((row) => [row.property, row.values.map((value) => value.kind === "individual" ? value.individual.name ?? value.individual.words : value.kind === "term" ? value.iri : value.text)])).toEqual([
      [`${EX}petitioner`, ["Ortwin Fabelmann"]],
      [`${EX}beneficeIn`, ["Sonstwo"]],
      [`${EX}status`, [`${EX}Granted`]],
      [`${EX}outcome`, ["granted"]],
      // Sol R1 S2: an entity the data only names is an unnamed individual, never a model term or its ID.
      [`${EX}witness`, [null]],
    ]);
    expect(petition?.rows.at(-1)?.values[0]?.kind).toBe("individual");
    expect(mostSpecificClasses(petition?.individual.classes ?? [], (iri) => (iri === `${EX}Petition` ? [`${EX}Event`] : []))).toEqual([`${EX}Petition`]);
  });

  it("shows a statement that only names an individual another statement gives as a value by that value, not again", () => {
    // Spec: O-1, his words: "condense and nonredundant". Ortwin (typed and labelled) and Sonstwo (typed) are
    // the Petition's petitioner and "benefice in": shown there, with their classes, not on lines of their own.
    const individuals = groupIndividuals(statements, "en");
    const items = statements.map((each) => ({ key: String(each.number), statement: each }));
    const shown = absorbNamedIndividuals(items, laidOutBy(individuals));
    expect(shown.map((item) => [item.shown.key, item.absorbed.map((absorbed) => absorbed.key)])).toEqual([["2", ["1", "3"]]]);
    // A statement that only names someone nobody here gives as a value keeps its own line.
    expect(absorbNamedIndividuals([items[0], items[2]].filter((item) => item !== undefined), laidOutBy(individuals)).map((item) => item.shown.key)).toEqual(["1", "3"]);
  });

  it("keeps a statement with a note on its own line, so the note is shown", () => {
    // Spec: F154 (Sol R1 S1, 3 Nov): a review sees every note the agent wrote; absorbed into another line, a
    // statement shows only by a value, and its note ("identity uncertain") would be lost.
    const noted = statements.map((each) => (each.number === 1 ? { ...each, note: "identity uncertain" } : each));
    const individuals = groupIndividuals(noted, "en");
    const shown = absorbNamedIndividuals(noted.map((each) => ({ key: String(each.number), statement: each })), laidOutBy(individuals));
    expect(shown.map((item) => [item.shown.key, item.absorbed.map((absorbed) => absorbed.key)])).toEqual([["1", []], ["2", ["3"]]]);
  });

  it("reads rdf:type by its IRI, not by a local name 'type'", () => {
    // Spec: F102 W-07: decide rdf:type by the exact IRI.
    expect(readableTriple(line(`${ENTITY}a`, TYPE, `<${EX}Person>`))).toBe("a a Person");
    expect(readableTriple(line(`${ENTITY}a`, `${EX}type`, '"fictional"'))).toBe('a type "fictional"');
  });
});
