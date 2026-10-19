/**
 * Triples in plain language for the review (FR-VERSION-7, NFR-1): an N-Triples line becomes
 * "Monk — is a kind of — Person". Terms are named by the end of their IRI, which tells a
 * renamed term from its old name even when both share a label; the label, where the
 * conflict check knows one, goes with it. Common predicates have their own phrase; any
 * other is named like a term. Pure: the view translates the phrase keys.
 */

export type PlainTerm =
  | { readonly kind: "term"; readonly iri: string; readonly name: string; readonly label: string | null }
  | { readonly kind: "axiom"; readonly label: string }
  | { readonly kind: "text"; readonly text: string; readonly language: string | null };

export interface PlainTriple {
  readonly subject: PlainTerm;
  /** An i18n key under `reviews.predicates`, or `null` to show `predicateName`. */
  readonly predicateKey: string | null;
  readonly predicateName: string;
  readonly object: PlainTerm;
}

const RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#";
const RDFS = "http://www.w3.org/2000/01/rdf-schema#";
const OWL = "http://www.w3.org/2002/07/owl#";
const SKOS = "http://www.w3.org/2004/02/skos/core#";

const PREDICATE_KEYS: Readonly<Record<string, string>> = {
  [`${RDF}type`]: "type",
  [`${RDFS}subClassOf`]: "subClassOf",
  [`${RDFS}subPropertyOf`]: "subPropertyOf",
  [`${RDFS}label`]: "label",
  [`${SKOS}prefLabel`]: "label",
  [`${RDFS}comment`]: "comment",
  [`${SKOS}definition`]: "comment",
  [`${RDFS}domain`]: "domain",
  [`${RDFS}range`]: "range",
  [`${OWL}disjointWith`]: "disjointWith",
  [`${OWL}equivalentClass`]: "equivalentClass",
  [`${OWL}inverseOf`]: "inverseOf",
  [`${OWL}onProperty`]: "onProperty",
  [`${OWL}someValuesFrom`]: "someValuesFrom",
  [`${OWL}allValuesFrom`]: "allValuesFrom",
};

const TERM = /^<([^>]*)>|^(_:\S+)|^"((?:[^"\\]|\\.)*)"(?:@([A-Za-z0-9-]+)|\^\^<[^>]*>)?/;

/** The line's three terms, or `null` if it is not an N-Triples line. */
export function plainTriple(line: string, labels: Readonly<Record<string, string>>): PlainTriple | null {
  let rest = line.trim();
  const terms: PlainTerm[] = [];
  for (let index = 0; index < 3; index += 1) {
    const match = TERM.exec(rest);
    if (match === null) {
      return null;
    }
    terms.push(termOf(match, labels));
    rest = rest.slice(match[0].length).trimStart();
  }
  const [subject, predicate, object] = terms;
  if (subject === undefined || predicate?.kind !== "term" || object === undefined) {
    return null;
  }
  return {
    subject,
    predicateKey: PREDICATE_KEYS[predicate.iri] ?? null,
    predicateName: predicate.name,
    object,
  };
}

function termOf(match: RegExpExecArray, labels: Readonly<Record<string, string>>): PlainTerm {
  const [, iri, blankNode, text, language] = match;
  if (iri !== undefined) {
    return { kind: "term", iri, name: shortName(iri), label: labels[iri] ?? null };
  }
  if (blankNode !== undefined) {
    return { kind: "axiom", label: blankNode };
  }
  return { kind: "text", text: unescaped(text ?? ""), language: language ?? null };
}

/** The end of an IRI after its last `#` or `/`: `ex#Monk` → `Monk`. */
export function shortName(iri: string): string {
  const cut = Math.max(iri.lastIndexOf("#"), iri.lastIndexOf("/"));
  const name = cut >= 0 ? iri.slice(cut + 1) : iri;
  return name === "" ? iri : name;
}

function unescaped(text: string): string {
  return text.replace(/\\(["\\nrt])/g, (_whole, character: string) => {
    switch (character) {
      case "n":
        return "\n";
      case "r":
        return "\r";
      case "t":
        return "\t";
      default:
        return character;
    }
  });
}
