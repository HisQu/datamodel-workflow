import type { SourceDocument } from "../../../api/content/sourcesApi";
import AddedToDocumentSection from "./added/AddedToDocumentSection";
import { documentDisplayName } from "./documentNames";
import DocumentMetadata from "./DocumentMetadata";
import DocumentSegments from "./DocumentSegments";
import DocumentText from "./DocumentText";

interface DocumentViewProps {
  document: SourceDocument;
  focusedSegmentPath: string | null;
  /** The chosen project, whose data on the document shows; `null` shows none. */
  projectId: string | null;
}

/** One document version: its metadata, its text, what the project added to it, and its text by segment (UX-27). */
export default function DocumentView({ document, focusedSegmentPath, projectId }: DocumentViewProps) {
  return (
    <article className="flex-1 space-y-8 p-4">
      <DocumentMetadata metadata={document.metadata} />
      <DocumentText text={document.fullText} />
      {projectId === null ? null : <AddedToDocumentSection key={projectId} projectId={projectId} document={document.ref} label={documentDisplayName(document)} />}
      <DocumentSegments document={document.ref} segments={document.segments} focusedSegmentPath={focusedSegmentPath} metadata={document.metadata} />
    </article>
  );
}
