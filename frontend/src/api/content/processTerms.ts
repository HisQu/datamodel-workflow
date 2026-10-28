import { processVocabulary, type ProcessTerm } from "../generated/processVocabulary";

/**
 * Terms of the DMW process vocabulary, as the server exports them from `dmw-process.ttl`
 * (`generated/processVocabulary.ts`). The web app keeps no copy of the namespace or the
 * names: a term the file no longer declares fails to compile.
 */

/** A term's IRI, such as `processTerm("Document")`. */
export function processTerm(name: ProcessTerm): string {
  return `${processVocabulary.namespace}${name}`;
}

/** A core data type's name, such as `Boolean`; `null` for a type a project or library defines. */
export function coreTypeName(reference: { readonly type: string }): string | null {
  const { namespace } = processVocabulary;
  return reference.type.startsWith(namespace) ? reference.type.slice(namespace.length) : null;
}
