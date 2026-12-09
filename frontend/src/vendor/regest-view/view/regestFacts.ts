import type { PlacedStatement } from "./regestParts";
import { type DocumentSegment, orderedLabels } from "../host";
import { type AboxViewProfile, classesAbove, linksBy, mostSpecificClasses, pathEnds, type ShownStatement, type StatementDescription } from "../statements/statementModel";
import { readDate, type ReadDate } from "../statements/valueReadings";

/** Count source texts once; separator-only pieces remain displayed without adding a text. */
export function sourceTextCount(parts: readonly Pick<DocumentSegment, "segmentPath" | "text">[]): number {
  return new Set(parts.filter((part) => part.text.trim() !== "").map((part) => part.segmentPath)).size;
}

/** What heads one text of the regest (Daniel's render_source): its date and its archive reference. */
export interface TextFacts {
  /** The text's name as the data gives it, such as "Register 7/1"; `null` without. */
  readonly name: string | null;
  /** Its most specific class, such as a regest's, which its head names; `null` without. */
  readonly kind: string | null;
  readonly date: ReadDate | null;
  /** Other days the same row gives, read as the editors print them, "or" between. */
  readonly alternatives?: readonly ReadDate[];
  /** The archive reference as the data names it, with the property that gives it, which names it on screen unless the
   * view gives its key (`title`). */
  readonly archive: { readonly text: string; readonly property: string; readonly title?: string } | null;
}

/** The regest's header (Daniel's render_vita): how many texts and statements, the years its texts are dated, how far reviewed. */
export interface RegestSummary {
  readonly texts: number;
  readonly statements: number;
  /** The first and the last year its texts are dated, or `null` when none is. */
  readonly years: readonly [number, number] | null;
  readonly accepted: number;
  readonly proposed: number;
}

/**
 * Each part's text facts, by segment path, from the profile's `texts`: an individual of its classes, or a class under
 * one, described in the part's statements is the part's text; its date row reads as one date by the profile's
 * `dates`, its archive rows as the references' own names or words. Where the data puts them on what the text cites
 * its content by (a source citation), the profile's `citationPath` leads there. The first such text in a part counts.
 */
export function partFacts(parts: ReadonlyMap<string, readonly ShownStatement<PlacedStatement>[]>, profile: AboxViewProfile, parentsOf: (iri: string) => readonly string[], language: string): Map<string, TextFacts> {
  const facts = new Map<string, TextFacts>();
  const texts = profile.texts;
  if (texts === null) return facts;
  const isOf = (classes: readonly string[]) => (shape: readonly string[]) => [...classes, ...classesAbove(classes, parentsOf)].some((iri) => shape.includes(iri));
  for (const [segmentPath, items] of parts) {
    // The text's date and its archive reference may come from different statements: each is taken where it is found.
    const descriptions: StatementDescription[] = items.flatMap((item) => [...item.layout.said, ...item.layout.evidence]);
    // What a statement says of an individual wins over its evidence links, which are laid out apart (`layOutStatement`).
    const byIri = new Map(items.flatMap((item) => [...item.layout.evidence, ...item.layout.said]).map((description) => [description.individual.iri, description]));
    // The part's own text: an individual of the text classes, but not the whole document (a vita is a text too).
    const ownTexts = descriptions.filter((description) => isOf(description.individual.classes)(texts.classes) && !isOf(description.individual.classes)(texts.document ?? []));
    // Its date and archive rows: its own, as before, then those of what the view's citation path reaches from it (a
    // source citation), so data of either shape heads its text.
    const path = texts.citationPath ?? [];
    const links = linksBy(descriptions.flatMap(({ individual, rows }) => rows.flatMap(({ property, values }) => values.flatMap((value) => (value.kind === "individual" ? [{ subject: individual.iri, property, object: value.individual.iri }] : [])))), path);
    const citations = new Set(ownTexts.flatMap(({ individual }) => [...pathEnds(links, individual.iri, path)]));
    const rowsOfTexts = [...ownTexts, ...descriptions.filter(({ individual }) => citations.has(individual.iri))].flatMap((description) => description.rows);
    const text = ownTexts.find((description) => description.individual.name !== null)?.individual ?? null;
    const valueOf = (properties: ReadonlySet<string>) => {
      const row = rowsOfTexts.find((each) => properties.has(each.property) && each.values[0]?.kind === "individual");
      const value = row?.values[0];
      return row === undefined || value?.kind !== "individual" ? null : { row, individual: value.individual };
    };
    // Every date the row gives: the editors may print alternative days ("21. Juli 1414 oder 26. Juli 1414").
    const dated = valueOf(texts.date);
    const [date = null, ...alternatives] = (dated?.row.values ?? []).flatMap((value) => {
      const described = value.kind === "individual" ? byIri.get(value.individual.iri) : undefined;
      const read = described === undefined ? null : readDate(described, profile.dates, isOf(described.individual.classes), language);
      return read === null ? [] : [read];
    });
    // Every reference its rows give, each once, as Daniel's head lists them ("IE II 84, IE II 215"): a text with two
    // source citations has a row on each.
    const archived = rowsOfTexts.filter((row) => texts.archive.has(row.property) && row.values.some((value) => value.kind === "individual"));
    const archiveText = [...new Set(archived.flatMap((row) => row.values.flatMap((value) => (value.kind === "individual" ? [value.individual.name ?? value.individual.words ?? ""] : []))))].filter((text) => text !== "").sort((a, b) => a.localeCompare(b, undefined, { numeric: true })).join(", ") || null;
    const title = orderedLabels(texts.archiveTitle ?? [], language)[0]?.value;
    const archive = archived[0] === undefined || archiveText === null ? null : { text: archiveText, property: archived[0].property, ...(title === undefined ? {} : { title }) };
    const kind = text === null ? null : mostSpecificClasses(text.classes, parentsOf)[0] ?? null;
    if (text !== null || date !== null || archive !== null) facts.set(segmentPath, { name: text?.name ?? null, kind, date, alternatives, archive });
  }
  return facts;
}

/** The header's counts: the texts, the numbered statements and how many are accepted, and the years of the texts' dates. */
export function regestSummary(texts: number, statements: readonly ShownStatement<PlacedStatement>[], facts: ReadonlyMap<string, TextFacts>): RegestSummary {
  const years = [...facts.values()].flatMap((fact) => (fact.date === null ? [] : [fact.date.year])).sort((a, b) => a - b);
  const first = years[0];
  const last = years.at(-1);
  const accepted = statements.filter((item) => item.shown.accepted).length;
  return { texts, statements: statements.length, years: first === undefined || last === undefined ? null : [first, last], accepted, proposed: statements.length - accepted };
}
