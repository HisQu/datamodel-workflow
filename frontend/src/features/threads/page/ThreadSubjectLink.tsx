import { useCallback } from "react";
import { Link } from "react-router";
import { readSourceDocument } from "../../../api/content/sourcesApi";
import { appPaths } from "../../../shared/routing/appPaths";
import { useLoad } from "../../../shared/loading/useLoad";
import { parseContentAddress } from "../../../shared/references/contentReferences";

/** Resolve the name at the pinned version, including the segment's full path. */
export default function ThreadSubjectLink({ subject, link = true }: { subject: string; link?: boolean }) {
  const address = parseContentAddress(subject);
  const load = useCallback(async (signal: AbortSignal) => {
    const parsed = parseContentAddress(subject);
    if (parsed?.document.version == null) return subject;
    const document = await readSourceDocument({ documentId: parsed.document.documentId, version: parsed.document.version }, signal);
    return document.metadata["title"] ?? document.key;
  }, [subject]);
  const { state } = useLoad(load);
  if (address === null) return null;
  const label = state.status === "loaded" ? state.value : address.document.documentId;
  const text = <>{label}{address.segmentPath === null ? "" : ` #${address.segmentPath}`}</>;
  return link ? <Link className="app-link block text-sm" to={appPaths.sourceDocument(address.document, address.segmentPath)}>{text}</Link> : <span className="app-text-muted block truncate text-xs" title={subject}>{text}</span>;
}
