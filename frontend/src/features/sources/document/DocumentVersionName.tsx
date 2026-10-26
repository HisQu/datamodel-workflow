import { useCallback } from "react";
import { Link } from "react-router";
import { readSourceDocument } from "../../../api/content/sourcesApi";
import { useLoad } from "../../../shared/loading/useLoad";
import { parseDocumentVersionRef } from "../../../shared/references/contentReferences";
import { appPaths } from "../../../shared/routing/appPaths";
import { documentDisplayName } from "./documentNames";

interface DocumentVersionNameProps {
  /** `<item id>@<blob id>`. */
  reference: string;
  /**
   * The document's name when the caller reads the document itself: `null` while it does,
   * or if it could not. Left out, the name is read here.
   */
  knownName?: string | null;
}

/**
 * A document version as people read it (`documentDisplayName`), linking to that exact
 * version. Until the name is read, or if it cannot be, the start of the document's ID
 * stands in; the full reference is the link's tooltip.
 */
export default function DocumentVersionName({ reference, knownName }: DocumentVersionNameProps) {
  const version = parseDocumentVersionRef(reference);
  const load = useCallback(async (signal: AbortSignal) => {
    if (knownName !== undefined) {
      return knownName;
    }
    const exact = parseDocumentVersionRef(reference);
    // Only a name: if it can't be read, the ID stands in, without an error notice.
    return exact === null ? null : readSourceDocument(exact, signal).then(documentDisplayName, () => null);
  }, [knownName, reference]);
  const { state } = useLoad(load);
  const name = (state.status === "loaded" ? state.value : knownName ?? null) ?? `${reference.slice(0, 8)}…`;
  if (version === null) {
    return <span title={reference}>{name}</span>;
  }
  return (
    <Link to={appPaths.sourceDocument(version)} title={reference} className="app-link underline">
      {name}
    </Link>
  );
}
