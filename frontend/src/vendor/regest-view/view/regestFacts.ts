import type { PlacedStatement } from "./regestParts";
import { type DocumentSegment, orderedLabels } from "../host";
import { type AboxViewProfile, classesAbove, linksBy, mostSpecificClasses, pathEnds, type ShownStatement, type StatementDescription } from "../statements/statementModel";
import { readDate, type ReadDate } from "../statements/valueReadings";

const naturally = (a: string, b: string) => a.localeCompare(b, undefined, { numeric: true });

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
  /** Its dates, one group for each holder (the text, then each source citation; Daniel's date_groups): a group's days
   * are the alternatives the editors print, "or" between ("21 (26) iul. 1414"); the groups are listed. Empty: none. */
  readonly dates: readonly (readonly ReadDate[])[];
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
 * one, described in the part's statements is the part's text, and the first that has a name names it. Its date rows
 * read as dates by the profile's `dates`, its archive rows as the references' own names or words. Where the data puts
 * them on what the text cites its content by (a source citation), the profile's `citationPath` leads there.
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
    // What holds its dates and archive references: the text itself, as before, then what the view's citation path
    // reaches from it (its source citations, in natural order), so data of either shape heads its text.
    const path = texts.citationPath ?? [];
    const links = linksBy(descriptions.flatMap(({ individual, rows }) => rows.flatMap(({ property, values }) => values.flatMap((value) => (value.kind === "individual" ? [{ subject: individual.iri, property, object: value.individual.iri }] : [])))), path);
    const citations = path.length === 0 ? [] : ownTexts.flatMap(({ individual }) => [...pathEnds(links, individual.iri, path)]).sort(naturally);
    const holders = [...new Set([...ownTexts.map(({ individual }) => individual.iri), ...citations])];
    const rowsOf = (holder: string, properties: ReadonlySet<string>) => descriptions.filter(({ individual }) => individual.iri === holder).flatMap(({ rows }) => rows).filter((row) => properties.has(row.property));
    // The individuals rows name, each once: the same holder may be described in more than one statement.
    const named = (rows: readonly StatementDescription["rows"][number][]) => [...new Map(rows.flatMap((row) => row.values.flatMap((value) => (value.kind === "individual" ? [[value.individual.iri, value.individual] as const] : [])))).values()];
    const text = ownTexts.find((description) => description.individual.name !== null)?.individual ?? null;
    const dates = holders.map((holder) => named(rowsOf(holder, texts.date)).flatMap((value) => {
      const described = byIri.get(value.iri);
      const read = described === undefined ? null : readDate(described, profile.dates, isOf(described.individual.classes), language);
      return read === null ? [] : [read];
    })).filter((group) => group.length > 0);
    // Every reference, each once, as Daniel's head lists them ("IE II 84, IE II 215").
    const archived = holders.flatMap((holder) => rowsOf(holder, texts.archive)).filter((row) => row.values.some((value) => value.kind === "individual"));
    const archiveText = [...new Set(named(archived).map((value) => value.name ?? value.words ?? ""))].filter((each) => each !== "").sort(naturally).join(", ") || null;
    const archiveProperty = archived[0]?.property;
    const title = orderedLabels(texts.archiveTitle ?? [], language)[0]?.value;
    const archive = archiveText === null || archiveProperty === undefined ? null : { text: archiveText, property: archiveProperty, ...(title === undefined ? {} : { title }) };
    const kind = text === null ? null : mostSpecificClasses(text.classes, parentsOf)[0] ?? null;
    if (text !== null || dates.length > 0 || archive !== null) facts.set(segmentPath, { name: text?.name ?? null, kind, dates, archive });
  }
  return facts;
}

/** The header's counts: the texts, the numbered statements and how many are accepted, and the years of the texts' dates. */
export function regestSummary(texts: number, statements: readonly ShownStatement<PlacedStatement>[], facts: ReadonlyMap<string, TextFacts>): RegestSummary {
  const years = [...facts.values()].flatMap((fact) => fact.dates.flat().map((date) => date.year)).sort((a, b) => a - b);
  const first = years[0];
  const last = years.at(-1);
  const accepted = statements.filter((item) => item.shown.accepted).length;
  return { texts, statements: statements.length, years: first === undefined || last === undefined ? null : [first, last], accepted, proposed: statements.length - accepted };
}

/**
 * A text's name without what its document's name already says: the start they share ("Register 7/1" in "Register 7 —
 * a vita" reads "/1"), or a lead the document's name holds, such as its key ("Reg 4 0099, head" in "Vita Reg 4 0099"
 * reads "head").
 */
export function nameInDocument(name: string, documentName: string | null): string {
  if (documentName === null) return name;
  const lead = /^(.+?)\s*[,;:–—]\s*(\S.*)$/u.exec(name);
  if (lead?.[1] !== undefined && lead[2] !== undefined && documentName.includes(lead[1])) return lead[2];
  let shared = 0;
  while (shared < name.length && name.charAt(shared) === documentName.charAt(shared)) shared += 1;
  const rest = name.substring(shared).replace(/^[\s,.;:–—-]+/, "");
  return shared > 0 && rest !== "" ? rest : name;
}
