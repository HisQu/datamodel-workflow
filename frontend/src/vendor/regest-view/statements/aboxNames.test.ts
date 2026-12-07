import { describe, expect, it } from "vitest";
import { individualsByView } from "../servedView";
import { LABEL, servedRegest, text, TYPE, type FixtureStatement } from "../testing/servedRegest";
import { absorbNamedIndividuals, describeStatement, type Individual, layOutStatement, mostSpecificClasses, NO_VIEW_PROFILE } from "./statementModel";
import type { ServedStatement } from "../servedView";
import "regest-view-host";

// A fictional entry and model; no real person or source. Names and words are D's (`regest_view.py`); the view reads
// what is served.
const EX = "http://fictional.example.invalid/model#";
const ENTITY = "http://dmw.example.invalid/id/extractions/t1/4/entities/";
const statement = (number: number, says: FixtureStatement["says"], quote: string): FixtureStatement => ({ number, says, words: [{ start: number * 10, end: number * 10 + quote.length, quote }] });
const body = (statements: readonly FixtureStatement[]) => servedRegest([{ source: "t1#4", statements }], { terms: { [`${EX}Granted`]: {} } });
// Laid out without a view profile: every row shows, as for a project that binds none (AB-5).
const laidOutBy = (individuals: ReadonlyMap<string, Individual>) => (item: { readonly statement: ServedStatement }) => layOutStatement(describeStatement(item.statement, individuals), NO_VIEW_PROFILE, () => []);
const fixtures = [
  statement(1, [[`${ENTITY}ortwin`, TYPE, `${EX}Person`], [`${ENTITY}ortwin`, LABEL, text("Ortwin Fabelmann", "de")]], "Ortwin Fabelmann"),
  statement(2, [
    [`${ENTITY}petition`, TYPE, `${EX}Event`],
    [`${ENTITY}petition`, TYPE, `${EX}Petition`],
    [`${ENTITY}petition`, `${EX}petitioner`, `${ENTITY}ortwin`],
    [`${ENTITY}petition`, `${EX}beneficeIn`, `${ENTITY}sonstwo`],
    [`${ENTITY}petition`, `${EX}status`, `${EX}Granted`],
    [`${ENTITY}petition`, `${EX}outcome`, text("granted")],
    [`${ENTITY}petition`, `${EX}witness`, `${ENTITY}9f57cdd`],
  ], "Asks for a benefice"),
  statement(3, [[`${ENTITY}sonstwo`, TYPE, `${EX}Place`]], "Sonstwo"),
];
const served = body(fixtures);
const statements = served.results[0]?.statements ?? [];
const individuals = individualsByView(served).get(null) ?? new Map<string, Individual>();

describe("instance data named by labels, not IDs (F94)", () => {
  it("describes a statement by its served rows: described individuals, model terms and text", () => {
    // Spec: Daniel's viewer: every field from the triples, the properties under the model's labels; F94: by labels.
    const [petition] = describeStatement(statements[1] ?? statements[0] as ServedStatement, individuals);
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
    const items = statements.map((each) => ({ key: String(each.number), statement: each }));
    const shown = absorbNamedIndividuals(items, laidOutBy(individuals));
    expect(shown.map((item) => [item.shown.key, item.absorbed.map((absorbed) => absorbed.key)])).toEqual([["2", ["1", "3"]]]);
    // A statement that only names someone nobody here gives as a value keeps its own line.
    expect(absorbNamedIndividuals([items[0], items[2]].filter((item) => item !== undefined), laidOutBy(individuals)).map((item) => item.shown.key)).toEqual(["1", "3"]);
  });

  it("keeps a statement with a note on its own line, so the note is shown", () => {
    // Spec: F154 (Sol R1 S1, 3 Nov): a review sees every note the agent wrote; absorbed into another line, a
    // statement shows only by a value, and its note ("identity uncertain") would be lost.
    const noted = body(fixtures.map((each) => (each.number === 1 ? { ...each, note: "identity uncertain" } : each))).results[0]?.statements ?? [];
    const shown = absorbNamedIndividuals(noted.map((each) => ({ key: String(each.number), statement: each })), laidOutBy(individuals));
    expect(shown.map((item) => [item.shown.key, item.absorbed.map((absorbed) => absorbed.key)])).toEqual([["1", []], ["2", ["3"]]]);
  });
});
