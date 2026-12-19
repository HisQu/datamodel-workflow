import { type PlacedStatement, wordsOf } from "./regestParts";
import { type Individual, nestSaid, type ShownStatement, withoutRows } from "../statements/statementModel";

type Line = ShownStatement<PlacedStatement>;

/**
 * A passage the text reads as a whole as a clause of a statement (Daniel's non-obstance reading): its own mark, never a
 * card; the statement that has the clause links to the statements drawn from the passage, and they link back to it as
 * their part (document-view.md, contract of 25 Nov: "never a whole card nested inside another").
 */
export interface ClauseReading {
  readonly line: Line;
  /** The clause it reads, whose class names it. */
  readonly clause: Individual;
  /** The statement lines (`shown.key`) whose content names the clause, in reading order. */
  readonly owners: readonly string[];
  /** The statement lines drawn from the passage: their `premises` row names it, in reading order. */
  readonly members: readonly string[];
}

const valuesOf = (line: Line, property: string): string[] => line.layout.said.flatMap((description) => description.rows
  .filter((row) => row.property === property)
  .flatMap((row) => row.values.flatMap((value) => (value.kind === "individual" ? [value.individual.iri] : []))));

/**
 * The passages read as clauses, by the view's `clause` property (what a statement's content names as its clause) and its
 * `premises` property (what a statement is drawn from): a line that is no statement whose own individual names such a
 * clause is its reading. Without either property, none.
 */
export function clauseReadings(lines: readonly Line[], isStatement: (line: Line) => boolean, clause: string | null, premises: string | null): ClauseReading[] {
  if (clause === null || premises === null) return [];
  const statements = lines.filter(isStatement);
  const ownersOf = new Map<string, string[]>();
  for (const line of statements) for (const iri of valuesOf(line, clause)) ownersOf.set(iri, [...(ownersOf.get(iri) ?? []), line.shown.key]);
  return lines.flatMap((line): ClauseReading[] => {
    if (isStatement(line)) return [];
    const own = nestSaid(line.layout.said)[0];
    const named = own?.rows.flatMap((row) => row.values.flatMap((value) => (value.kind === "nested" ? [value.description.individual] : value.kind === "individual" ? [value.individual] : []))) ?? [];
    const read = named.find((individual) => ownersOf.has(individual.iri));
    if (own === undefined || read === undefined) return [];
    const members = statements.filter((other) => valuesOf(other, premises).includes(own.individual.iri)).map((other) => other.shown.key);
    return [{ line, clause: read, owners: ownersOf.get(read.iri) ?? [], members }];
  });
}

/** A row of a statement's card that names other statements: its words, then each statement's "#n kind" as a link. */
export interface LinkRow {
  readonly label: string;
  /** Words before the links, such as the clause the statement is part of ("Non-Obstanz von"); `""` for none. */
  readonly lead: string;
  readonly targets: readonly string[];
  /** The targets read as a list, a comma after each but the last (a clause's statements, as Daniel's); else side by side. */
  readonly listed?: boolean;
  /** The words the row stands on, in text order: a clause's own, under its statements (Daniel's clause row). */
  readonly words?: readonly string[];
}

/**
 * Each statement's link rows from the clause readings, both ways: the owner's row, keyed by the clause's kind, names the
 * statements drawn from its passage; each of those names its owner under `partOf`, led by the clause's kind and `of`.
 */
export function clauseLinks(readings: readonly ClauseReading[], kindOf: (clause: Individual) => string, words: { readonly partOf: string; readonly of: string }): Map<string, LinkRow[]> {
  const rows = new Map<string, LinkRow[]>();
  const add = (key: string, row: LinkRow) => { rows.set(key, [...(rows.get(key) ?? []), row]); };
  for (const reading of readings) {
    const kind = kindOf(reading.clause);
    const quoted = wordsOf(reading.line.shown.statement).sort((a, b) => a.start - b.start).map((span) => span.quote);
    for (const owner of reading.owners) if (reading.members.length > 0) add(owner, { label: kind, lead: "", targets: reading.members, listed: true, words: quoted });
    for (const member of reading.members) if (reading.owners.length > 0) add(member, { label: words.partOf, lead: `${kind} ${words.of}`, targets: reading.owners, listed: true });
  }
  return rows;
}

/**
 * A line as its card shows it beside its clause link rows: a clause its row names again (`clauseLinks`, whose passage
 * reads statements) leaves the card's rows, with what only it reaches, so the clause shows once (Daniel's S2); any other
 * clause stays a row.
 */
export function withoutReadClauses(line: Line, readings: readonly ClauseReading[], clause: string | null): Line {
  const linked = new Set(readings.filter((reading) => reading.members.length > 0 && reading.owners.includes(line.shown.key)).map((reading) => reading.clause.iri));
  if (clause === null || linked.size === 0) return line;
  return withoutRows(line, (row) => row.property === clause && row.values.every((value) => value.kind === "individual" && linked.has(value.individual.iri)));
}
