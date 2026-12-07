/**
 * Served regest bodies for tests (`dmw-regest-view/2`), written as what each statement says. It reads facts the way
 * D's projection serves them (`regest_view.py`), so a test of the view states its input as D would serve it: a
 * class or a name is no row, an object is an individual unless the fixture names it a term, and the individuals are
 * pooled by view in the order their first words come. Not a projection: the language choice, name notes and term
 * parents are given, not derived.
 */
import type { RegestAnchor, RegestSource } from "../host";
import type { ServedIndividual, ServedRegestView, ServedRow, ServedStatement } from "../servedView";

export const TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type";
export const LABEL = "http://www.w3.org/2000/01/rdf-schema#label";

/** A text value, with its language where it has one. */
export interface FixtureText {
  readonly literal: string;
  readonly language?: string;
}

/** One fact: subject, predicate and object; a string object is an individual's key, or a term's IRI among `terms`. */
export type Said = readonly [subject: string, predicate: string, object: string | FixtureText];

export const text = (literal: string, language?: string): FixtureText => (language === undefined ? { literal } : { literal, language });

export interface FixtureStatement {
  readonly number: number;
  readonly says: readonly Said[];
  /** Its placed words; `source`: the key of the text part an anchor names. */
  readonly words?: readonly { readonly start: number; readonly end: number; readonly quote: string; readonly source?: string }[];
  readonly note?: string;
  /** Anchors that found no place, besides the placed words. */
  readonly unplaced?: readonly RegestAnchor[];
}

export interface FixtureResult {
  readonly source: string;
  readonly model?: string;
  readonly view?: string | null;
  readonly statements: readonly FixtureStatement[];
}

export interface FixtureOptions {
  readonly document?: { readonly id: string; readonly version: string };
  readonly parts?: readonly RegestSource[];
  /** Terms by IRI, each with its label and parents, read with every result's data-model version. */
  readonly terms?: Readonly<Record<string, { readonly label?: string; readonly parents?: readonly string[] }>>;
}

export const FIXTURE_MODEL = `model@${"c".repeat(40)}`;

/** An individual as a fixture gathers it: by its first words' start, then its first mention. */
interface Pooled {
  individual: ServedIndividual & { classes: string[]; mentions: RegestAnchor[] };
  start: number;
  first: number;
}

/** The body D would serve for `results` on the document. */
export function servedRegest(results: readonly FixtureResult[], { document = { id: "d1", version: "aaa" }, parts = [], terms = {} }: FixtureOptions = {}): ServedRegestView {
  const pools = new Map<string | null, Map<string, Pooled>>();
  const served = results.map((result) => {
    const view = result.view ?? null;
    const pool = pools.get(view) ?? new Map<string, Pooled>();
    pools.set(view, pool);
    return {
      source: result.source,
      revision: result.source,
      model: result.model ?? FIXTURE_MODEL,
      view,
      statements: result.statements.map((statement): ServedStatement => {
        const evidence = (statement.words ?? []).map((word): RegestAnchor => ({ target: `${result.source}#${String(statement.number)}`, source: word.source ?? null, start: word.start, end: word.end, quote: word.quote, status: "placed" }));
        const rows: ServedRow[] = [];
        const subjects: string[] = [];
        for (const [subject, predicate, object] of statement.says) {
          if (!subjects.includes(subject)) subjects.push(subject);
          const found: Pooled = pool.get(subject) ?? { individual: { key: subject, view, classes: [], name: null, words: null, mentions: [] }, start: Infinity, first: pool.size };
          pool.set(subject, found);
          found.individual.mentions.push(...evidence.filter((anchor) => !found.individual.mentions.includes(anchor)));
          found.start = Math.min(found.start, ...evidence.map((anchor) => anchor.start ?? 0));
          if (predicate === TYPE && typeof object === "string") {
            if (!found.individual.classes.includes(object)) found.individual.classes.push(object);
            if (found.individual.words === null && evidence.length > 0) found.individual = { ...found.individual, words: evidence.map((anchor) => anchor.quote).join(" … ") };
          } else if (predicate === LABEL && typeof object !== "string") {
            if (found.individual.name === null) found.individual = { ...found.individual, name: object.literal };
          } else {
            rows.push({ subject, predicate, value: typeof object !== "string" ? { literal: object.literal, datatype: "http://www.w3.org/2001/XMLSchema#string", language: object.language ?? null } : object in terms ? { term: object } : { individual: object } });
          }
        }
        return { number: statement.number, key: `${result.source}#${String(statement.number)}`, note: statement.note ?? "", subjects, rows, evidence, anchors: [...evidence, ...(statement.unplaced ?? [])], triples: statement.says.map(([subject, predicate, object]) => `${subject} ${predicate} ${typeof object === "string" ? object : object.literal}`) };
      }),
    };
  });
  const models = [...new Set(served.map((result) => result.model))];
  return {
    format: "dmw-regest-view/2",
    document,
    parts,
    results: served,
    individuals: [...pools.values()].flatMap((pool) => [...pool.values()].sort((a, b) => a.start - b.start || a.first - b.first).map((found) => found.individual)),
    terms: models.flatMap((model) => Object.entries(terms).map(([iri, term]) => ({ model, iri, label: term.label ?? null, parents: term.parents ?? [] }))),
  };
}

/** The view's placed statements of a served body, in its results' order, as `regestParts` keys them. */
export function placedOf(body: ServedRegestView, accepted = true) {
  return body.results.flatMap((result) => result.statements.map((statement) => ({ key: `${result.source}#${String(statement.number)}`, source: result.source, modelCommit: result.model.slice(result.model.indexOf("@") + 1), view: result.view, accepted, statement })));
}
