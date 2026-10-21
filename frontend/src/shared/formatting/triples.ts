/** `<http://x/y#Person>` as `Person`; literals and anything else as written. */
export function shortTerm(term: string): string {
  const iri = /^<([^>]*)>$/.exec(term);
  if (iri?.[1] === undefined) return term;
  const name = /[^#/:]+$/.exec(iri[1]);
  return name?.[0] ?? iri[1];
}

/** One N-Triples line as `subject predicate object`, each term shortened. */
export function readableTriple(line: string): string {
  const terms = /^(<[^>]*>)\s+(<[^>]*>)\s+(.*?)\s*\.$/.exec(line);
  if (terms?.[1] === undefined || terms[2] === undefined || terms[3] === undefined) return line;
  const predicate = shortTerm(terms[2]);
  return `${shortTerm(terms[1])} ${predicate === "type" ? "a" : predicate} ${shortTerm(terms[3])}`;
}
