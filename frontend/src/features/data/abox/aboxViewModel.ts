import type { InstanceStatement } from "../../../api/data/knowledgeDataDecoders";
import { readableTriple, shortTerm } from "../../../shared/formatting/triples";

const RDF_TYPE = "<http://www.w3.org/1999/02/22-rdf-syntax-ns#type>";
export interface Individual {
  readonly iri: string;
  readonly classes: string[];
  readonly lines: { triple: string; text: string; statement: InstanceStatement }[];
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
      if (terms[2] === RDF_TYPE && terms[3] !== undefined) {
        const label = shortTerm(terms[3]);
        if (!group.classes.includes(label)) group.classes.push(label);
      }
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
