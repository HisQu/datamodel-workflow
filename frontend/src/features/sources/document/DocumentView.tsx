import type { SourceDocument } from "../../../api/content/sourcesApi";
import { formatDocumentVersionRef } from "../../../shared/references/contentReferences";
import { SelectionToChat } from "../../chatReferences";
import AddedToDocumentSection from "./added/AddedToDocumentSection";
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
      {projectId === null ? (
        <DocumentText text={document.fullText} />
      ) : (
        // Selecting in the full text asks the agent about this document version (F96).
        <SelectionToChat projectId={projectId} subject={{ reference: formatDocumentVersionRef(document.ref), name: document.key }}>
          <DocumentText text={document.fullText} />
        </SelectionToChat>
      )}
      {projectId === null ? null : <AddedToDocumentSection key={projectId} projectId={projectId} document={document.ref} segments={document.segments} />}
      <DocumentSegments document={document.ref} segments={document.segments} focusedSegmentPath={focusedSegmentPath} metadata={document.metadata} />
    </article>
  );
}
