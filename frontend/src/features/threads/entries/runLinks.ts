import type { TermCards } from "../../ontology";

/**
 * How a link in a Run's text shows (Johannes, 4 Nov: "we should not assume things that aren't
 * there yet"): `term`, a term the data model knows at the Run's version, opened in DMW's own
 * term card; `unvouched`, an address in one of the model's namespaces that the model doesn't
 * know, so nothing says it leads anywhere: plain text; `web`, anything else, an ordinary link.
 */
export type RunLinkKind = "term" | "unvouched" | "web";

/** The model's namespaces, from its terms' IRIs: read once per set of term cards. */
const namespacesOf = new WeakMap<TermCards, ReadonlySet<string>>();

/** An IRI's namespace: everything up to its last `#` or `/`. */
function namespaceOf(iri: string): string {
  return iri.slice(0, Math.max(iri.lastIndexOf("#"), iri.lastIndexOf("/")) + 1);
}

function modelNamespaces(cards: TermCards): ReadonlySet<string> {
  let namespaces = namespacesOf.get(cards);
  if (namespaces === undefined) {
    namespaces = new Set([...cards.keys()].map(namespaceOf));
    namespacesOf.set(cards, namespaces);
  }
  return namespaces;
}

/** `cards`: the data model's terms at the Run's version; `null` while unknown, when every link stays a link. */
export function runLinkKind(href: string, cards: TermCards | null): RunLinkKind {
  if (cards === null) return "web";
  if (cards.has(href)) return "term";
  const namespace = namespaceOf(href);
  return namespace !== "" && modelNamespaces(cards).has(namespace) ? "unvouched" : "web";
}
