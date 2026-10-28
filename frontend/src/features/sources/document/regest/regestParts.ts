import type { DocumentSegment } from "../../../../api/content/sourcesApi";
import type { InstanceStatement } from "../../../../api/knowledgeData/knowledgeDataDecoders";
import type { AcceptedResult } from "../../../../api/knowledgeData/lensDecoders";

/**
 * A document's regest as Daniel's viewer lays it out (F94; HisQu/Ontology-Development
 * `src/viewer/regest_viewer.py` at `4afd98e0`, carried with his permission, RP-1): each part of
 * the text (a head, a regest) with the statements accepted on it, in reading order; only parts
 * that have some (F64). What a statement says is the instance-data view's (`aboxViewModel`).
 */

export interface PlacedStatement {
  /** `<result>#<number>`: unique on the page. */
  readonly key: string;
  /** The result it belongs to, which opens its page. */
  readonly source: string;
  /** The commit of the model version it was written against, where its terms are named and open. */
  readonly modelCommit: string;
  readonly statement: InstanceStatement;
  /** The source's words that say it, in this part. */
  readonly quotes: readonly string[];
}

export interface RegestPart {
  /** The segment path; `""` for a document without segments. */
  readonly segmentPath: string;
  readonly segmentType: string;
  /** Its number from the segment path (`subentry.2` → 2), `null` for a part without one. */
  readonly position: number | null;
  readonly statements: readonly PlacedStatement[];
}

/** Each statement in the part that holds most of its words (offsets are document-wide). */
export function regestParts(segments: readonly DocumentSegment[], results: readonly AcceptedResult[]): RegestPart[] {
  const parts = segments.length === 0
    ? [{ segmentPath: "", segmentType: "", start: 0, end: Number.MAX_SAFE_INTEGER }]
    : segments;
  const placed = new Map<number, { readonly offset: number; readonly statement: PlacedStatement }[]>();
  for (const result of results) {
    for (const statement of result.statements) {
      const spans = statement.evidence.map((span) => ({ span, part: parts.findIndex((part) => part.start <= span.start && span.start < part.end) }));
      const part = mostCommon(spans.map((span) => span.part).filter((index) => index >= 0));
      if (part === null) continue;
      const here = spans.filter((span) => span.part === part).map((span) => span.span);
      placed.set(part, [...(placed.get(part) ?? []), {
        offset: Math.min(...here.map((span) => span.start)),
        statement: {
          key: `${result.source}#${String(statement.number)}`,
          source: result.source,
          modelCommit: result.model.slice(result.model.indexOf("@") + 1),
          statement,
          quotes: here.map((span) => span.quote),
        },
      }]);
    }
  }
  return parts.flatMap((part, index) => {
    const statements = placed.get(index);
    return statements === undefined ? [] : [{
      segmentPath: part.segmentPath,
      segmentType: part.segmentType,
      position: positionOf(part.segmentPath),
      statements: [...statements].sort((a, b) => a.offset - b.offset).map((item) => item.statement),
    }];
  });
}

function mostCommon(values: readonly number[]): number | null {
  const counts = new Map<number, number>();
  for (const value of values) counts.set(value, (counts.get(value) ?? 0) + 1);
  let best: number | null = null;
  for (const [value, count] of counts) if (best === null || count > (counts.get(best) ?? 0)) best = value;
  return best;
}

function positionOf(segmentPath: string): number | null {
  const number = /\.(\d+)$/.exec(segmentPath.split("/").at(-1) ?? "")?.[1];
  return number === undefined ? null : Number(number);
}
