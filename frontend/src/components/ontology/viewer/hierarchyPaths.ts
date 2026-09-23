import type { OntologyEntity } from "./types";

/** Collect parents once, including shared paths, without recursing through cycles. */
export function collectAncestorIris(
  entityIris: Iterable<string>,
  entitiesByIri: ReadonlyMap<string, Pick<OntologyEntity, "parents">>
): Set<string> {
  const pending = Array.from(entityIris);
  const visited = new Set<string>();
  const ancestors = new Set<string>();

  while (pending.length > 0) {
    const iri = pending.pop()!;
    if (visited.has(iri)) {
      continue;
    }
    visited.add(iri);
    for (const parentIri of entitiesByIri.get(iri)?.parents || []) {
      ancestors.add(parentIri);
      if (!visited.has(parentIri)) {
        pending.push(parentIri);
      }
    }
  }

  return ancestors;
}
