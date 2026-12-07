import { type AboxViews, displayKeyOf, type DocumentSegment } from "../host";
import { commitOf, type ServedResult, type ServedStatement } from "../servedView";
import { type ShownStatement } from "../statements/statementModel";

/**
 * A document's regest as Daniel's viewer lays it out (F94; HisQu/Ontology-Development
 * `src/viewer/regest_viewer.py` at `4afd98e0`, carried with his permission, RP-1): each part of
 * the text (a head, a regest) with the statements on it, in reading order; only parts that have
 * some (F64). What a statement says is the instance-data view's (`aboxViewModel`).
 */

/** Statements the regest draws: accepted ones, or a result not accepted, such as a proposal under review (F154). */
export interface RegestResult extends ServedResult {
  readonly accepted: boolean;
}

/** One span of words a statement rests on, in code points of the whole text. */
export interface StatementWords {
  readonly start: number;
  readonly end: number;
  readonly quote: string;
}

/** A statement's placed words in the text it is served on, in the order its evidence gives them. */
export function wordsOf(statement: Pick<ServedStatement, "evidence">): StatementWords[] {
  return statement.evidence.flatMap((anchor) => (anchor.start == null || anchor.end == null ? [] : [{ start: anchor.start, end: anchor.end, quote: anchor.quote ?? "" }]));
}

export interface PlacedStatement {
  /** `<result>#<number>`: unique on the page. */
  readonly key: string;
  /** The result it belongs to, which opens its page. */
  readonly source: string;
  /** The commit of the model version it was written against, where its terms are named and open. */
  readonly modelCommit: string;
  /** The view its result reads with, whose individuals it names (`individualsByView`). */
  readonly view: string | null;
  /** Whether its result is accepted; a proposal's statements are told apart (F154). */
  readonly accepted: boolean;
  readonly statement: ServedStatement;
}

export interface RegestPlacement {
  /** Rendering keys map back to source identity for summaries, references and mentions. */
  readonly sourcePaths: ReadonlyMap<string, string>;
  /** By display piece key, in reading order within the part. */
  readonly parts: ReadonlyMap<string, readonly PlacedStatement[]>;
  /** Those with no words in this text: a review still shows them (W-15 anchors evidence in other documents too). */
  readonly unplaced: readonly PlacedStatement[];
}

/** Each statement in the part that holds most of its served words (offsets are document-wide). */
export function regestParts(segments: readonly DocumentSegment[], results: readonly RegestResult[]): RegestPlacement {
  const parts = segments.length === 0
    ? [{ segmentPath: "", start: 0, end: Number.MAX_SAFE_INTEGER }]
    : segments;
  const placed = new Map<string, { readonly offset: number; readonly statement: PlacedStatement }[]>();
  const unplaced: PlacedStatement[] = [];
  for (const result of results) {
    for (const statement of result.statements) {
      const shown: PlacedStatement = {
        key: `${result.source}#${String(statement.number)}`,
        source: result.source,
        modelCommit: commitOf(result.model),
        view: result.view,
        accepted: result.accepted,
        statement,
      };
      const spans = wordsOf(statement).map((span) => ({ span, part: parts.findIndex((part) => part.start <= span.start && span.start < part.end) }));
      const part = parts[mostCommon(spans.map((span) => span.part).filter((index) => index >= 0)) ?? -1];
      if (part === undefined) {
        unplaced.push(shown);
        continue;
      }
      const here = spans.filter((span) => parts[span.part] === part).map((span) => span.span.start);
      const key = displayKeyOf(part);
      placed.set(key, [...(placed.get(key) ?? []), { offset: Math.min(...here), statement: shown }]);
    }
  }
  return {
    sourcePaths: new Map(parts.map((part) => [displayKeyOf(part), part.segmentPath])),
    parts: new Map(parts.flatMap((part) => {
      const key = displayKeyOf(part), statements = placed.get(key);
      return statements === undefined ? [] : [[key, [...statements].sort((a, b) => a.offset - b.offset).map((item) => item.statement)] as const];
    })),
    unplaced,
  };
}

/** The keys a shown line answers for: its own statement and those it shows by a value. */
export function itemKeys(item: ShownStatement<PlacedStatement>): string[] {
  return [item.shown.key, ...item.absorbed.map((absorbed) => absorbed.key)];
}

function mostCommon(values: readonly number[]): number | null {
  const counts = new Map<number, number>();
  for (const value of values) counts.set(value, (counts.get(value) ?? 0) + 1);
  let best: number | null = null;
  for (const [value, count] of counts) if (best === null || count > (counts.get(best) ?? 0)) best = value;
  return best;
}

/** The commits of the data-model versions `results` were written against (`<collection>@<commit>`), each once. */
export function modelCommits(results: readonly Pick<ServedResult, "model" | "statements">[]): string[] {
  return [...new Set(results.filter((result) => result.statements.length > 0).map((result) => commitOf(result.model)))].filter((commit) => commit !== "");
}

/** Whether the statements can be laid out: every version's view is read, and the project's current view. Both always
 * settle: a view that can't be read falls back to none. Their terms come with the served view. */
export function isLaidOut(commits: readonly string[], views: AboxViews): boolean {
  return views.current !== undefined && commits.every((commit) => views.releases.has(commit));
}
