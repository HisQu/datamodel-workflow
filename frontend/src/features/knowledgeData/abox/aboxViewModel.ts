import type { VitaAssembly } from "../../../api/threads/batchesApi";
import type { Extraction } from "../../../api/knowledgeData/knowledgeDataDecoders";
import type { InstanceStatement } from "../../../api/knowledgeData/knowledgeDataDecoders";
import { readableTriple } from "../../../shared/formatting/triples";

const RDF_TYPE = "<http://www.w3.org/1999/02/22-rdf-syntax-ns#type>";
export interface Individual {
  readonly iri: string;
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
    objectClass: `<${terms[2]}>` === RDF_TYPE && objectIri !== undefined ? objectIri : null,
  };
}

/** Keep the server's claim numbers: one statement may describe several individuals. */
export function groupIndividuals(statements: readonly InstanceStatement[]): Individual[] {
  const groups = new Map<string, Individual>();
  for (const statement of statements) {
    for (const triple of statement.triples) {
      const terms = /^(<[^>]*>)\s+(<[^>]*>)\s+(.*?)\s*\.$/.exec(triple);
      if (terms?.[1] === undefined) continue;
      const iri = terms[1];
      let group = groups.get(iri);
      if (group === undefined) {
        group = { iri, classes: [], lines: [] };
        groups.set(iri, group);
      }
      const typedWith = terms[2] === RDF_TYPE ? /^<([^>]*)>$/.exec(terms[3] ?? "")?.[1] : undefined;
      if (typedWith !== undefined && !group.classes.includes(typedWith)) group.classes.push(typedWith);
      group.lines.push({ triple, text: readableTriple(triple), statement });
    }
  }
  const firstOffset = (group: Individual) => Math.min(...group.lines.flatMap(({ statement }) => statement.evidence.map((span) => span.start)));
  return [...groups.values()].sort((a, b) => firstOffset(a) - firstOffset(b));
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
