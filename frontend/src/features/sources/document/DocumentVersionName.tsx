import { Link } from "react-router";
import { parseDocumentVersionRef } from "../../../shared/references/contentReferences";
import { appPaths } from "../../../shared/routing/appPaths";
import { useDocumentName } from "./useSourceDocument";

/**
 * A document version as people read it (`useDocumentName`), linking to that exact version.
 * Until the name is read, or if it cannot be, the start of the document's ID stands in;
 * the full reference is the link's tooltip.
 */
export default function DocumentVersionName({ reference }: { reference: string }) {
  const version = parseDocumentVersionRef(reference);
  const name = useDocumentName(version) ?? `${reference.slice(0, 8)}…`;
  if (version === null) {
    return <span title={reference}>{name}</span>;
  }
  return (
    <Link to={appPaths.sourceDocument(version)} title={reference} className="app-link underline">
      {name}
    </Link>
  );
}
