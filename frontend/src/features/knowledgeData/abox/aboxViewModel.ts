import type { TermLabel } from "../../../api/content/ontologyApi";
import type { VitaAssembly } from "../../../api/threads/batchesApi";
import type { Extraction } from "../../../api/knowledgeData/knowledgeDataDecoders";
import type { InstanceStatement } from "../../../api/knowledgeData/knowledgeDataDecoders";
import { readableTriple } from "../../../shared/formatting/triples";
import { parseNTriple, RDF_TYPE } from "../../../shared/rdf/nTriples";
import { orderedLabels } from "../../ontology/viewer/ontologyModel";

/** Predicates that name an individual: its name, not a row. */
const NAME_PREDICATES: ReadonlySet<string> = new Set([
  "http://www.w3.org/2000/01/rdf-schema#label",
  "http://www.w3.org/2004/02/skos/core#prefLabel",
]);

export interface Individual {
  /** `<iri>`, as N-Triples writes it. */
  readonly iri: string;
  /** The label the data gives it, in the reader's language where it has one; `null` without. */
  readonly name: string | null;
  /** The words of the first statement that types it, which a page may name it by without a label. */
  readonly words: string | null;
  /** The IRIs of the classes it is typed with. */
  readonly classes: string[];
  readonly lines: { triple: string; text: string; statement: InstanceStatement }[];
}

/** One triple's terms: the predicate and, for a typing, the class, which the Data model has. */
export interface TripleTerms {
  readonly subject: string;
  readonly predicate: string;
  readonly object: string;
  /** The IRI the object names when the triple types its subject; `null` otherwise. */
  readonly objectClass: string | null;
}

export function tripleTerms(triple: string): TripleTerms | null {
  const terms = /^<([^>]*)>\s+<([^>]*)>\s+(.*?)\s*\.$/.exec(triple);
  if (terms?.[1] === undefined || terms[2] === undefined || terms[3] === undefined) return null;
  const objectIri = /^<([^>]*)>$/.exec(terms[3])?.[1];
  return {
    subject: terms[1],
    predicate: terms[2],
    object: terms[3],
    objectClass: terms[2] === RDF_TYPE && objectIri !== undefined ? objectIri : null,
  };
}

/**
 * The individuals the statements describe, by subject, with their names and classes (F94): the
 * one grouping of instance data, for the result's view and a document's regest. Keep the
 * server's claim numbers: one statement may describe several individuals.
 */
export function groupIndividuals(statements: readonly InstanceStatement[], language: string): Individual[] {
  const groups = new Map<string, Individual & { classes: string[]; lines: Individual["lines"][number][]; labels: TermLabel[]; words: string | null }>();
  // Its name is a label the data gives it; its words, those of the first statement that types it.
  for (const statement of statements) {
    for (const triple of statement.triples) {
      const parsed = parseNTriple(triple);
      if (parsed?.subject.kind !== "iri") continue;
      const iri = `<${parsed.subject.iri}>`;
      let group = groups.get(iri);
      if (group === undefined) {
        group = { iri, name: null, words: null, classes: [], lines: [], labels: [] };
        groups.set(iri, group);
      }
      const { predicate, object } = parsed;
      if (predicate === RDF_TYPE && object.kind === "iri" && !group.classes.includes(object.iri)) group.classes.push(object.iri);
      if (NAME_PREDICATES.has(predicate) && object.kind === "literal") group.labels.push(object);
      if (predicate === RDF_TYPE && group.words === null && statement.evidence.length > 0) group.words = statement.evidence.map((span) => span.quote).join(" … ");
      group.lines.push({ triple, text: readableTriple(triple), statement });
    }
  }
  const firstOffset = (group: Individual) => Math.min(...group.lines.flatMap(({ statement }) => statement.evidence.map((span) => span.start)));
  return [...groups.values()]
    .map(({ iri, classes, lines, labels, words }) => ({ iri, name: orderedLabels(labels, language)[0]?.value ?? null, words, classes, lines }))
    .sort((a, b) => firstOffset(a) - firstOffset(b));
}

/** A value a statement gives a property: an individual the data describes, a model term, or text. */
export type StatementValue =
  | { readonly kind: "individual"; readonly individual: Individual }
  | { readonly kind: "term"; readonly iri: string }
  | { readonly kind: "text"; readonly text: string };

/** What one statement says about one individual: its properties, each with its values. */
export interface StatementDescription {
  readonly individual: Individual;
  readonly rows: readonly { readonly property: string; readonly values: readonly StatementValue[] }[];
}

