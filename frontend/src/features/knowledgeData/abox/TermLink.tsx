import { iriLocalName } from "../../../shared/references/shortReferences";
import { appPaths } from "../../../shared/routing/appPaths";
import { useWorkspace } from "../../../shell/workspace";

/**
 * A term a statement uses, by its local name; it opens the term on the Data model beside,
 * at the model version the data was written against (F75). Without that version the name
 * stays plain text.
 */
export default function TermLink({ iri, commit }: { iri: string; commit: string | null }) {
  const workspace = useWorkspace();
  if (commit === null) return <span title={iri}>{iriLocalName(iri)}</span>;
  return (
    <button type="button" className="app-link" title={iri} onClick={() => { workspace.open(appPaths.ontology({ version: commit, termIri: iri }), { placement: "beside" }); }}>
      {iriLocalName(iri)}
    </button>
  );
}
