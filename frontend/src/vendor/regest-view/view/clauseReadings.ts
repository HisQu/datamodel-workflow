import type { PlacedStatement } from "./regestParts";
import type { Individual, ShownStatement } from "../statements/statementModel";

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

// Said or set apart as evidence: a row that names the clause or a reading is the same link wherever the layout puts it.
const valuesOf = (line: Line, property: string): string[] => [...line.layout.said, ...line.layout.evidence].flatMap((description) => description.rows
  .filter((row) => row.property === property)
  .flatMap((row) => row.values.flatMap((value) => (value.kind === "individual" ? [value.individual.iri] : []))));

/**
 * The passages read as clauses, by the view's `clause` property (what a statement's content names as its clause) and its
 * `premises` property (what a statement is drawn from). A line that is no statement is a clause's reading when an
 * individual it describes or names is such a clause: Daniel's reading, an annotation whose body is the clause, or the
 * clause standing for its reading, described in the reading's own statement, as an agent may write it. The statements
 * drawn from any of those individuals are the reading's members. Without either property, none.
 */
export function clauseReadings(lines: readonly Line[], isStatement: (line: Line) => boolean, clause: string | null, premises: string | null): ClauseReading[] {
  if (clause === null || premises === null) return [];
  const statements = lines.filter(isStatement);
  const ownersOf = new Map<string, string[]>();
  for (const line of statements) for (const iri of valuesOf(line, clause)) ownersOf.set(iri, [...(ownersOf.get(iri) ?? []), line.shown.key]);
  return lines.flatMap((line): ClauseReading[] => {
    if (isStatement(line)) return [];
    const descriptions = [...line.layout.said, ...line.layout.evidence];
    const described = descriptions.map((description) => description.individual);
    const named = descriptions.flatMap((description) => description.rows.flatMap((row) => row.values.flatMap((value) => (value.kind === "individual" ? [value.individual] : []))));
    const read = [...described, ...named].find((individual) => ownersOf.has(individual.iri));
    if (read === undefined) return [];
    const own = new Set([...described.map((individual) => individual.iri), read.iri]);
    const members = statements.filter((other) => valuesOf(other, premises).some((iri) => own.has(iri))).map((other) => other.shown.key);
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
    for (const owner of reading.owners) if (reading.members.length > 0) add(owner, { label: kind, lead: "", targets: reading.members, listed: true });
    for (const member of reading.members) if (reading.owners.length > 0) add(member, { label: words.partOf, lead: `${kind} ${words.of}`, targets: reading.owners, listed: true });
  }
  return rows;
}