/**
 * What a statement says, individual by individual, as Daniel's regest viewer shows it (F94):
 * the properties other than its classes and names; an object the data describes as that
 * individual, a term of the data model (`isTerm`, the term owner's answer) as the term, and
 * any other IRI as an individual the data only names. `individuals` is `groupIndividuals`' answer.
 */
export function describeStatement(statement: InstanceStatement, individuals: readonly Individual[], isTerm: (iri: string) => boolean): StatementDescription[] {
  const byIri = new Map(individuals.map((individual) => [individual.iri, individual]));
  const descriptions = new Map<string, Map<string, StatementValue[]>>();
  for (const triple of statement.triples) {
    const parsed = parseNTriple(triple);
    if (parsed?.subject.kind !== "iri") continue;
    const subject = `<${parsed.subject.iri}>`;
    const rows = descriptions.get(subject) ?? new Map<string, StatementValue[]>();
    descriptions.set(subject, rows);
    const { predicate, object } = parsed;
    if (predicate === RDF_TYPE || NAME_PREDICATES.has(predicate)) continue;
    let value: StatementValue;
    if (object.kind !== "iri") {
      value = { kind: "text", text: object.kind === "literal" ? object.text : object.label };
    } else {
      const described = byIri.get(`<${object.iri}>`);
      value = described !== undefined ? { kind: "individual", individual: described }
        : isTerm(object.iri) ? { kind: "term", iri: object.iri }
        : { kind: "individual", individual: { iri: `<${object.iri}>`, name: null, words: null, classes: [], lines: [] } };
    }
    rows.set(predicate, [...(rows.get(predicate) ?? []), value]);
  }
  return [...descriptions].flatMap(([iri, rows]) => {
    const individual = byIri.get(iri);
    return individual === undefined ? [] : [{ individual, rows: [...rows].map(([property, values]) => ({ property, values })) }];
  });
}

/** Its classes without those above another of them (`Petition`, not also `Event`), by the data model's parents. */
export function mostSpecificClasses(classes: readonly string[], parentsOf: (iri: string) => readonly string[]): string[] {
  const general = new Set<string>();
  const todo = classes.flatMap(parentsOf);
  for (let next = todo.pop(); next !== undefined; next = todo.pop()) {
    if (general.has(next)) continue;
    general.add(next);
    todo.push(...parentsOf(next));
  }
  return classes.filter((iri) => !general.has(iri));
}

export interface EvidenceRange {
  readonly start: number;
  readonly end: number;
  readonly statement: number;
}

/** The server anchors all evidence in document-wide Unicode code points. */
export function evidenceRanges(reference: string, statements: readonly InstanceStatement[]): EvidenceRange[] {
  return statements.flatMap((statement) => statement.evidence
    .filter((span) => span.segment.split("#")[0] === reference)
    .map((span) => ({ start: span.start, end: span.end, statement: statement.number })));
}

export function wholeGraph(statements: readonly InstanceStatement[]): string {
  return [...new Set(statements.flatMap((statement) => statement.triples))].join("\n");
}

/** Match assemble_vita: plan-order statements, sorted triple keys, document evidence only. */
export function assembleResults(manifest: VitaAssembly, results: readonly Pick<Extraction, "source" | "instanceStatements">[]) {
  const groups = new Map<string, { statements: InstanceStatement[]; parts: Set<string> }>();
  for (const output of manifest.partOutputs) {
    const result = results.find((result) => result.source === output);
    if (result === undefined) throw new Error(`Missing part output: ${output}`);
    for (const statement of result.instanceStatements) {
      if (!statement.evidence.some((span) => span.segment.split("#")[0] === manifest.vita)) continue;
      const key = JSON.stringify([...statement.triples].sort());
      const group = groups.get(key) ?? { statements: [], parts: new Set<string>() };
      group.statements.push(statement);
      group.parts.add(output);
      groups.set(key, group);
    }
  }
  const membership = [...groups.values()].map((group) => [...group.parts].sort());
  if (JSON.stringify(membership) !== JSON.stringify(manifest.membership)) throw new Error("Assembly membership differs from its part results.");
  const statements = [...groups.values()].map((group, index): InstanceStatement => {
    const first = group.statements[0];
    if (first === undefined) throw new Error("Empty assembly statement.");
    const evidence = new Map(group.statements.flatMap((statement) => statement.evidence).map((span) => [JSON.stringify([span.segment, span.start, span.end]), span]));
    return { ...first, number: index + 1, triples: [...first.triples].sort(), evidence: [...evidence.values()], note: [...new Set(group.statements.map((statement) => statement.note).filter(Boolean))].join(" / ") };
  });
  return { statements, membership, complete: manifest.complete, missingUnits: manifest.missingUnits };
}
