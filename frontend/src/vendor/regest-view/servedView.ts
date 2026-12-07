import type { RegestAnchor, RegestSource, TermCard, TermCards } from "./host";
import type { Individual } from "./statements/statementModel";

/** A value a row gives: an individual the data describes or names, a data-model term, or a literal. */
export type ServedValue =
  | { readonly individual: string }
  | { readonly term: string }
  | { readonly literal: string; readonly datatype: string; readonly language: string | null };

/** One row a statement says: its subject's key, the property and the value, read in the reader's language by D. */
export interface ServedRow {
  readonly subject: string;
  readonly predicate: string;
  readonly value: ServedValue;
}

/** One statement as served: its rows, its placed evidence, every anchor's outcome and its triples. */
export interface ServedStatement {
  readonly number: number;
  readonly key: string;
  readonly note: string;
  readonly subjects: readonly string[];
  readonly rows: readonly ServedRow[];
  readonly evidence: readonly RegestAnchor[];
  readonly anchors: readonly RegestAnchor[];
  readonly triples: readonly string[];
}

/** An individual as served: its key, the view whose results describe it, its classes, name, first words and mentions. */
export interface ServedIndividual {
  readonly key: string;
  readonly view: string | null;
  readonly classes: readonly string[];
  readonly name: string | null;
  readonly words: string | null;
  readonly mentions: readonly RegestAnchor[];
}

/** One result's statements as served, and the data-model version and view they read with. */
export interface ServedResult {
  readonly source: string;
  readonly revision: string;
  readonly model: string;
  readonly view: string | null;
  readonly statements: readonly ServedStatement[];
}

/**
 * The regest view's data as DMW serves it (`dmw-regest-view/2`, `GET …/knowledge-data/regest-view`) and as
 * `dmw-regest-view <file.ttl>` writes it: a document's text part by part, each result's statements, the individuals
 * they describe with their names, and the terms they use. The view reads it as it is: what a statement says, who it
 * is about and what a term is called were decided by the projection, never again here.
 */
export interface ServedRegestView {
  readonly format: "dmw-regest-view/2";
  readonly document: { readonly id: string; readonly version: string };
  readonly parts: readonly RegestSource[];
  readonly results: readonly ServedResult[];
  readonly individuals: readonly ServedIndividual[];
  readonly terms: readonly { readonly model: string; readonly iri: string; readonly label: string | null; readonly parents: readonly string[] }[];
}

/** The data-model commit of a version reference (`<collection>@<commit>`). */
export const commitOf = (model: string): string => model.slice(model.indexOf("@") + 1);

/** The terms each data-model version names, by its commit, as the view's term names and class parents read them. */
export function termCardsOf(body: ServedRegestView): Map<string, TermCards> {
  const cards = new Map<string, Map<string, TermCard>>();
  for (const term of body.terms) {
    const commit = commitOf(term.model);
    const own = cards.get(commit) ?? new Map<string, TermCard>();
    cards.set(commit, own);
    own.set(term.iri, { iri: term.iri, labels: term.label === null ? [] : [{ text: term.label, language: null }], parents: term.parents });
  }
  return cards;
}

/** The individuals of the results that read with one view, by key: one view's names never name another's (DV-4). */
export function individualsByView(body: ServedRegestView): Map<string | null, Map<string, Individual>> {
  const pools = new Map<string | null, Map<string, Individual>>();
  for (const { key, view, classes, name, words } of body.individuals) {
    const pool = pools.get(view) ?? new Map<string, Individual>();
    pools.set(view, pool);
    pool.set(key, { iri: key, name, words, classes });
  }
  return pools;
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
