import type { PlacedStatement } from "../regestParts";
import { nestSaid, type ShownStatement, type StatementLayout } from "../../statements/statementModel";

/** A line concluded from others (Daniel's *erschlossen*), and the lines it rests on. */
export interface Conclusion {
  readonly line: ShownStatement<PlacedStatement>;
  /** The keys (`shown.key`) of the lines it rests on, in reading order. */
  readonly premises: readonly string[];
}

/** How a project's statements name what they are concluded from (C-B7 AB-5): the profile's `conclusions`. */
export interface ConclusionShape {
  readonly premises: string;
}

/**
 * The lines that are conclusions (Daniel's regest viewer, `render_vita`: an inference rests on other
 * statements): one whose said content has a row of `shape.premises` naming something another statement
 * describes, which is then its premise. A row naming only what no statement says, such as the source
 * text a statement is drawn from or a passage it is read within (a clause's reading), makes no
 * conclusion. Nothing without the profile's `conclusions`.
 */
export function conclusionsOf(lines: readonly ShownStatement<PlacedStatement>[], shape: ConclusionShape | null, isStatement: (line: ShownStatement<PlacedStatement>) => boolean): Conclusion[] {
  if (shape === null) return [];
  const statements = lines.filter(isStatement);
  return statements.flatMap((line) => {
    // Its own premises, the rows of what it is (its first root), not those of a conclusion it rests on (Daniel's direct
    // `prov:wasDerivedFrom`).
    const own = nestSaid(line.layout.said)[0];
    const named = new Set((own?.rows ?? []).filter((row) => row.property === shape.premises).flatMap((row) => row.values.flatMap((value) => (value.kind === "individual" ? [value.individual.iri] : value.kind === "nested" ? [value.description.individual.iri] : []))));
    const premises = statements.filter((other) => other !== line && other.layout.said.some((description) => description.rows.length > 0 && named.has(description.individual.iri)));
    return premises.length === 0 ? [] : [{ line, premises: premises.map((premise) => premise.shown.key) }];
  });
}

/**
 * A conclusion's line as its section shows it: its premises are named there as the statements they
 * are ("Based on #1 Provision"), so the row that names them by their own individuals is not shown
 * a second time. Everything else it says stays.
 */
export function withoutPremiseRows(line: ShownStatement<PlacedStatement>, shape: ConclusionShape): ShownStatement<PlacedStatement> {
  // What only a premise row reaches is another statement's, recorded here too (a conclusion resting on a conclusion):
  // it goes with the row, so the card is this statement's alone and nothing shows twice.
  const named = (description: ShownStatement<PlacedStatement>["layout"]["said"][number], skip: (property: string) => boolean) => description.rows
    .filter((row) => !skip(row.property)).flatMap((row) => row.values.flatMap((value) => (value.kind === "individual" ? [value.individual.iri] : [])));
  const dropped = new Set(premiseRows(line.layout, shape).flatMap((row) => row.values.flatMap((value) => (value.kind === "individual" ? [value.individual.iri] : []))));
  for (let grown = true; grown;) {
    grown = false;
    const kept = line.layout.said.filter((description) => !dropped.has(description.individual.iri));
    const stillNamed = new Set(kept.flatMap((description) => named(description, (property) => property === shape.premises)));
    for (const description of line.layout.said.filter((each) => dropped.has(each.individual.iri))) {
      for (const iri of named(description, () => false)) if (!dropped.has(iri) && !stillNamed.has(iri)) { dropped.add(iri); grown = true; }
    }
  }
  const said = line.layout.said.filter((description) => !dropped.has(description.individual.iri)).map((description) => ({ ...description, rows: description.rows.filter((row) => row.property !== shape.premises) }));
  return { ...line, layout: { ...line.layout, said } };
}

function premiseRows(layout: StatementLayout, shape: ConclusionShape) {
  return layout.said.flatMap((description) => description.rows.filter((row) => row.property === shape.premises));
}
