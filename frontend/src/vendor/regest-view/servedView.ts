import type { InstanceStatement, RegestAnchor, RegestSource } from "./host";
import type { RegestResult } from "./view/regestParts";

/** A value a row gives: an individual the data describes or names, a data-model term, or a literal. */
export type ServedValue =
  | { readonly individual: string }
  | { readonly term: string }
  | { readonly literal: string; readonly datatype: string; readonly language: string | null };

/** One statement as served: its rows, its placed evidence, every anchor's outcome and its triples. */
export interface ServedStatement {
  readonly number: number;
  readonly key: string;
  readonly note: string;
  readonly subjects: readonly string[];
  readonly rows: readonly { readonly subject: string; readonly predicate: string; readonly value: ServedValue }[];
  readonly evidence: readonly RegestAnchor[];
  readonly anchors: readonly RegestAnchor[];
  readonly triples: readonly string[];
}

/**
 * The regest view's data as DMW serves it (`dmw-regest-view/2`, `GET …/knowledge-data/regest-view`) and as
 * `dmw-regest-view <file.ttl>` writes it: a document's text part by part, each result's statements, the individuals
 * they describe with their names, and the terms they use.
 */
export interface ServedRegestView {
  readonly format: "dmw-regest-view/2";
  readonly document: { readonly id: string; readonly version: string };
  readonly parts: readonly RegestSource[];
  readonly results: readonly {
    readonly source: string;
    readonly revision: string;
    readonly model: string;
    readonly view: string | null;
    readonly statements: readonly ServedStatement[];
  }[];
  readonly individuals: readonly { readonly key: string; readonly view: string | null; readonly classes: readonly string[]; readonly name: string | null; readonly words: string | null; readonly mentions: readonly RegestAnchor[] }[];
  readonly terms: readonly { readonly model: string; readonly iri: string; readonly label: string | null; readonly parents: readonly string[] }[];
}

/** The results and anchors the view lays out today from a served body: each statement's triples and placed spans. */
export function servedResults(body: ServedRegestView, accepted: boolean): { readonly results: RegestResult[]; readonly anchors: ReadonlyMap<string, readonly RegestAnchor[]> } {
  const document = `${body.document.id}@${body.document.version}`;
  const anchors = new Map<string, readonly RegestAnchor[]>();
  const results = body.results.map((result): RegestResult => ({
    source: result.source,
    model: result.model,
    accepted,
    statements: result.statements.map((statement): InstanceStatement => {
      anchors.set(`${result.source}#${String(statement.number)}`, statement.anchors);
      return {
        number: statement.number,
        iri: statement.key,
        note: statement.note,
        triples: statement.triples,
        evidence: statement.evidence.map((anchor) => ({ segment: document, segmentIri: anchor.source ?? "", start: anchor.start ?? 0, end: anchor.end ?? 0, quote: anchor.quote ?? "" })),
      };
    }),
  }));
  return { results, anchors };
}

/**
 * Each anchor that does not mark the words it quotes (I6): one the projection could not place (its `status`), or one
 * whose offsets in the whole text hold other words than its quote, as in a body edited or shifted by hand. A reader is
 * told, never shown a mark on the wrong words. A statement that names no words at all (no target, as a conclusion) has
 * nothing to mark and is no problem.
 */
export function anchorProblems(body: ServedRegestView): string[] {
  const whole = Array.from(body.parts.find((part) => part.parents.length === 0)?.text ?? "");
  // Both lists: the evidence is what the view draws, the anchors are every outcome; a hand edit may touch either.
  return body.results.flatMap((result) => result.statements.flatMap((statement) => [...new Set([...statement.evidence, ...statement.anchors].flatMap((anchor) => {
    if (anchor.target == null) return [];
    const where = `#${String(statement.number)} "${anchor.quote ?? ""}"`;
    if (anchor.status !== undefined && anchor.status !== "placed") return [`${where}: ${anchor.status}`];
    if (anchor.start == null || anchor.end == null || anchor.quote == null) return [];
    const words = whole.slice(anchor.start, anchor.end).join("");
    return words === anchor.quote ? [] : [`${where}: the text at ${String(anchor.start)}–${String(anchor.end)} reads "${words}"`];
  }))]));
}
